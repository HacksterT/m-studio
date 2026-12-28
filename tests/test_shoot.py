"""Rendering shots: the right things sent, inside the limit, and nothing paid for twice."""

import json
import re
import shutil

import httpx
import pytest

from mstudio.approvals import hashes, plan_scope, write_approval
from mstudio.cli import main
from mstudio.media import picture_suffix
from mstudio.shoot import Reel, _alone
from mstudio.spend import Budget

EPISODE = "sample/s01e01"
PLANNED = {"E01-S01": 2, "E01-S02": 3, "E01-S03": 3, "E01-S04": 2, "E01-S05": 2, "E01-S06": 2}
PICTURES = (
    "MARA-front MARA-34 MARA-full-coat YOUNG-MARA-front JOEL-40-front JOEL-40-full KITCHEN PORCH"
    " ENVELOPE"
).split()


@pytest.fixture(autouse=True)
def waits(monkeypatch, fake):
    """Waiting for clips takes no time, and finishes them."""
    monkeypatch.setattr("mstudio.shoot.time.sleep", fake.finish_all)


@pytest.fixture
def studio(root, fake, capsys):
    media = fake.media()

    def run(command: str, *args: str, fails: bool = False) -> str:
        code = main([command, EPISODE, *args], root, media)
        out, err = capsys.readouterr()
        assert code == (1 if fails else 0), out + err
        return out + err

    return run


@pytest.fixture
def reel(root) -> Reel:
    return Reel(root / "sample" / "season-01" / "e01")


@pytest.fixture
def budget(root) -> Budget:
    return Budget(plan_scope(EPISODE, root))


@pytest.fixture
def approve(budget):
    def up_to(limit: float) -> None:
        write_approval(budget.scope, limit, hashes(budget.scope))

    return up_to


@pytest.fixture
def ready(root, fake, approve):
    """The cast chosen, voices given, and plenty approved."""
    refs = root / "sample" / "refs"
    for name in PICTURES:
        (refs / f"{name}{picture_suffix(fake.picture)}").write_bytes(fake.picture + name.encode())
    voices = {"MARA": "iris", "JOEL-40": "orion", "voiceover": ""}
    (root / "sample" / "voices.json").write_text(json.dumps(voices))
    approve(50)


def here(reel: Reel, draft: bool = False) -> dict[str, int]:
    counts = {s: sum(1 for t in reel.takes(s, draft) if t.clip) for s in PLANNED}
    return {shot: n for shot, n in counts.items() if n}


def test_the_dry_run_shows_everything_and_sends_nothing(studio, fake, reel):
    out = studio("shoot", "--dry-run")
    assert [method for method, _ in fake.requests] == ["GET"] * 3  # its prices
    assert not (reel.folder / "takes").exists()
    assert re.findall(r"^(E01-S\d\d)  ", out, re.M) == list(PLANNED)
    assert "E01-S02  6s  3 to render at $0.90 each" in out
    assert "<IMAGE_0>  MARA-front, not chosen yet" in out
    assert "<AUDIO_1>  JOEL-40, no voice yet" in out
    assert 'JOEL-40 says  "You\'re up late."' in out
    assert "Left out  *(Overlay the note in the edit.)*" in out
    assert "\nTop-down close-up of a cream envelope" in out
    assert "14 to render at 720p, $10.32. Nothing was sent." in out  # as `plan` says


def test_the_dry_run_works_without_media_services(studio, fake):
    fake.off = True
    out = studio("shoot", "--dry-run", "--shots", "E01-S05")
    assert "2 to render at 720p. Nothing was sent." in out
    assert "No prices" in out


@pytest.mark.usefixtures("ready")
def test_every_planned_take_three_at_a_time(studio, fake, reel):
    out = studio("shoot")
    assert here(reel) == PLANNED
    assert max(fake.in_flight) == 3
    assert "14 takes here, 14 planned" in out
    first_six = [body["prompt"] for _, body in fake.paid[:6]]
    assert len(set(first_six)) == 6  # one take of each before a second of any


