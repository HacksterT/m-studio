"""The storyboard: every opening and every line, before a clip is paid for."""

import json
import threading

import pytest
from fastapi.testclient import TestClient

from mstudio.approvals import hashes, plan_scope, write_approval
from mstudio.server import create_app
from mstudio.starts import choose_start

NAME = "sample/s01e01"
ONE = f"/api/episode/{NAME}"
SPOKEN = 3  # lines in the sample's shots, and one more of voiceover


@pytest.fixture
def web(root, fake, tmp_path) -> TestClient:
    app = create_app(root, fake.media, ui=tmp_path / "none")
    return TestClient(app, base_url="http://127.0.0.1", headers={"x-mstudio": "page"})


@pytest.fixture
def approved(root):
    voices = {"MARA": "iris", "JOEL-40": "rex", "voiceover": "leo"}
    (root / "sample/voices.json").write_text(json.dumps(voices))
    scope = plan_scope(NAME, root)
    write_approval(scope, 5, hashes(scope))


def read(web) -> dict:
    assert web.post(f"{ONE}/read").status_code == 200
    while (job := web.get("/api/job").json())["running"]:
        threading.Event().wait(0.01)
    return job


def step(web, key: str) -> dict:
    return next(s for s in web.get(ONE).json()["steps"] if s["key"] == key)


def said(web) -> list[tuple]:
    return [(r["who"], r["url"]) for s in web.get(ONE).json()["shots"] for r in s["readings"]]


@pytest.mark.usefixtures("approved")
def test_every_line_is_read_once_in_its_speakers_voice(web, fake):
    assert said(web) == [("JOEL-40", None), ("MARA", None), ("MARA", None)]
    assert read(web)["error"] is None
    sent = [(body["voice_id"], body["text"]) for _, body in fake.paid]
    assert sent == [
        ("rex", "You're up late."),
        ("iris", "Couldn't sleep."),
        ("iris", "He kept it."),
        ("leo", "I should have mailed it."),
    ]
    assert all(url for _, url in said(web))
    assert web.get(said(web)[0][1]).status_code == 200
    read(web)
    assert len(fake.paid) == SPOKEN + 1


@pytest.mark.usefixtures("approved")
def test_a_line_in_another_voice_or_other_words_is_not_read_yet(web, root, edit):
    read(web)
    edit("season-01/e01/script.md", 'quietly: "He kept it."', 'quietly: "He kept it all."')
    assert [bool(url) for _, url in said(web)] == [True, True, False]
    (root / "sample/voices.json").write_text('{"MARA": "eve", "JOEL-40": "rex"}')
    assert [bool(url) for _, url in said(web)] == [True, False, False]


def test_nothing_is_read_without_an_approval_or_a_voice(web, fake, root):
    (root / "sample/voices.json").write_text('{"MARA": "iris"}')
    assert "JOEL-40 speaks in E01-S02 and has no voice" in read(web)["error"]
    (root / "sample/voices.json").write_text('{"MARA": "iris", "JOEL-40": "rex"}')
    assert "no approved plan" in read(web)["error"]
    assert fake.paid == []


def test_the_step_is_done_when_every_shot_has_an_opening(web, root):
    assert not step(web, "board")["done"]
    shots = [s["id"] for s in web.get(ONE).json()["shots"]]
    stills = root / "sample/season-01/e01/takes/stills" / shots[0]
    stills.mkdir(parents=True)
    (stills / "1.json").write_text('{"url": "/x"}')
    (stills / "1.png").write_bytes(b"picture")
    choose_start(NAME, shots[0], "still", 1, root)
    for shot in shots[1:-1]:
        choose_start(NAME, shot, "last", root=root)
    assert not step(web, "board")["done"]
    choose_start(NAME, shots[-1], "last", root=root)
    assert step(web, "board")["done"]


def test_an_episode_with_a_clip_is_past_it(web, root):
    take = root / "sample/season-01/e01/takes/E01-S01"
    take.mkdir(parents=True)
    (take / "1.json").write_text('{"status": "done"}')
    assert step(web, "board")["done"]
