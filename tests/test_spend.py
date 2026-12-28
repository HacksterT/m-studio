"""Every paid request is checked before it is sent and counted after, whatever goes wrong."""

import json
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from mstudio.approvals import NotApproved, hashes, plan_scope, refs_scope, write_approval
from mstudio.cli import main
from mstudio.media import LostAnswer, MediaError, MediaOff
from mstudio.problem import StudioError
from mstudio.spend import Budget, OverLimit

PAID_CALLS = {
    "images": lambda media, budget: media.generate_images(budget, "MARA-front", "A woman.", 4),
    "clip": lambda media, budget: media.submit_clip(budget, "E01-S02 take 1", "Mara.", 6, ["f"]),
    "voice": lambda media, budget: media.synthesize(budget, "voiceover E01-S05", "Hello.", "leo"),
}


@pytest.fixture
def approved(root):
    """Episode 1's budget, approved up to a limit."""

    def approve(limit: float) -> Budget:
        scope = plan_scope("sample/s01e01", root)
        write_approval(scope, limit, hashes(scope))
        return Budget(scope)

    return approve


def clip(media, budget, seconds=6):
    return media.submit_clip(budget, "E01-S02 take 1", "Mara turns.", seconds)["request_id"]


@pytest.mark.parametrize("call", PAID_CALLS.values(), ids=PAID_CALLS)
def test_nothing_is_sent_without_an_approval(root, fake, call):
    budget = Budget(plan_scope("sample/s01e01", root))
    with pytest.raises(NotApproved, match="mstudio approve sample/s01e01 plan --budget"):
        call(fake.media(), budget)
    assert fake.paid == []
    assert budget.spent() == 0


@pytest.mark.parametrize("call", PAID_CALLS.values(), ids=PAID_CALLS)
def test_nothing_is_sent_after_a_change(root, approved, edit, fake, call):
    budget = approved(30)
    edit("season-01/e01/script.md", "He kept it.\n", "He kept this.\n")
    with pytest.raises(NotApproved, match="script.md changed"):
        call(fake.media(), budget)
    assert fake.paid == []


@pytest.mark.parametrize("call", PAID_CALLS.values(), ids=PAID_CALLS)
def test_nothing_is_sent_past_the_limit(approved, fake, call):
    budget = approved(0.00001)
    with pytest.raises(OverLimit):
        call(fake.media(), budget)
    assert fake.paid == []


def test_the_refusal_gives_the_three_amounts(approved, fake):
    budget = approved(1.50)
    media = fake.media()
    clip(media, budget)
    with pytest.raises(OverLimit, match=r"\$0.84 spent, \$0.84 for this, \$1.50 approved"):
        clip(media, budget)
    assert len(fake.paid) == 1


def test_the_whole_limit_can_be_used(approved, fake):
    budget = approved(1.68)
    media = fake.media()
    clip(media, budget)
    clip(media, budget)
    assert len(fake.paid) == 2


def test_an_episodes_approval_does_not_cover_the_cast(root, approved, fake):
    approved(30)
    with pytest.raises(NotApproved, match="mstudio approve sample refs"):
        PAID_CALLS["images"](fake.media(), Budget(refs_scope("sample", root)))
    assert fake.paid == []


def test_a_request_is_on_record_before_it_is_sent(approved, fake):
    budget = approved(30)
    seen = []
    fake.during = lambda: seen.extend(budget.entries())
    clip(fake.media(), budget)
    [entry] = seen
    assert (entry.what, entry.settled) == ("E01-S02 take 1", False)
    assert entry.counts_usd == pytest.approx(0.84)


def test_a_crash_between_send_and_settle_still_counts(root, approved, fake, capsys):
    budget = approved(1)

    def crash():
        raise KeyboardInterrupt

    fake.during = crash
    with pytest.raises(KeyboardInterrupt):
        clip(fake.media(), budget)
    fake.during = None
    again = Budget(plan_scope("sample/s01e01", root))
    assert again.spent() == pytest.approx(0.84)
    with pytest.raises(OverLimit):
        clip(fake.media(), again)
    main(["status", "sample/s01e01"], root, fake.media())
    assert "$0.84    E01-S02 take 1  [sent]" in capsys.readouterr().out


def test_pictures_and_voiceover_settle_at_the_real_cost(approved, fake):
    budget = approved(30)
    media = fake.media()
    media.generate_images(budget, "MARA-34", "Same woman.", 4, ["file-1"])
    media.synthesize(budget, "voiceover E01-S05", "I should have mailed it.", "leo")
    images, voice = budget.entries()
    assert images.estimate_usd == pytest.approx(0.36)
    assert images.cost_usd == pytest.approx(0.33)
    assert voice.cost_usd == pytest.approx(0.0004)
    assert images.settled and voice.settled


@pytest.mark.parametrize(
    ("status", "cost", "counts"),
    [
        ("done", 0.85, 0.85),
        ("rejected", 0.36, 0.36),
        ("rejected", None, 0.84),  # the service does not always know
        ("expired", 0.85, 0.85),
        ("failed", None, 0),
        ("pending", None, 0.84),
        ("stale", None, 0.84),
    ],
)
def test_what_a_clip_counts_by_how_it_ends(approved, fake, status, cost, counts):
    budget = approved(30)
    media = fake.media()
    request_id = clip(media, budget)
    fake.finish(request_id, status, cost_usd=cost)
    media.clip_status(budget, request_id)
    assert budget.spent() == pytest.approx(counts)


