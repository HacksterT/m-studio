"""Words on the picture. The cuts are real, on plain grey clips, so any other mark is text."""

import json
import shutil

import pytest

from conftest import SAMPLE
from mstudio import captions, ffmpeg, lettering
from mstudio import cut as cutting
from mstudio.captions import Word
from mstudio.cli import main
from mstudio.ffmpeg import binary, probe, run
from mstudio.lettering import (
    HEIGHT,
    SAFE_BOTTOM,
    SAFE_TOP,
    WIDTH,
    Design,
    Event,
    balance,
    check_places,
    escape,
    note_text,
    read_design,
    verse_text,
    write_ass,
)
from mstudio.problem import StudioError

ONE, TWO = "sample/s01e01", "sample/s01e02"
SHOTS = {
    "e01": [f"E01-S0{i}" for i in range(1, 7)],
    "e02": ["E02-S01", "E02-S02", "E02-S02b", "E02-S03", "E02-S04", "E02-S05"],
}
TICKET = 'Mill Road → Harbor: 2 seats, "window"'
GREY = 0x90

needs_ffmpeg = pytest.mark.skipif(not ffmpeg.FULL.is_dir(), reason="needs ffmpeg-full")


def note(text: str, **more) -> Event:
    look = {"x": 50, "y": 42, "turn": 2, "size": 84, "font": None} | more
    return Event(text, 0, 24, "note", note_text(text, **look))


# The text file


def test_each_style():
    text = write_ass([note("Hi"), Event("c", 30, 60, "caption", "Yes", True)], Design())
    assert "Style: note,Caveat,84,&H19933A1F," in text  # blue, green, red, after 10 percent clear
    assert "Style: printed,IBM Plex Sans SmBld,52," in text
    assert "Style: caption,IBM Plex Sans SmBld,60,&H00FFFFFF," in text
    assert "Style: card,EB Garamond," in text
    assert "Dialogue: 0,0:00:00.00,0:00:01.00,note,{\\pos(540,806)\\frz2\\fs84}Hi" in text
    assert "Dialogue: 0,0:00:01.25,0:00:02.50,caption,{\\fad(300,200)}Yes" in text


def test_marks_that_ass_reads_as_commands_are_escaped():
    assert escape('it\'s "late": 2 → 3, ok') == 'it\'s "late": 2 → 3, ok'
    assert escape("{\\b1}") == "\\{\\\u200bb1\\}"
    assert escape("two\nlines") == "two lines"
    assert "\\fnReenie Beanie" in note_text("x", 1, 1, 0, 9, "Reenie Beanie")


def test_a_verse_is_set_in_three_to_five_even_lines():
    words = "Be still, and know that I am God."
    assert balance(words, 3) == ["Be still,", "and know that", "I am God."]
    for verse in (words, "word " * 60):
        shown = verse_text(verse, "Psalm 46:10 (KJV)").split("}", 1)[1].split("\\N{", 1)[0]
        assert 3 <= len(shown.split("\\N")) <= 5
        assert shown.replace("\\N", " ") == verse.strip()
    assert "PSALM 46:10 (KJV)" in verse_text(words, "Psalm 46:10 (KJV)")


def test_a_design_that_would_do_nothing_is_refused(tmp_path):
    assert read_design(tmp_path) == Design()
    bad = {"note_font": "Comic Sans", "note_color": "blue", "note_opacity": 0, "size": 3}
    (tmp_path / "lettering.json").write_text(json.dumps(bad | {"end_card": "x"}))
    with pytest.raises(StudioError) as e:
        read_design(tmp_path)
    for problem in ("note_font", "note_color", "note_opacity", "has size", "end_card"):
        assert problem in str(e.value)


def test_every_font_has_its_licence():
    fonts = {p.stem.split("-")[0] for p in lettering.FONT_DIR.glob("*.ttf")}
    assert fonts == {p.stem.split("-")[0] for p in (lettering.FONT_DIR / "licences").iterdir()}


# Drawing it


