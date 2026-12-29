"""Starting a shot from a still, or from where the last one stopped."""

import json

import pytest

from mstudio.approvals import NotApproved, hashes, plan_scope, write_approval
from mstudio.ffmpeg import run
from mstudio.page import show_episode
from mstudio.problem import StudioError
from mstudio.prompt import _only_named, write_prompt, write_still
from mstudio.series import plan_episode, read_cast
from mstudio.shoot import pick, prepare, shoot
from mstudio.starts import choose_start, last_frame, make_stills, read_starts

ONE = "sample/s01e01"


@pytest.fixture
def folder(root):
    return root / "sample/season-01/e01"


@pytest.fixture
def ready(root, fake, monkeypatch):
    """Everything chosen and approved, and clips that are real ones: red, ending on blue."""
    monkeypatch.setattr("mstudio.shoot.time.sleep", fake.finish_all)
    refs = root / "sample/refs"
    for name in read_cast("sample", root).assets.pictures:
        (refs / f"{name}.png").write_bytes(fake.picture + name.encode())
    voices = {"MARA": "iris", "JOEL-40": "rex", "voiceover": "leo"}
    (root / "sample/voices.json").write_text(json.dumps(voices))
    scope = plan_scope(ONE, root)
    write_approval(scope, 30, hashes(scope))


@pytest.fixture
def filmed(folder, root):
    """A take of a shot, chosen."""

    def film(shot: str, colour: str = "blue", take: int = 1) -> None:
        clip = folder / "takes" / shot / f"{take}.mp4"
        clip.parent.mkdir(parents=True, exist_ok=True)
        size = "s=90x160:r=24"
        run(
            *("-f", "lavfi", "-i", f"color=red:{size}:d=1.5"),
            *("-f", "lavfi", "-i", f"color={colour}:{size}:d=0.05"),
            *("-filter_complex", "concat=n=2", "-pix_fmt", "yuv420p", clip),
        )
        clip.with_suffix(".json").write_text(json.dumps({"status": "done", "url": "/x"}))
        pick(ONE, shot, take, print, root)

    return film


def shown(root, fake, shot: str) -> dict:
    return next(s for s in show_episode(ONE, fake.media(), root)["shots"] if s["id"] == shot)


def render(root, fake, *shots: str) -> list[str]:
    said: list[str] = []
    shoot(prepare(ONE, again=shots, root=root), fake.media(), said.append)
    return said


def test_the_last_frame_is_the_last_one(filmed, folder, tmp_path):
    filmed("E01-S01")
    raw = tmp_path / "pixel.rgb"
    run(
        "-i",
        last_frame(folder, "E01-S01", 1),
        "-vf",
        "scale=1:1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        raw,
    )
    red, _, blue = raw.read_bytes()
    assert blue > 200 > 50 > red
    assert last_frame(folder, "E01-S01", 9) is None


@pytest.mark.usefixtures("ready")
def test_a_shot_opens_on_the_last_frame_of_the_one_before(root, fake, filmed):
    filmed("E01-S01")
    choose_start(ONE, "E01-S02", "last", root=root)
    before = shown(root, fake, "E01-S02")
    assert before["start"]["kind"] == "last"
    assert "E01-S01-1.png" in before["start"]["url"]

    render(root, fake, "E01-S02")
    _, body = fake.paid[0]
    assert body["image_file_id"]
    assert body["prompt"].startswith("<IMAGE_0> is the first frame")
    assert "Mara and speaks with the voice from <AUDIO_0>" in body["prompt"]
    assert "The woman from <IMAGE_1>, <IMAGE_2> and <IMAGE_3> is Mara" in body["prompt"]
    assert len(body["reference_images"]) == 5  # the kitchen's own picture could disagree
    assert body["voices"] == ["iris", "rex"]
    assert before["price"] == pytest.approx(6 * 0.14 + 6 * 0.01)
    assert [t["old"] for t in shown(root, fake, "E01-S02")["takes"]] == [False]

    filmed("E01-S01", take=2)  # another take of the shot before
    assert [t["old"] for t in shown(root, fake, "E01-S02")["takes"]] == [True]