@pytest.mark.usefixtures("ready")
def test_what_is_sent_for_a_shot(studio, fake, reel):
    uploaded = []
    fake.during = lambda: uploaded.append(
        sum(path == "/api/imagine/video/upload" for _, path in fake.requests)
    )
    studio("shoot", "--shots", "E01-S02,E01-S06")
    assert here(reel) == {"E01-S02": 3, "E01-S06": 2}
    assert uploaded[-1] == 8  # each picture once, for five clips
    path, body = fake.paid[0]
    assert path == "/api/imagine/video/generate"
    assert body["prompt"].startswith("The woman from <IMAGE_0>, <IMAGE_1> and <IMAGE_2> is Mara")
    assert len({r["file_id"] for r in body["reference_images"]}) == 6
    assert body["voices"] == ["iris", "orion"]
    assert (body["model"], body["duration"], body["resolution"], body["aspect_ratio"]) == (
        "video-1.5", 6, "720p", "9:16",
    )  # fmt: skip
    assert fake.paid[1][1]["voices"] == []
    note = reel.note("E01-S02", 1)
    assert note["prompt"] == body["prompt"]
    assert (note["request_id"], note["run_id"]) == ("clip-1", "run-clip-1")
    assert (note["status"], note["cost_usd"]) == ("done", 0.5)
    assert note["pictures"][3] == "JOEL-40-front"


@pytest.mark.usefixtures("ready")
def test_the_note_is_written_before_the_clip_ends(studio, monkeypatch, reel):
    def stop(_):
        raise KeyboardInterrupt

    monkeypatch.setattr("mstudio.shoot.time.sleep", stop)
    with pytest.raises(AssertionError, match="Stopped. Run it again"):  # exits 130
        studio("shoot", "--shots", "E01-S05")
    note = reel.note("E01-S05", 1)
    assert (note["request_id"], note["status"]) == ("clip-1", "pending")
    assert note["prompt"].startswith("The envelope")


@pytest.mark.usefixtures("ready")
def test_stopping_and_running_again_pays_once(studio, monkeypatch, fake, reel):
    def stop(_):
        raise KeyboardInterrupt

    with monkeypatch.context() as m:
        m.setattr("mstudio.shoot.time.sleep", stop)
        with pytest.raises(AssertionError):
            studio("shoot")
    assert len(fake.paid) == 3
    studio("shoot")
    assert here(reel) == PLANNED
    assert len(fake.paid) == 14
    studio("shoot")
    assert len(fake.paid) == 14


@pytest.mark.usefixtures("ready")
def test_a_fresh_checkout_fetches_its_takes_for_free(studio, fake, reel):
    studio("shoot")
    clip = reel.path("E01-S02", 2, ".mp4").read_bytes()
    prompt = reel.note("E01-S02", 2)["prompt"]
    for i, (_, body) in enumerate(fake.paid, start=1):
        fake.clips[f"clip-{i}"]["prompt"] = body["prompt"]  # as the real one answers
    shutil.rmtree(reel.folder / "takes")
    studio("shoot")
    assert here(reel) == PLANNED
    assert reel.path("E01-S02", 2, ".mp4").read_bytes() == clip
    assert reel.note("E01-S02", 2)["prompt"] == prompt
    assert len(fake.paid) == 14


@pytest.mark.usefixtures("ready")
def test_a_clip_deleted_in_the_service_is_said_and_not_paid_for_again(studio, fake, reel):
    studio("shoot", "--shots", "E01-S05")
    fake.gone.add(reel.note("E01-S05", 1)["url"])
    reel.path("E01-S05", 1, ".mp4").unlink()
    assert "E01-S05 take 1  paid for, $0.50, and lost" in studio("shoot", "--shots", "E01-S05")
    out = studio("shoot", "--shots", "E01-S05")
    assert "E01-S05 take 1 was paid for and its file lost" in out
    assert "--again E01-S05" in out
    assert len(fake.paid) == 2


@pytest.mark.usefixtures("ready")
def test_drafts_are_kept_apart(studio, fake, reel):
    out = studio("shoot", "--draft")
    assert here(reel, draft=True) == dict.fromkeys(PLANNED, 1)
    assert here(reel) == {}
    assert {body["resolution"] for _, body in fake.paid} == {"480p"}
    assert "6 drafts here, 6 planned" in out
    assert "no take 1" in studio("pick", "E01-S01", "1", fails=True)
    studio("shoot", "--shots", "E01-S01")
    assert here(reel) == {"E01-S01": 2}


def test_missing_pictures_stop_it_before_anything_is_sent(studio, ready, fake, root):
    for name in ("KITCHEN", "MARA-34"):
        (root / "sample" / "refs" / f"{name}.png").unlink()
    out = studio("shoot", fails=True)
    assert "nothing was sent: MARA-34, KITCHEN" in out
    assert "mstudio refs make sample --episode 1" in out
    assert fake.requests == []
    studio("shoot", "--shots", "E01-S05")  # which needs neither


