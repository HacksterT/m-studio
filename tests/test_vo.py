"""Voiceover: made once, never over a file that is there."""

import json

import httpx
import pytest

from mstudio.approvals import hashes, plan_scope, write_approval
from mstudio.cli import main
from mstudio.files import read_picks, write_picks

ONE = "sample/s01e01"


@pytest.fixture
def folder(root):
    return root / "sample" / "season-01" / "e01"


@pytest.fixture
def vo(root, fake, capsys):
    media = fake.media()

    def run(*args: str, fails: bool = False) -> str:
        assert main(["vo", ONE, *args], root, media) == (1 if fails else 0)
        out, err = capsys.readouterr()
        return out + err

    return run


@pytest.fixture
def ready(root):
    scope = plan_scope(ONE, root)
    write_approval(scope, 5, hashes(scope))
    (root / "sample" / "voices.json").write_text('{"voiceover": "atlas"}')


@pytest.mark.usefixtures("ready")
def test_a_line_is_made_once(vo, fake, folder):
    assert "E01-S05  made, $0.0004" in vo()
    assert fake.paid == [
        ("/api/narrate/synthesize", {"text": "I should have mailed it.", "voice_id": "atlas"})
    ]
    assert (folder / "vo" / "E01-S05.mp3").is_file()
    assert "E01-S05.mp3 is here" in vo()
    assert len(fake.paid) == 1


@pytest.mark.parametrize("name", ["E01-S05.wav", "E01-S05.mp3", "E01-S05.m4a"])
def test_a_file_put_there_by_hand_wins(vo, ready, fake, folder, name):
    mine = folder / "vo" / name
    mine.parent.mkdir()
    mine.write_bytes(b"mine")
    assert f"{name} is here" in vo()
    assert "put there by hand" in vo("--again", "E01-S05", fails=True)
    assert mine.read_bytes() == b"mine"
    assert fake.paid == []


def test_two_files_for_a_line_are_not_guessed_between(vo, folder):
    (folder / "vo").mkdir()
    for name in ("E01-S05.wav", "E01-S05.mp3"):
        (folder / "vo" / name).write_bytes(b"x")
    assert "has both E01-S05.wav and E01-S05.mp3" in vo(fails=True)


@pytest.mark.usefixtures("ready")
def test_a_fresh_checkout_fetches_it_for_free(vo, fake, folder):
    vo()
    made = (folder / "vo" / "E01-S05.mp3").read_bytes()
    (folder / "vo" / "E01-S05.mp3").unlink()
    assert "fetched back, no charge" in vo()
    assert (folder / "vo" / "E01-S05.mp3").read_bytes() == made
    assert len(fake.paid) == 1
    (folder / "vo" / "E01-S05.mp3").unlink()
    fake.gone.add(read_picks(folder)["vo/E01-S05"]["url"])
    assert "gone here and in media-services" in vo(fails=True)
    assert len(fake.paid) == 1


@pytest.mark.usefixtures("ready")
def test_the_chosen_takes_are_kept(vo, folder):
    write_picks(folder, {"E01-S01": {"take": 2}})
    vo()
    picks = read_picks(folder)
    assert picks["E01-S01"] == {"take": 2}
    assert picks["vo/E01-S05"]["voice"] == "atlas"


@pytest.mark.usefixtures("ready")
def test_again_keeps_the_earlier_reading(vo, fake, folder):
    vo()
    first = (folder / "vo" / "E01-S05.mp3").read_bytes()
    vo("--again", "E01-S05")
    vo("--again", "E01-S05")
    assert len(fake.paid) == 3
    assert (folder / "vo" / "E01-S05.mp3").read_bytes() != first
    assert (folder / "vo" / "earlier" / "E01-S05.1.mp3").read_bytes() == first
    assert (folder / "vo" / "earlier" / "E01-S05.2.mp3").is_file()
    assert "no voiceover on E01-S01" in vo("--again", "E01-S01", fails=True)


@pytest.mark.usefixtures("ready")
def test_a_changed_voice_is_said_and_not_acted_on(vo, fake, root):
    vo()
    (root / "sample" / "voices.json").write_text(json.dumps({"voiceover": "leo"}))
    assert "words or voice have changed" in vo()
    assert len(fake.paid) == 1


@pytest.mark.usefixtures("ready")
def test_a_lost_answer_is_not_asked_for_again(vo, fake):
    fake.fail = httpx.ReadTimeout("slow")
    vo(fails=True)
    assert "answer lost" in vo()
    assert len(fake.paid) == 1


def test_it_needs_a_voice_and_an_approval(vo, fake, root):
    assert 'no "voiceover" voice' in vo(fails=True)
    (root / "sample" / "voices.json").write_text('{"voiceover": "atlas"}')
    assert "mstudio approve sample/s01e01 plan" in vo(fails=True)
    assert fake.paid == []