@pytest.mark.usefixtures("ready")
def test_a_shot_waits_for_the_one_before_it(root, fake):
    choose_start(ONE, "E01-S02", "last", root=root)
    shot = shown(root, fake, "E01-S02")
    assert shot["start"]["waits"] == "E01-S01 has no take chosen yet"
    assert (shot["to_render"], shot["to_pay"]) == (0, 0)
    with pytest.raises(StudioError, match="E01-S02 cannot start: E01-S01 has no take"):
        render(root, fake, "E01-S02")
    assert fake.paid == []

    said: list[str] = []  # the rest go on without it
    shoot(prepare(ONE, only=("E01-S01", "E01-S02"), root=root), fake.media(), said.append)
    assert len(fake.paid) == 2
    assert "E01-S02 is left for later: E01-S01 has no take chosen yet" in said


def test_the_first_shot_has_none_before_it(root):
    with pytest.raises(StudioError, match="is the first shot"):
        choose_start(ONE, "E01-S01", "last", root=root)
    with pytest.raises(StudioError, match="has no shot E01-S99"):
        choose_start(ONE, "E01-S99", "last", root=root)


@pytest.mark.usefixtures("ready")
def test_stills_are_made_chosen_and_opened_on(root, fake, filmed, folder):
    filmed("E01-S01")  # in the kitchen, as E01-S02 is
    start = shown(root, fake, "E01-S02")["start"]
    assert start["still_from"][0] == "a frame of E01-S01"
    assert start["still_price"] == pytest.approx(2 * (0.08 + 5 * 0.01))

    make_stills(ONE, "E01-S02", fake.media(), print, root)
    path, body = fake.paid[0]
    assert (path, body["n"], len(body["references"])) == ("/api/imagine/generate", 2, 5)
    assert body["prompt"].startswith("This is the same place as <IMAGE_0>")
    assert "up late" not in body["prompt"]  # speech would be written on the picture

    with pytest.raises(StudioError, match="has no still 3"):
        choose_start(ONE, "E01-S02", "still", 3, root)
    choose_start(ONE, "E01-S02", "still", 2, root)
    start = shown(root, fake, "E01-S02")["start"]
    assert (start["kind"], start["still"], len(start["stills"])) == ("still", 2, 2)
    render(root, fake, "E01-S02")
    assert fake.paid[1][1]["image_file_id"]

    choose_start(ONE, "E01-S02", "fresh", root=root)
    assert read_starts(folder) == {}
    assert [t["old"] for t in shown(root, fake, "E01-S02")["takes"]] == [True]


@pytest.mark.usefixtures("ready")
def test_a_still_paid_for_and_lost_is_fetched_for_free(root, fake, folder):
    make_stills(ONE, "E01-S02", fake.media(), print, root)
    for still in (folder / "takes/stills/E01-S02").glob("*.png"):
        still.unlink()
    make_stills(ONE, "E01-S02", fake.media(), print, root)
    assert len(fake.paid) == 1
    assert len(shown(root, fake, "E01-S02")["start"]["stills"]) == 2


def test_stills_need_an_approved_budget(root, fake):
    with pytest.raises(NotApproved):
        make_stills(ONE, "E01-S02", fake.media(), print, root)
    assert fake.paid == []


def test_what_an_image_model_is_sent(root):
    cast = read_cast("sample", root)
    shots = {p.shot.id: p.shot for p in plan_episode(ONE, root).shots}
    text, pictures = write_still(shots["E01-S02"], cast.assets, cast.refs, framed=False)
    assert pictures[:2] == ["MARA-front", "MARA-full-coat"]  # a face, and what is worn
    assert "KITCHEN" in pictures
    assert len(pictures) == 5
    assert "The setting is the place in <IMAGE_4>." in text
    framed = write_prompt(shots["E01-S06"], cast.assets, cast.refs, framed=True)
    assert "PORCH" not in framed.pictures
    assert "is the one from <IMAGE_1>." in framed.text


@pytest.mark.usefixtures("ready")
def test_a_take_from_before_places_were_called_settings_still_holds(root, fake, folder):
    render(root, fake, "E01-S01")
    note = folder / "takes/E01-S01/1.json"
    was = json.loads(note.read_text())
    was["prompt"] = was["prompt"].replace("setting is the place", "kitchen is the one")
    del was["start"]
    note.write_text(json.dumps(was))
    assert [t["old"] for t in shown(root, fake, "E01-S01")["takes"]] == [False]


