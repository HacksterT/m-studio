"""The timeline: made from the script, edited by hand, and strict about mistakes."""

import json

import pytest

from mstudio.cli import main
from mstudio.files import write_picks
from mstudio.problem import StudioError
from mstudio.timeline import read_timeline, render

ONE = "sample/s01e01"


@pytest.fixture
def folder(root):
    return root / "sample" / "season-01" / "e01"


@pytest.fixture
def timeline(root, folder, capsys):
    """Run the command on Episode 1. Returns the file's contents and what was said."""

    def run() -> tuple[dict, str]:
        assert main(["timeline", ONE], root) == 0
        return json.loads((folder / "timeline.json").read_text()), capsys.readouterr().out

    return run


@pytest.fixture
def change(folder):
    """Edit the timeline as a person would."""

    def edit(how) -> None:
        path = folder / "timeline.json"
        data = json.loads(path.read_text())
        how(data)
        path.write_text(json.dumps(data))

    return edit


def choose(folder, **takes: int) -> None:
    write_picks(folder, {f"E01-{shot}": {"take": n} for shot, n in takes.items()})


def test_the_first_timeline_of_an_episode(timeline, folder):
    (folder / "timeline.json").unlink()
    choose(folder, S01=2, S05=1)
    made, said = timeline()
    assert [s["id"] for s in made["shots"]] == [f"E01-S0{n}" for n in range(1, 7)]
    assert [s["take"] for s in made["shots"]] == [2, None, None, None, 1, None]
    assert made["shots"][4]["vo"] == [{"file": "vo/E01-S05", "at": 0.8, "gain_db": 0}]
    # The last 15 seconds are S04 to S06, and the voiceover on S05 is inside them.
    assert [(m["file"], m["from"], m["at"], m["to"]) for m in made["music"]] == [
        ("theme", "E01-S04", 0, "E01-S06")
    ]
    assert made["sting"] == {"file": "sting", "shot": "E01-S06", "at": 5, "gain_db": -6}
    (note,) = made["shots"][4]["overlays"]
    assert (note["text"], note["style"]) == ("I should have mailed it. (J.)", "note")
    assert [s["overlays"] for s in made["shots"] if s["id"] != "E01-S05"] == [[]] * 5
    verse, end = made["cards"]
    assert (verse["text"], verse["seconds"]) == ("Be still, and know that I am God.", 5)
    assert verse["still"] == {"shot": "E01-S05", "at": 2}
    assert (end["lines"], end["seconds"]) == (["A sample series.", "Read Psalm 46:10."], 3)
    assert "No take chosen yet: E01-S02, E01-S03, E01-S04, E01-S06" in said


def test_the_sample_keeps_the_timeline_the_command_writes(timeline, folder):
    kept = (folder / "timeline.json").read_text()
    (folder / "timeline.json").unlink()
    timeline()
    assert (folder / "timeline.json").read_text() == kept


def test_music_starts_part_way_into_a_shot_and_joins_up(timeline, folder, edit):
    script = "season-01/e01/script.md"
    edit(script, "**E01-S04** · 5s", "**E01-S04** · 8s")
    edit(script, '- S05: "I should have mailed it."', '- S01: "I should."\n- S02: "I did not."')
    (folder / "timeline.json").unlink()
    made, _ = timeline()
    assert [(m["from"], m["at"], m["to"]) for m in made["music"]] == [
        ("E01-S01", 0, "E01-S02"),
        ("E01-S04", 3, "E01-S06"),
    ]


def test_two_lines_on_one_shot_have_a_file_each(timeline, folder, edit):
    edit("season-01/e01/script.md", '- S05: "I should', '- S05: "Late."\n- S05: "I should')
    (folder / "timeline.json").unlink()
    vo = timeline()[0]["shots"][4]["vo"]
    assert [(v["file"], v["at"]) for v in vo] == [("vo/E01-S05", 0.8), ("vo/E01-S05-2", 2.8)]


def test_a_new_pick_changes_only_that_take(timeline, change, folder):
    choose(folder, S01=1, S02=1, S03=1, S04=1, S05=1, S06=1)
    timeline()

    def by_hand(data):
        data["shots"].insert(0, data["shots"].pop(2))  # S03 first
        data["shots"][0] |= {"start": 0.5, "end": 2.5, "gain_db": -3}
        data["shots"][4]["vo"] = []
        data["music"][0]["gain_db"] = -24
        data["sting"] = None

    change(by_hand)
    before, _ = timeline()
    choose(folder, S01=1, S02=1, S03=2, S04=1, S05=1, S06=1)
    after, said = timeline()
    assert "E01-S03 is now take 2" in said
    assert "still trimmed as take 1 was" in said
    assert after["shots"][0]["take"] == 2
    after["shots"][0]["take"] = 1
    assert after == before


def test_a_shot_taken_out_by_hand_stays_out_and_is_mentioned(timeline, change):
    change(lambda data: data["shots"].pop(1))
    after, said = timeline()
    assert "E01-S02" not in [s["id"] for s in after["shots"]]
    assert 'To use it, add {"id": "E01-S02"} in place' in said
    change(lambda data: data["shots"].insert(1, {"id": "E01-S02"}))
    assert "To use it" not in timeline()[1]