def test_a_missing_voice_stops_only_its_shots(studio, ready, root, reel):
    (root / "sample" / "voices.json").write_text('{"MARA": "iris", "JOEL-40": ""}')
    out = studio("shoot", fails=True)
    assert "script.md:25: JOEL-40 speaks in E01-S02 and has no voice" in out
    assert here(reel) == {s: n for s, n in PLANNED.items() if s != "E01-S02"}


def test_voices_for_no_one_are_refused(studio, root):
    (root / "sample" / "voices.json").write_text('{"MARRA": "iris"}')
    assert "MARRA is not a character" in studio("shoot", "--dry-run", fails=True)


@pytest.mark.usefixtures("ready")
def test_an_asterisk_stops_its_shot(studio, edit, approve, reel):
    edit("season-01/e01/script.md", "a single blank", "a *single* blank")
    approve(50)
    assert "script.md:31: E01-S04 has an asterisk" in studio("shoot", fails=True)
    assert "E01-S04" not in here(reel)
    assert len(here(reel)) == 5


def test_nothing_is_uploaded_without_approval(studio, ready, budget, fake):
    (budget.scope.folder / "approvals.json").unlink()
    assert "mstudio approve sample/s01e01 plan" in studio("shoot", fails=True)
    assert fake.requests == []


@pytest.mark.usefixtures("ready")
def test_the_limit_half_way_keeps_what_was_sent(studio, approve, fake, reel, budget):
    approve(2.5)
    out = studio("shoot", fails=True)
    assert "would pass the limit" in out
    sent = len(fake.paid)
    assert 0 < sent < 14
    assert sum(here(reel).values()) == sent  # each of them waited for and copied
    assert budget.spent() <= 2.5
    approve(50)
    studio("shoot")
    assert here(reel) == PLANNED
    assert len(fake.paid) == 14


@pytest.mark.usefixtures("ready")
def test_a_withheld_clip_is_reported_and_its_shot_held(studio, fake, reel, edit, approve):
    fake.endings = [("rejected", {"cost_usd": 0.57, "error": "content policy"})]
    out = studio("shoot", "--shots", "E01-S05,E01-S01,E01-S04,E01-S06")
    assert "take 1  withheld by moderation, $0.57: content policy" in out
    held = next(s for s in PLANNED if reel.note(s, 1).get("status") == "rejected")
    assert held not in here(reel)
    before = len(fake.paid)
    out = studio("shoot", "--shots", held)
    assert len(fake.paid) == before
    assert f"{held} was withheld by moderation" in out
    # New words are a new try, for the full number of takes.
    edit("season-01/e01/script.md", "Wide shot. Mara stands", "Wide shot. Mara leans")
    approve(50)
    studio("shoot", "--shots", held)
    assert here(reel)[held] == 2


@pytest.mark.usefixtures("ready")
def test_a_withheld_clip_with_no_cost_counts_at_its_estimate(studio, fake, budget):
    fake.endings = [("rejected", {"cost_usd": None})]
    assert "cost not known: no reason given" in studio("shoot", "--shots", "E01-S05", "--draft")
    assert budget.spent() == pytest.approx(4 * 0.08 + 0.01)


@pytest.mark.usefixtures("ready")
def test_an_uncharged_failure_is_tried_once_more(studio, fake, reel, budget):
    fake.endings = [("failed", {"error": "internal error"})]
    out = studio("shoot", "--shots", "E01-S05", "--draft")
    assert "failed: internal error" in out
    assert "Trying once more" in out
    assert here(reel, draft=True) == {"E01-S05": 1}
    assert len(fake.paid) == 2
    assert budget.spent() == 0.5


@pytest.mark.usefixtures("ready")
def test_a_second_failure_is_left_to_a_person(studio, fake, reel):
    fake.endings = [("failed", {}), ("failed", {})]
    out = studio("shoot", "--shots", "E01-S05", "--draft")
    assert "take 1 failed twice, uncharged" in out
    studio("shoot", "--shots", "E01-S05", "--draft")
    assert len(fake.paid) == 2
    studio("shoot", "--again", "E01-S05", "--draft")
    assert here(reel, draft=True) == {"E01-S05": 1}