@needs_ffmpeg
@pytest.mark.parametrize(
    ("event", "problem"),
    [
        (note("Good"), None),
        (note("High", y=8), "too high"),
        (note("Low", y=82), "too low"),
        (note("Tall", y=70, size=700), "too low"),
        (note("Wide", x=2), "runs off the side"),
        (note("Gone", x=300), "outside the frame"),
        (Event("c", 0, 9, "caption", "One line"), None),
        (Event("c", 0, 9, "caption", "Four lines of it " * 6), None),
    ],
)
def test_words_must_stay_where_a_phone_shows_them(tmp_path, event, problem):
    found = check_places([event], Design(), tmp_path)
    assert (problem in found[0]) if problem else found == []


@needs_ffmpeg
def test_a_mark_the_font_lacks_is_refused(tmp_path):
    with pytest.raises(StudioError, match="Caveat could not draw all of its text. It has no →"):
        check_places([note("Mill Road → Harbor")], Design(), tmp_path)


@needs_ffmpeg
def test_a_mark_no_font_has_is_refused_too(tmp_path):
    with pytest.raises(StudioError, match="Caveat could not draw all of its text. It has no 😀"):
        check_places([note("Yes 😀")], Design(), tmp_path)


@needs_ffmpeg
@pytest.mark.parametrize("font", lettering.FONTS)
def test_every_font_is_the_one_in_the_repo(tmp_path, font):
    assert check_places([note('it\'s "late": (2)', font=font)], Design(), tmp_path) == []


@needs_ffmpeg
def test_braces_and_backslashes_are_drawn(tmp_path):
    def ink(text: str) -> int:
        check_places([note(text, turn=0)], Design(), tmp_path)
        return (tmp_path / "places.raw").read_bytes().count(255)

    plain = ink("ab")
    for text in ("{ab}", "a\\b", "\\ab", "a\\Nb"):
        assert ink(text) > plain, text
    assert ink("a\\hb") > ink("ahb") - 200  # \h alone would be a space


def test_without_the_filter_nothing_is_made(tmp_path, monkeypatch):
    monkeypatch.setattr(lettering, "has_filter", lambda name: False)
    monkeypatch.setattr(lettering, "run", lambda *a, **k: pytest.fail("FFmpeg was started"))
    with pytest.raises(StudioError, match="brew install ffmpeg-full"):
        check_places([note("x")], Design(), tmp_path)


# Whole cuts


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """Both sample episodes cut, with every word they have."""
    if not ffmpeg.FULL.is_dir():
        pytest.skip("needs ffmpeg-full")
    root = tmp_path_factory.mktemp("words") / "series"
    shutil.copytree(SAMPLE, root / "sample")
    season = root / "sample/season-01"
    (season / "e01/timeline.json").unlink()
    clip = root / "clip.mp4"
    run(
        *("-f", "lavfi", "-i", f"color=0x{GREY:x}{GREY:x}{GREY:x}:s=360x640:r=24:d=1"),
        *("-f", "lavfi", "-i", "aevalsrc=0.1*sin(2*PI*200*t):d=1:s=48000"),
        *("-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", clip),
    )
    (season / "e01/vo").mkdir()
    run("-f", "lavfi", "-i", "aevalsrc=0.1*sin(2*PI*900*t):d=0.5", season / "e01/vo/E01-S05.wav")
    heard = [Word(w, 0.2, 0.9) for w in "You're up late Couldn't sleep".split()]
    with pytest.MonkeyPatch.context() as m:
        m.setattr(cutting, "PRESET", "ultrafast")
        m.setattr(captions, "hear", lambda sound: heard)
        for episode, shots in SHOTS.items():
            folder = season / episode
            for shot in shots:
                take = folder / "takes" / shot / "1.mp4"
                take.parent.mkdir(parents=True)
                shutil.copy(clip, take)
            (folder / "picks.json").write_text(json.dumps({s: {"take": 1} for s in shots}))
            name = f"sample/s01{episode}"
            assert main(["timeline", name], root) == 0
            path = folder / "timeline.json"
            data = json.loads(path.read_text())
            data |= {"music": [], "sting": None}
            for shot in data["shots"]:
                for item in (*shot["vo"], *shot["overlays"]):
                    item["at"] = 0.25
            for card in data["cards"]:
                if card["kind"] == "verse":
                    card["still"]["at"] = 0.5
            path.write_text(json.dumps(data))
            assert main(["captions", name], root) == 0
            assert main(["cut", name], root) == 0
        yield season


