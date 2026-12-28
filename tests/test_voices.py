"""Hearing voices and choosing them. Each is paid for once, and clips take only built-in ones."""

import json
import threading

import pytest
from fastapi.testclient import TestClient

from mstudio.approvals import hashes, refs_scope, write_approval
from mstudio.server import create_app
from mstudio.shoot import Reel
from mstudio.spend import Budget

ONE = "/api/episode/sample/s01e01"


@pytest.fixture
def web(root, fake, tmp_path) -> TestClient:
    app = create_app(root, fake.media, ui=tmp_path / "none")
    return TestClient(app, base_url="http://127.0.0.1", headers={"x-mstudio": "page"})


@pytest.fixture
def approved(root):
    scope = refs_scope("sample", root)
    write_approval(scope, 5, hashes(scope))
    return Budget(scope)


def part(web, name: str) -> dict:
    return next(p for p in web.get(f"{ONE}/voices").json()["parts"] if p["name"] == name)


def hear(web, name: str, voice: str) -> dict:
    answer = web.post(f"{ONE}/audition", json={"name": name, "voice": voice})
    assert answer.status_code == 200, answer.text
    while (job := web.get("/api/job").json())["running"]:
        threading.Event().wait(0.01)
    return job


def choose(web, name: str, voice: str):
    return web.post(f"{ONE}/pick-voice", json={"name": name, "voice": voice})


def test_everyone_who_speaks_is_there_with_a_line_of_theirs(web, root):
    page = web.get(f"{ONE}/voices").json()
    names = [p["name"] for p in page["parts"]]
    assert names[-1] == "voiceover"
    assert "MARA" in names
    script = (root / "sample/season-01/e01/script.md").read_text()
    assert all(p["line"] in script and p["voice"] is None for p in page["parts"])
    assert sorted(web.get(ONE).json()["voiceless"]) == sorted(names)
    assert "own1" in part(web, "voiceover")["voices"]
    assert "own1" not in part(web, "MARA")["voices"]


def test_a_voice_is_paid_for_once_from_the_cast_limit(web, fake, approved):
    assert hear(web, "MARA", "iris")["error"] is None
    path, body = fake.paid[0]
    assert (path, body["voice_id"]) == ("/api/narrate/synthesize", "iris")
    assert body["text"] == part(web, "MARA")["line"]
    assert web.get(part(web, "MARA")["heard"]["iris"]).status_code == 200
    assert approved.spent() == pytest.approx(0.0004)
    assert hear(web, "MARA", "iris")["error"] is None
    assert len(fake.paid) == 1


def test_nothing_is_heard_without_an_approval_or_from_an_unknown_voice(web, fake, root):
    assert "no approved refs" in hear(web, "MARA", "iris")["error"]
    assert "no voice called" in hear(web, "MARA", "../../x")["error"]
    assert "does not speak" in hear(web, "NOBODY", "iris")["error"]
    assert fake.paid == []


def test_a_choice_is_kept_beside_the_others(web, root):
    file = root / "sample/voices.json"
    assert choose(web, "MARA", "iris").status_code == 200
    assert choose(web, "voiceover", "own1").status_code == 200
    kept = json.loads(file.read_text())
    assert (kept["MARA"], kept["voiceover"]) == ("iris", "own1")
    assert part(web, "MARA")["voice"] == "iris"
    assert "MARA" not in web.get(ONE).json()["voiceless"]


@pytest.mark.parametrize(
    ("name", "voice", "why"),
    [
        ("MARA", "own1", "only be made with the built-in"),
        ("MARA", "nobody", "no voice called nobody"),
        ("KITCHEN", "iris", "does not speak"),
    ],
)
def test_a_choice_that_could_not_be_used_is_refused(web, root, name, voice, why):
    file = root / "sample/voices.json"
    before = file.read_bytes()
    answer = choose(web, name, voice)
    assert answer.status_code == 400
    assert why in answer.json()["detail"]
    assert file.read_bytes() == before


def test_what_was_made_with_an_earlier_voice_is_pointed_out(web, root):
    folder = root / "sample/season-01/e01"
    shot = next(s for s in web.get(ONE).json()["shots"] if s["lines"])
    who = shot["lines"][0][0]
    clip = Reel(folder).path(shot["id"], 1, ".mp4")
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"x")
    clip.with_suffix(".json").write_text(json.dumps({"status": "done", "voices": {who: "rex"}}))
    made = {"take": 1}
    line = part(web, "voiceover")["line"]
    read = {"url": "/media/x.mp3", "voice": "leo", "text": line}
    (folder / "picks.json").write_text(json.dumps({shot["id"]: made, "vo/E01-S05": read}))
    choose(web, who, "rex")
    choose(web, "voiceover", "leo")

    def said() -> tuple[bool, bool]:
        page = web.get(ONE).json()
        now = next(s for s in page["shots"] if s["id"] == shot["id"])
        return any("earlier voice" in r for r in now["remarks"]), page["cut"]["voiceover"][0]["old"]

    assert said() == (False, False)
    choose(web, who, "iris")
    choose(web, "voiceover", "rex")
    assert said() == (True, True)


def test_without_media_services_the_choices_still_show(web, fake, root):
    choose(web, "MARA", "iris")
    fake.off = True
    page = web.get(f"{ONE}/voices").json()
    assert page["voices"] == []
    assert part(web, "MARA")["voice"] == "iris"