@pytest.mark.usefixtures("ready")
@pytest.mark.parametrize("failure", [httpx.ReadTimeout("slow"), httpx.Response(502, json={})])
def test_a_lost_answer_is_not_sent_again(studio, fake, reel, failure):
    fake.fail = failure
    assert "may have been charged" in studio("shoot", "--shots", "E01-S05", fails=True)
    out = studio("shoot", "--shots", "E01-S05")
    assert "E01-S05 take 1 was sent and its answer lost" in out
    assert here(reel) == {"E01-S05": 1}
    assert reel.takes("E01-S05")[0].number == 2
    assert len(fake.paid) == 2


@pytest.mark.usefixtures("ready")
def test_a_refusal_skips_its_shot_and_costs_nothing(studio, fake, reel, budget):
    fake.fail = httpx.Response(400, json={"detail": "too many voices"})
    out = studio("shoot", "--shots", "E01-S01,E01-S05")
    assert "E01-S01 take 1  refused, uncharged: too many voices" in out
    assert here(reel) == {"E01-S05": 2}
    assert budget.spent() == 1.0


@pytest.mark.usefixtures("ready")
def test_a_clip_that_never_ends_is_left_for_later(studio, fake, reel, monkeypatch):
    monkeypatch.setattr("mstudio.shoot.time.sleep", lambda _: None)
    out = studio("shoot", "--shots", "E01-S05", "--draft")
    assert "not finished after 30 minutes" in out
    fake.finish_all()
    studio("shoot", "--shots", "E01-S05", "--draft")
    assert here(reel, draft=True) == {"E01-S05": 1}
    assert len(fake.paid) == 1


@pytest.mark.usefixtures("ready")
def test_again_adds_one_take(studio, fake, reel):
    studio("shoot", "--shots", "E01-S05")
    studio("shoot", "--again", "E01-S05")
    assert [t.number for t in reel.takes("E01-S05")] == [1, 2, 3]
    assert len(fake.paid) == 3


@pytest.mark.usefixtures("ready")
def test_two_runs_at_once_are_refused(studio, fake, reel):
    with _alone(reel.folder):
        assert "already being rendered" in studio("shoot", fails=True)
    assert fake.paid == []


def test_an_unknown_shot_is_named(studio):
    assert "has no shot E01-S09" in studio("shoot", "--shots", "E01-S09", fails=True)


@pytest.mark.usefixtures("ready")
def test_pick_and_status(studio, reel):
    studio("shoot", "--shots", "E01-S01,E01-S02")
    studio("pick", "E01-S02", "2")
    studio("pick", "E01-S01", "1")
    studio("pick", "E01-S02", "3")
    assert reel.picks() == {
        "E01-S01": {
            "take": 1, "run_id": "run-clip-1", "url": "/media/videos/run-clip-1/video.mp4",
        },
        "E01-S02": {
            "take": 3, "run_id": "run-clip-5", "url": "/media/videos/run-clip-5/video.mp4",
        },
    }  # fmt: skip
    assert "no take 4 to use. It has: 1, 2, 3" in studio("pick", "E01-S02", "4", fails=True)
    out = studio("status")
    assert "Takes chosen  2 of 6 shots" in out
    assert "E01-S03   no takes yet" in out
    assert "E01-S02 " not in out


@pytest.mark.usefixtures("ready")
def test_the_takes_page(studio, fake, reel):
    studio("shoot", "--shots", "E01-S02")
    studio("shoot", "--shots", "E01-S05", "--draft")
    fake.endings = [("rejected", {"cost_usd": 0.57, "error": "content <policy>"})]
    studio("shoot", "--shots", "E01-S06")
    studio("pick", "E01-S02", "2")
    page = reel.folder / "takes" / "takes.html"
    assert studio("takes").strip() == str(page)
    html = page.read_text("utf-8")
    clips = re.findall(r'<video src="([^"]+)" controls', html)
    assert len(clips) == 5
    assert all((page.parent / src).is_file() for src in clips)
    assert "Medium two-shot. Joel comes in" in html
    assert html.count('class="chosen"') == 1
    assert "2, chosen" in html
    assert "draft 1" in html
    assert "Withheld by moderation: content &lt;policy&gt;" in html
    assert "E01-S01, E01-S03, E01-S04" in html.split("No takes yet")[1]
    assert "<script" not in html
    assert "//" not in html
