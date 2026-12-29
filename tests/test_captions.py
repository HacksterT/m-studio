"""Timing the script's words from a list of heard ones. The speech model itself is never run."""

import json
import sys

import pytest

from mstudio import captions
from mstudio.captions import Caption, Word, same_words, time_lines
from mstudio.cli import main
from mstudio.shoot import Reel

ONE = "sample/s01e01"

# What a speech model says of E01-S02, with its own punctuation and one word wrong.
HEARD = [
    Word("You", 0.4, 0.6),
    Word("are", 0.6, 0.7),
    Word("up", 0.7, 0.9),
    Word("light", 0.9, 1.3),
    Word("couldn't", 2.0, 2.4),
    Word("sleep", 2.4, 2.9),
]


@pytest.fixture
def folder(root, monkeypatch):
    """Episode 1 with a clip for each shot and a voiceover, and words heard in two of them."""
    folder = root / "sample/season-01/e01"
    data = json.loads((folder / "timeline.json").read_text())
    for shot in data["shots"]:
        shot["take"] = 1
        clip = Reel(folder).path(shot["id"], 1, ".mp4")
        clip.parent.mkdir(parents=True)
        clip.write_bytes(shot["id"].encode())
    (folder / "timeline.json").write_text(json.dumps(data))
    (folder / "vo").mkdir()
    (folder / "vo/E01-S05.wav").write_bytes(b"voice")
    heard = {"E01-S02": HEARD, "E01-S03": [Word(w, i, i + 0.5) for i, w in
                                           enumerate(["He", "kept", "it."])]}  # fmt: skip

    def hear(sound):
        return heard.get(sound.parent.name, [Word("I should have mailed it", 0.1, 1.5)])

    monkeypatch.setattr(captions, "hear", hear)
    return folder


def test_words_are_the_scripts_and_times_are_the_clips():
    shown, differs = time_lines(("You're up late.", "Couldn't sleep."), HEARD)
    assert [c.text for c in shown] == ["You're up late.", "Couldn't sleep."]
    assert (shown[0].at, shown[1].at) == (0.4, 2.0)
    assert shown[0].end == pytest.approx(1.7)
    assert differs == [("You're up late.", "You are up light")]


def test_words_said_as_written_are_not_flagged():
    heard = [
        Word("it's", 0, 0.3),
        Word("LATE,", 0.3, 0.8),
        Word("I", 1, 1.1),
        Word("can not", 1.1, 2),
    ]
    assert time_lines(("It is late.", "I can't!"), heard)[1] == []


def test_a_word_never_heard_is_given_the_gap_it_belongs_in():
    heard = [Word("one", 1, 1.4), Word("four", 3, 3.4)]
    shown, differs = time_lines(("one two three", "four"), heard)
    assert shown[0].at == 1
    assert shown[0].end == 3  # not past the next line
    assert differs == [("one two three", "one")]


def test_an_extra_word_is_flagged():
    heard = [Word("He", 0, 0.2), Word("really", 0.2, 0.5), Word("kept", 0.5, 1), Word("it", 1, 1.2)]
    assert time_lines(("He kept it.",), heard)[1] == [("He kept it.", "He really kept it")]


def test_silence_still_gives_captions_and_flags_every_line():
    shown, differs = time_lines(("He kept it.", "Yes."), [])
    assert [c.text for c in shown] == ["He kept it.", "Yes."]
    assert [heard for _, heard in differs] == ["nothing", "nothing"]


def test_a_long_line_breaks_where_the_sense_does():
    line = "I kept every letter you sent. I never opened one, not even the last."
    words = line.split()
    shown, _ = time_lines((line,), [Word(w, i * 0.3, i * 0.3 + 0.3) for i, w in enumerate(words)])
    assert [c.text for c in shown] == [
        "I kept every letter you sent.",
        "I never opened one, not even the last.",
    ]
    assert " ".join(c.text for c in shown) == line
    assert shown[0].end <= shown[1].at == pytest.approx(1.8)


