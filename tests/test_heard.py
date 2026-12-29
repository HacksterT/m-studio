"""Checking what is said in a take. The speech model itself is never run."""

import json

import pytest

from mstudio import captions
from mstudio.approvals import hashes, plan_scope, write_approval
from mstudio.captions import Word
from mstudio.cli import main
from mstudio.heard import agreement, hear_takes, read_heard
from mstudio.page import show_episode
from mstudio.series import read_cast
from mstudio.shoot import pick

ONE = "sample/s01e01"
SAYS = {"E01-S01": "", "E01-S02": "You're up late. Couldn't sleep.", "E01-S03": "He kept it."}


@pytest.fixture
def folder(root):
    return root / "sample/season-01/e01"


@pytest.fixture
def take(folder):
    """A finished take, sent these words."""

    def film(shot: str, number: int, words: str) -> None:
        clip = folder / "takes" / shot / f"{number}.mp4"
        clip.parent.mkdir(parents=True, exist_ok=True)
        clip.write_bytes(b"clip")
        clip.with_suffix(".json").write_text(json.dumps({"status": "done", "prompt": words}))

    return film


@pytest.fixture
def sounds(monkeypatch):
    """What the speech model hears, by shot and take. Counts how often it is asked."""
    heard: dict[str, str] = {}
    asked: list[str] = []

    def hear(clip):
        asked.append(f"{clip.parent.name}/{clip.stem}")
        words = heard.get(asked[-1], SAYS.get(clip.parent.name, "")).split()
        return [Word(w, 1 + i / 2, 1.4 + i / 2) for i, w in enumerate(words)]

    monkeypatch.setattr(captions, "hear", hear)
    return heard, asked


def test_a_take_is_compared_with_the_words_it_was_sent(root, folder, take, sounds):
    heard, asked = sounds
    take("E01-S03", 1, 'She says: "He kept it."')
    take("E01-S03", 2, 'She says: "He kept it."')
    take("E01-S03", 3, 'She says: "He lost it."')  # before the script changed
    heard |= {"E01-S03/2": "He crept in.", "E01-S03/3": "He lost it."}
    hear_takes(ONE, print, root)
    found = read_heard(folder)["E01-S03"]
    assert found["1"] == {"lines": ["He kept it."], "differs": [], "from": 1.0, "to": 2.4}
    assert found["2"]["differs"] == [["He kept it.", "He crept in."]]
    assert found["3"]["differs"] == []
    hear_takes(ONE, print, root)
    assert len(asked) == 3  # each is heard once


def test_a_voice_where_no_one_speaks_is_said(root, folder, take, sounds, fake):
    heard, _ = sounds
    take("E01-S01", 1, "Mara stands at the counter.")
    take("E01-S01", 2, "Mara stands at the counter.")
    heard["E01-S01/2"] = "You"
    hear_takes(ONE, print, root)
    takes = show_episode(ONE, fake.media(), root)["shots"][0]["takes"]
    assert [t["heard"]["differs"] for t in takes] == [[], [["", "You"]]]


def test_a_line_that_is_missing_is_said(root, take, sounds, capsys):
    take("E01-S02", 1, 'He says: "You\'re up late." She says: "Couldn\'t sleep."')
    sounds[0]["E01-S02/1"] = "You're up late."
    hear_takes(ONE, print, root)
    assert '"Couldn\'t sleep." was not heard' in capsys.readouterr().out


def test_it_counts_how_often_it_agrees_with_the_takes_chosen(root, take, sounds, capsys):
    heard, _ = sounds
    for n in (1, 2, 3):
        take("E01-S03", n, 'She says: "He kept it."')
    take("E01-S01", 1, "Mara stands.")  # none chosen, so it says nothing either way
    heard["E01-S03/2"] = "He crept in."
    pick(ONE, "E01-S03", 1, print, root)
    assert main(["heard", ONE], root) == 0
    out = capsys.readouterr().out
    assert 'E01-S03 take 2  heard "He crept in." for "He kept it."' in out
    assert "Right in 1 of the 1 takes chosen, and wrong in 1 of the 2 passed over" in out
    assert agreement(ONE, root) in out


@pytest.fixture
def ready(root, fake, monkeypatch):
    monkeypatch.setattr("mstudio.shoot.time.sleep", fake.finish_all)
    for name in read_cast("sample", root).assets.pictures:
        (root / f"sample/refs/{name}.png").write_bytes(fake.picture + name.encode())
    (root / "sample/voices.json").write_text(json.dumps({"MARA": "iris", "JOEL-40": "rex"}))
    scope = plan_scope(ONE, root)
    write_approval(scope, 30, hashes(scope))


@pytest.mark.usefixtures("ready")
def test_a_new_take_is_heard_as_it_arrives(root, fake, folder, sounds, capsys):
    assert main(["shoot", ONE, "--again", "E01-S03"], root, fake.media()) == 0
    assert "E01-S03 take 1  says its words" in capsys.readouterr().out
    assert read_heard(folder)["E01-S03"]["1"]["lines"] == ["He kept it."]


@pytest.mark.usefixtures("ready")
@pytest.mark.parametrize("why", ["no model", "a crash"])
def test_a_render_is_fine_when_it_cannot_be_heard(root, fake, folder, monkeypatch, capsys, why):
    if why == "a crash":

        def crash(_):
            raise RuntimeError("bad sound")

        monkeypatch.setattr(captions, "hear", crash)
    assert main(["shoot", ONE, "--again", "E01-S03"], root, fake.media()) == 0
    assert "The words were not checked" in capsys.readouterr().out
    assert (folder / "takes/E01-S03/1.mp4").is_file()
    assert read_heard(folder) == {}


@pytest.mark.usefixtures("ready")
def test_a_draft_is_not_heard(root, fake, sounds):
    assert main(["shoot", ONE, "--draft", "--shots", "E01-S03"], root, fake.media()) == 0
    assert sounds[1] == []