def test_what_is_read_is_what_was_written(folder):
    path = folder / "timeline.json"
    assert render(read_timeline(path)) == path.read_text()


@pytest.mark.parametrize(
    ("how", "message"),
    [
        (lambda d: d["shots"][0].update(strat=1), "E01-S01 has strat, which is not used here"),
        (lambda d: d["shots"][0].update(start="1"), "E01-S01: start is not a number"),
        (lambda d: d["shots"][0].update(start=-1), "E01-S01: start is before the start"),
        (lambda d: d["shots"][0].update(start=2, end=1), "E01-S01 ends at 1, before it starts"),
        (lambda d: d["shots"][0].update(take="2"), "E01-S01: take is not a take's number"),
        (lambda d: d["shots"][4]["vo"][0].pop("file"), r"E01-S05 vo\[0\] has no file"),
        (lambda d: d["shots"].append({"id": "E01-S01"}), "E01-S01 is in shots 2 times"),
        (lambda d: d["shots"].clear(), "shots is empty"),
        (lambda d: d["music"][0].update(to="E01-S09"), r"music\[0\] names E01-S09"),
        (lambda d: d["music"][0].update(to="E01-S01"), "runs from E01-S04 back to E01-S01"),
        (lambda d: d["music"][0].pop("from"), r"music\[0\] has no from"),
        (lambda d: d["sting"].update(shot="E01-S09"), "sting names E01-S09"),
        (lambda d: d.update(version=2), "version is 2, and this reads 1"),
        (lambda d: d.update(shots={}), "shots is not a list"),
        (lambda d: note(d).update(text=" "), r"E01-S05 overlays\[0\]: text has no words"),
        (lambda d: note(d).update(style="neon"), 'style is not "note" or "printed"'),
        (lambda d: note(d).update(font=["Arial"]), "font is not one of Caveat"),
        (lambda d: note(d).update(size=0), "size is not above zero"),
        (lambda d: note(d).update(colour="red"), "has colour, which is not used here"),
        (lambda d: d["cards"][0].update(kind="title"), r"cards\[0\] is not a card"),
        (lambda d: d["cards"][0].update(seconds=None), "seconds is not a number"),
        (lambda d: d["cards"][0].pop("still"), r"cards\[0\] has no still"),
        (lambda d: d["cards"][0]["still"].update(shot="E01-S09"), "has a still of E01-S09"),
        (lambda d: d["cards"][1].update(lines="Read it"), "lines is not a list"),
    ],
)
def test_a_mistake_is_named(folder, change, how, message):
    change(how)
    with pytest.raises(StudioError, match=message):
        read_timeline(folder / "timeline.json")


def note(data: dict) -> dict:
    return data["shots"][4]["overlays"][0]


def test_notes_take_their_look_from_the_script(timeline, folder, edit):
    script = "season-01/e01/script.md"
    edit(
        script,
        "- S05, handwritten in blue: *I should have mailed it. (J.)*",
        """\
- S05, handwritten in blue: *One.*
- S05, in different handwriting: *Two.*
- S01, typed on a receipt: *Three.*
- S02: *Four.*
- S03: her phone lights up with a name we do not see""",
    )
    (folder / "timeline.json").unlink()
    made, said = timeline()
    looks = [
        (o["text"], o["style"], o["font"], o["y"]) for s in made["shots"] for o in s["overlays"]
    ]
    assert looks == [
        ("Three.", "printed", None, 42),
        ("Four.", "note", None, 42),
        ("One.", "note", None, 42),
        ("Two.", "note", "Homemade Apple", 56),
    ]
    assert made["cards"][0]["still"]["shot"] == "E01-S01"
    assert "need a person" in said and "S03: her phone lights up" in said


def test_a_series_sets_its_own_end_card(timeline, folder, root):
    (root / "sample/lettering.json").write_text('{"end_card": ["One.", "Two, {reference}."]}')
    (folder / "timeline.json").unlink()
    assert timeline()[0]["cards"][-1]["lines"] == ["One.", "Two, Psalm 46:10."]
    (root / "sample/lettering.json").unlink()
    (folder / "timeline.json").unlink()
    assert timeline()[0]["cards"][-1]["lines"] == ["Psalm 46:10"]


def test_words_missing_from_an_edited_timeline_are_mentioned(timeline, change):
    def strip(data):
        data["shots"][4]["overlays"], data["cards"] = [], []

    change(strip)
    made, said = timeline()
    assert made["cards"] == []
    assert 'E01-S05 has a note in the script and not here: "I should have mailed it. (J.)"' in said
    assert "a verse card that is not here: Psalm 46:10 (KJV)" in said
    assert "There is no end card here" in said


def test_every_mistake_is_named_at_once(folder, change):
    def two(data):
        data["shots"][0]["start"] = "x"
        data["shots"][1]["gain"] = 3

    change(two)
    with pytest.raises(StudioError, match="E01-S01(.|\n)*E01-S02"):
        read_timeline(folder / "timeline.json")


def test_broken_json_gives_its_line(folder):
    (folder / "timeline.json").write_text('{\n  "version": 1,\n  oops\n}')
    with pytest.raises(StudioError, match=r"timeline.json:3: is not JSON"):
        read_timeline(folder / "timeline.json")