def marks(path, at: float) -> list[tuple[int, int]]:
    """Where a frame is not the plain grey it was: (x, y), a sample of every 4th pixel."""
    raw = path.with_name("frame.raw")
    size = f"scale={WIDTH // 4}:{HEIGHT // 4}:flags=neighbor,format=gray"
    run("-ss", f"{at}", "-i", path, "-frames:v", "1", "-vf", size, "-f", "rawvideo", raw)
    seen, wide = raw.read_bytes(), WIDTH // 4
    plain = seen[0]
    return [(i % wide * 4, i // wide * 4) for i, v in enumerate(seen) if abs(v - plain) > 24]


def box(found: list[tuple[int, int]]) -> tuple[int, int, int, int]:
    xs, ys = [x for x, _ in found], [y for _, y in found]
    return min(xs), min(ys), max(xs), max(ys)


def test_words_are_where_they_should_be_and_nowhere_else(made):
    one, two = made / "e01/out/cut.mp4", made / "e02/out/cut.mp4"
    assert marks(one, 0.5) == marks(one, 3.5) == marks(one, 5.5) == []
    left, top, right, bottom = box(marks(one, 1.6))  # a caption
    assert HEIGHT * 0.68 < top and bottom < SAFE_BOTTOM
    assert abs((left + right) / 2 - WIDTH / 2) < 20
    assert marks(one, 4.1) == []  # before the note
    left, top, right, bottom = box(marks(one, 4.8))
    assert abs((top + bottom) / 2 - HEIGHT * 0.42) < 30  # and the voiceover has no caption
    left, top, right, bottom = box(marks(two, 3.8))  # the ticket
    assert abs((top + bottom) / 2 - HEIGHT * 0.42) < 30
    assert SAFE_TOP < top


def test_cards_follow_the_shots(made):
    assert probe(made / "e01/out/cut.mp4").seconds == pytest.approx(6 + 5 + 3, abs=0.05)
    assert probe(made / "e02/out/cut.mp4").seconds == pytest.approx(6 + 5 + 5 + 3, abs=0.05)
    data = json.loads((made / "e02/timeline.json").read_text())
    first, second, end = data["cards"]
    assert first["text"] == "A friend loveth at all times, and a brother is born for adversity."
    assert (first["reference"], second["reference"]) == (
        "Proverbs 17:17 (KJV)",
        "Psalm 46:10 (KJV)",
    )
    assert end["lines"] == ["The end of the sample.", "Read Proverbs 17:17."]
    for at in (8, 13, 17.5):
        assert marks(made / "e02/out/cut.mp4", at)


def test_a_verse_is_over_a_darkened_still_and_the_end_is_black(made):
    def corner(at: float) -> int:
        raw = made / "corner.raw"
        run("-ss", f"{at}", "-i", made / "e01/out/cut.mp4", "-frames:v", "1", "-vf",
            "crop=40:40:0:0,scale=1:1,format=gray", "-f", "rawvideo", raw)  # fmt: skip
        return raw.read_bytes()[0]

    shot, verse, end = corner(0.5), corner(8), corner(12.5)
    assert verse - 16 == pytest.approx((shot - 16) * 0.4, abs=12)
    assert end <= 16


def test_the_ticket_is_the_scripts(made):
    data = json.loads((made / "e02/timeline.json").read_text())
    (ticket,) = data["shots"][3]["overlays"]
    assert (ticket["text"], ticket["style"]) == (TICKET, "printed")


@pytest.fixture
def folder(made, tmp_path):
    shutil.copytree(made.parents[1], tmp_path / "series")
    return tmp_path / "series/sample/season-01/e01"


def recut(folder, how) -> int:
    path = folder / "timeline.json"
    data = json.loads(path.read_text())
    how(data)
    path.write_text(json.dumps(data))
    return main(["cut", ONE], folder.parents[2])


def test_every_part_of_an_overlay_can_be_edited(folder, monkeypatch):
    monkeypatch.setattr(cutting, "PRESET", "ultrafast")

    def edit(data):
        data["shots"][0]["overlays"] = [
            {"text": "Hi", "x": 30, "y": 25, "turn": 0, "size": 160, "at": 0.25, "seconds": 0.5}
        ]

    assert recut(folder, edit) == 0
    cut = folder / "out/cut.mp4"
    assert marks(cut, 0.1) == marks(cut, 0.85) == []
    left, top, right, bottom = box(marks(cut, 0.5))
    assert abs((left + right) / 2 - WIDTH * 0.3) < 25
    assert abs((top + bottom) / 2 - HEIGHT * 0.25) < 40
    assert bottom - top > 60


@pytest.mark.parametrize(
    ("how", "message"),
    [
        (lambda d: d["cards"][0].update(text="Be still and know that I am God."), "not what the"),
        (lambda d: d["cards"][0].update(reference="Psalm 46:11 (KJV)"), "not what the"),
        (lambda d: d["cards"][0]["still"].update(at=4), "seconds into E01-S05, after its end"),
        (lambda d: d["shots"][4]["overlays"][0].update(y=85), "too low"),
        (lambda d: d["shots"][4]["overlays"][0].update(text="to → fro"), "It has no →"),
    ],
)
def test_words_that_are_wrong_stop_the_cut_before_anything_is_converted(
    folder, monkeypatch, capsys, how, message
):
    monkeypatch.setattr(cutting, "run", lambda *a, **k: pytest.fail("FFmpeg was started"))
    before = (folder / "out/cut.mp4").read_bytes()
    assert recut(folder, how) == 1
    assert message in capsys.readouterr().err
    assert (folder / "out/cut.mp4").read_bytes() == before


def test_a_cut_without_the_filter_is_refused(folder, monkeypatch, capsys):
    monkeypatch.setattr(lettering, "has_filter", lambda name: False)
    before = (folder / "out/cut.mp4").read_bytes()
    assert recut(folder, lambda d: None) == 1
    assert "ffmpeg-full" in capsys.readouterr().err
    assert (folder / "out/cut.mp4").read_bytes() == before


def test_missing_captions_are_named(folder, capsys, monkeypatch):
    monkeypatch.setattr(cutting, "PRESET", "ultrafast")
    (folder / "captions.json").unlink()
    assert recut(folder, lambda d: None) == 0
    assert "No captions for E01-S02, E01-S03" in capsys.readouterr().out
    assert marks(folder / "out/cut.mp4", 1.6) == []


def test_captions_from_an_older_take_are_not_drawn(folder, capsys, monkeypatch):
    monkeypatch.setattr(cutting, "PRESET", "ultrafast")
    path = folder / "captions.json"
    made = json.loads(path.read_text())
    made["E01-S02"]["sound"] = "another take"
    path.write_text(json.dumps(made))
    assert recut(folder, lambda d: None) == 0
    assert "No captions for E01-S02, or a new take since" in capsys.readouterr().out
    assert marks(folder / "out/cut.mp4", 1.6) == []
    assert marks(folder / "out/cut.mp4", 2.6)  # the next line still has its own


def test_a_logo_goes_on_the_end_card(folder, monkeypatch):
    monkeypatch.setattr(cutting, "PRESET", "ultrafast")
    logo = folder.parents[1] / "logo.png"
    run("-f", "lavfi", "-i", "color=red:s=100x100", "-frames:v", "1", logo)
    assert recut(folder, lambda d: None) == 0
    middle = [y for x, y in marks(folder / "out/cut.mp4", 12.5) if abs(x - WIDTH / 2) < 8]
    assert min(abs(y - HEIGHT * 0.47) for y in middle) < 8


def test_ffmpeg_is_asked_what_it_can_draw():
    try:
        binary("ffmpeg")
    except StudioError:
        pytest.skip("needs FFmpeg")
    assert ffmpeg.has_filter("scale")
    assert not ffmpeg.has_filter("no_such_filter")