def test_asking_again_settles_once(approved, fake):
    budget = approved(30)
    media = fake.media()
    request_id = clip(media, budget)
    fake.finish(request_id, "done", cost_usd=0.85)
    media.clip_status(budget, request_id)
    media.clip_status(budget, request_id)
    assert budget.path.read_text().count('"settled"') == 1


def test_a_clip_from_elsewhere_is_not_settled_here(approved, fake):
    with pytest.raises(StudioError, match="request clip-9 is not in"):
        fake.media().clip_status(approved(30), "clip-9")


def test_a_refused_request_costs_nothing_and_keeps_its_words(approved, fake):
    budget = approved(30)
    fake.fail = httpx.Response(400, json={"detail": "Voice 'Nope' not found"})
    with pytest.raises(MediaError, match="^Voice 'Nope' not found$"):
        clip(fake.media(), budget)
    assert budget.spent() == 0


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ReadTimeout("slow"),
        httpx.RemoteProtocolError("dropped"),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={}),
        httpx.Response(502, json={"detail": "xAI refused it"}),
    ],
    ids=["timeout", "dropped", "not json", "no request id", "upstream failed"],
)
def test_an_uncertain_ending_is_counted_and_not_sent_again(approved, fake, failure):
    budget = approved(30)
    fake.fail = failure
    with pytest.raises(MediaError, match="It may have been charged"):
        clip(fake.media(), budget)
    assert len(fake.paid) == 1
    assert budget.spent() == pytest.approx(0.84)


def test_with_the_service_off_nothing_counts(approved, fake):
    budget = approved(30)
    media = fake.media()
    media.prices()
    fake.off = True
    with pytest.raises(MediaOff, match="media-services-start.sh"):
        clip(media, budget)
    assert budget.spent() == 0


def test_a_lost_answer_is_its_own_error(approved, fake):
    fake.fail = httpx.ReadTimeout("slow")
    with pytest.raises(LostAnswer):
        clip(fake.media(), approved(30))


def test_requests_side_by_side_cannot_pass_the_limit_together(approved, fake, monkeypatch):
    replay = Budget._replay

    def slowly(self, file):  # hold open the gap between reading the total and adding to it
        entries = replay(self, file)
        time.sleep(0.01)
        return entries

    monkeypatch.setattr(Budget, "_replay", slowly)
    budget = approved(0.84 * 3)
    media = fake.media()
    media.prices()

    def one(_):
        try:
            return clip(media, budget)
        except OverLimit:
            return None

    with ThreadPoolExecutor(12) as pool:
        sent = [r for r in pool.map(one, range(12)) if r]
    assert len(sent) == len(fake.paid) == 3
    assert budget.spent() == pytest.approx(2.52)


@pytest.mark.parametrize("line", ["{", '{"event": "sent", "id": "x"}', '{"event": "gift"}'])
def test_a_damaged_record_stops_spending(approved, fake, line):
    budget = approved(30)
    budget.path.write_text(line + "\n")
    with pytest.raises(StudioError, match="spend.jsonl:1: cannot be read"):
        clip(fake.media(), budget)
    assert fake.paid == []


def test_a_model_with_no_price_is_not_used(approved, fake):
    budget = approved(30)
    with pytest.raises(MediaError, match="no price for video-1.5"):
        fake.media().submit_clip(budget, "E01-S02", "Mara.", 6, resolution="4k")
    assert fake.paid == []


def test_a_form_error_is_readable(approved, fake):
    detail = [{"loc": ["body", "duration"], "msg": "Input should be less than 30"}]
    fake.fail = httpx.Response(422, json={"detail": detail})
    with pytest.raises(MediaError, match="body.duration: Input should be less than 30"):
        clip(fake.media(), approved(30))


def test_what_a_clip_request_holds(approved, fake):
    fake.media().submit_clip(approved(30), "E01-S02", "Mara.", 6, ["a", "b"], ["leo"])
    [(path, body)] = fake.paid
    assert path == "/api/imagine/video/generate"
    assert body == {
        "prompt": "Mara.",
        "model": "video-1.5",
        "duration": 6,
        "resolution": "720p",
        "aspect_ratio": "9:16",
        "reference_images": [{"file_id": "a"}, {"file_id": "b"}],
        "voices": ["leo"],
    }


def test_uploads_are_free(root, tmp_path, fake):
    picture = tmp_path / "MARA-front.png"
    picture.write_bytes(b"\x89PNG\r\n\x1a\n")
    media = fake.media()
    assert media.upload_picture(picture).startswith("file-")
    assert media.upload_clip_picture(picture).startswith("file-")
    assert fake.paid == []
    assert not list(root.rglob("spend.jsonl"))


def test_the_record_is_plain_lines(approved, fake):
    budget = approved(30)
    media = fake.media()
    fake.finish(request_id := clip(media, budget), "done", cost_usd=0.85)
    media.clip_status(budget, request_id)
    events = [json.loads(line)["event"] for line in budget.path.read_text().splitlines()]
    assert events == ["sent", "accepted", "settled"]