def test_the_command_writes_them_and_says_what_to_check(folder, root, capsys):
    assert main(["captions", ONE], root) == 0
    said = capsys.readouterr().out
    assert (
        'CHECK  the script says "You\'re up late.", and it sounds like "You are up light"' in said
    )
    assert said.count("CHECK") == 1
    made = json.loads((folder / "captions.json").read_text())
    assert [c["text"] for c in made["E01-S02"]["captions"]] == [
        "You're up late.",
        "Couldn't sleep.",
    ]


def test_a_note_on_screen_is_its_own_caption(folder, root):
    main(["captions", ONE], root)
    made = json.loads((folder / "captions.json").read_text())
    assert list(made) == ["E01-S02", "E01-S03"]
    data = json.loads((folder / "timeline.json").read_text())
    data["shots"][4]["overlays"][0]["text"] = "Something else entirely"
    (folder / "timeline.json").write_text(json.dumps(data))
    main(["captions", ONE], root)
    made = json.loads((folder / "captions.json").read_text())
    assert made["vo/E01-S05"]["captions"][0]["text"] == "I should have mailed it."


def test_what_directs_the_voice_is_never_shown(folder, root):
    script, line = folder / "script.md", "I should have mailed it."
    directed = "[sigh] I should have <soft>mailed it.</soft>"
    script.write_text(script.read_text().replace(f'- S05: "{line}"', f'- S05: "{directed}"'))
    main(["captions", ONE], root)
    assert "vo/E01-S05" not in json.loads((folder / "captions.json").read_text())  # its note is
    data = json.loads((folder / "timeline.json").read_text())
    data["shots"][4]["overlays"] = []
    (folder / "timeline.json").write_text(json.dumps(data))
    main(["captions", ONE], root)
    made = json.loads((folder / "captions.json").read_text())["vo/E01-S05"]
    assert made["lines"] == [line]
    assert [c["text"] for c in made["captions"]] == [line]


def test_same_words():
    assert same_words("I should have mailed it.", "I should have mailed it. (J.)")
    assert same_words("He ran first, before I said a word.", "He ran first.") is False
    assert same_words("He ran first, before I spoke.", "He ran first, before")


def test_edits_are_kept_until_the_take_or_the_words_change(folder, root, edit, capsys):
    main(["captions", ONE], root)
    path = folder / "captions.json"
    made = json.loads(path.read_text())
    made["E01-S02"]["captions"][0]["at"] = 0.11
    path.write_text(json.dumps(made))

    def at() -> float:
        main(["captions", ONE], root)
        return json.loads(path.read_text())["E01-S02"]["captions"][0]["at"]

    assert at() == 0.11
    Reel(folder).path("E01-S02", 1, ".mp4").write_bytes(b"another take")
    assert at() == 0.4
    made = json.loads(path.read_text())
    made["E01-S02"]["captions"][0]["at"] = 0.11
    path.write_text(json.dumps(made))
    script = folder / "script.md"
    script.write_text(script.read_text().replace('says: "You\'re up late."', 'says: "Up late."'))
    assert at() != 0.11


def test_a_trim_moves_captions_and_drops_what_it_cuts():
    entry = {"captions": [{"text": "a", "at": 0.2, "end": 1}, {"text": "b", "at": 1.5, "end": 9}]}
    spoken = captions.Spoken("E01-S02", None, None, (), -1.0)
    assert captions.shown_captions(entry, spoken, 2) == [Caption("b", 0.5, 2)]


def test_no_model_is_a_message(monkeypatch, tmp_path, root, folder, capsys):
    monkeypatch.undo()
    monkeypatch.delenv("MSTUDIO_WHISPER_DIR", raising=False)
    assert main(["captions", ONE], root) == 1
    assert "MSTUDIO_WHISPER_DIR" in capsys.readouterr().err
    (tmp_path / "model.bin").write_bytes(b"")
    monkeypatch.setenv("MSTUDIO_WHISPER_DIR", str(tmp_path))
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    assert main(["captions", ONE], root) == 1
    assert "uv sync --group captions" in capsys.readouterr().err
    assert not (folder / "captions.json").exists()