def test_a_still_shows_what_it_is_told_and_only_who_is_named(root):
    cast = read_cast("sample", root)
    shot = next(p.shot for p in plan_episode(ONE, root).shots if p.shot.id == "E01-S02")

    def still(words):
        return write_still(shot, cast.assets, cast.refs, False, words)

    text, pictures = still("Mara sits alone at the table.")
    assert "One photograph: Mara sits alone at the table." in text
    assert "still in his coat" not in text  # what happens later in the shot
    assert not any("JOEL" in name for name in pictures)
    assert "Joel" not in text
    assert "MARA-front" in pictures
    assert "KITCHEN" in pictures
    everyone = still("An empty doorway.")[1]
    assert any("JOEL" in name for name in everyone)
    assert any("MARA" in name for name in everyone)


def test_someone_can_be_called_by_a_short_name():
    cast = frozenset({"JOEL", "OLD-JOEL", "MARA"})
    old = ("OLD-JOEL", "MARA", "PORCH")
    assert _only_named(old, "Joel reads", cast) == ("OLD-JOEL", "PORCH")
    both = ("JOEL", "OLD-JOEL")
    assert _only_named(both, "Old Joel reads", cast) == ("OLD-JOEL",)
    assert _only_named(both, "Joel reads", cast) == ("JOEL",)


@pytest.mark.usefixtures("ready")
def test_a_stills_words_are_kept_for_the_next_ones(root, fake, folder):
    script = (folder / "script.md").read_bytes()
    own = shown(root, fake, "E01-S02")
    assert own["start"]["still_words"] == own["words"]
    words = "Mara sits alone at the table."
    make_stills(ONE, "E01-S02", fake.media(), print, root, words)
    assert words in fake.paid[0][1]["prompt"]
    assert shown(root, fake, "E01-S02")["start"]["still_words"] == words
    assert (folder / "script.md").read_bytes() == script
    with pytest.raises(StudioError, match="say what the still shows"):
        make_stills(ONE, "E01-S02", fake.media(), print, root, " ")
    assert len(fake.paid) == 1


@pytest.mark.usefixtures("ready")
def test_a_scene_picks_up_where_it_stopped_after_an_interruption(root, fake, filmed, folder):
    script = folder / "script.md"
    text = script.read_text()
    script.write_text(text.replace("Refs: MARA, JOEL-40, KITCHEN", "Refs: MARA, JOEL-40, PORCH"))
    scope = plan_scope(ONE, root)
    write_approval(scope, 30, hashes(scope))
    ends = shown(root, fake, "E01-S03")["start"]["ends"]
    assert [end["shot"] for end in ends] == ["E01-S02"]
    filmed("E01-S01")
    filmed("E01-S02")
    ends = shown(root, fake, "E01-S03")["start"]["ends"]
    assert [end["shot"] for end in ends] == ["E01-S02", "E01-S01"]
    assert all(end["url"] or end["waits"] for end in ends)

    choose_start(ONE, "E01-S03", "last", root=root, of="E01-S01")
    assert read_starts(folder) == {"E01-S03": {"from": "last", "of": "E01-S01"}}
    start = shown(root, fake, "E01-S03")["start"]
    assert (start["kind"], start["last"]) == ("last", "E01-S01")
    assert "E01-S01-1.png" in start["url"]
    render(root, fake, "E01-S03")
    assert [t["old"] for t in shown(root, fake, "E01-S03")["takes"]] == [False]
    filmed("E01-S02", take=2)  # not what it opens on
    assert [t["old"] for t in shown(root, fake, "E01-S03")["takes"]] == [False]
    filmed("E01-S01", take=2)
    assert [t["old"] for t in shown(root, fake, "E01-S03")["takes"]] == [True]

    with pytest.raises(StudioError, match="E01-S04 does not come before E01-S03"):
        choose_start(ONE, "E01-S03", "last", root=root, of="E01-S04")
    choose_start(ONE, "E01-S03", "last", root=root, of="E01-S02")
    assert read_starts(folder) == {"E01-S03": {"from": "last"}}
    (folder / "starts.json").write_text('{"E01-S03": {"from": "last", "of": "E01-S99"}}')
    start = shown(root, fake, "E01-S03")["start"]
    assert start["waits"] == "E01-S99 does not come before it any more"


def test_whether_a_scene_stays_where_the_one_before_it_was(root, fake):
    starts = [s["start"] for s in show_episode(ONE, fake.media(), root)["shots"]]
    assert [s["before"] for s in starts[:2]] == [None, "E01-S01"]
    # The first has none before it, 4 and 5 are of a prop in no named place, and 6 is a flashback.
    assert [s["same_place"] for s in starts] == [False, True, True, None, None, False]
