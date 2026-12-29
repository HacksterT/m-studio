"""Editing the cut from the page. timeline.json is the only copy, and is never half right."""

import json
import subprocess
import threading

import pytest
from fastapi.testclient import TestClient

from mstudio import ffmpeg, server
from mstudio.approvals import hashes, plan_scope, read_approval, write_approval
from mstudio.ffmpeg import binary, run
from mstudio.lettering import HEIGHT, WIDTH, Design, draw_note
from mstudio.server import create_app
from mstudio.timeline import read_timeline

ONE = "/api/episode/sample/s01e01"
AT = f"{ONE}/timeline"
SHOTS = [f"E01-S0{i}" for i in range(1, 7)]

needs_ffmpeg = pytest.mark.skipif(not ffmpeg.FULL.is_dir(), reason="needs ffmpeg-full")


@pytest.fixture
def web(root, fake, tmp_path) -> TestClient:
    app = create_app(root, fake.media, ui=tmp_path / "none")
    return TestClient(app, base_url="http://127.0.0.1", headers={"x-mstudio": "page"})


@pytest.fixture
def path(root):
    return root / "sample/season-01/e01/timeline.json"


def save(web, was, timeline):
    return web.put(AT, json={"was": was, "timeline": timeline})


def test_opening_it_writes_nothing(web, path):
    path.unlink()
    page = web.get(AT).json()
    assert page["was"] is None
    assert [s["id"] for s in page["timeline"]["shots"]] == SHOTS
    assert page["timeline"] == page["first"]
    assert not path.exists()


def test_a_change_is_saved_and_the_next_one_follows_it(web, path):
    page = web.get(AT).json()
    timeline = page["timeline"]
    timeline["shots"][0] |= {"start": 1.5, "end": 4}
    timeline["shots"][0]["overlays"] = [{"text": "Dear J.", "x": 30.5, "y": 20, "turn": -3}]
    first = save(web, page["was"], timeline)
    assert first.status_code == 200, first.text
    shot = read_timeline(path).shots[0]
    assert (shot.start, shot.end, shot.overlays[0].text, shot.overlays[0].x) == (
        1.5,
        4,
        "Dear J.",
        30.5,
    )
    del timeline["shots"][1]
    timeline["music"] = []
    assert save(web, first.json()["was"], timeline).status_code == 200
    assert [s.id for s in read_timeline(path).shots] == [SHOTS[0], *SHOTS[2:]]
    again = web.get(AT).json()
    assert len(again["first"]["shots"]) == 6  # so it can be put back


def test_an_edit_made_elsewhere_is_not_written_over(web, path):
    page = web.get(AT).json()
    data = json.loads(path.read_text())
    data["shots"][0]["gain_db"] = -3
    path.write_text(json.dumps(data))
    before = path.read_bytes()
    answer = save(web, page["was"], page["timeline"])
    assert answer.status_code == 400
    assert "changed outside this page" in answer.json()["detail"]
    assert path.read_bytes() == before


def test_what_cannot_be_read_back_is_refused_and_scripture_stays(web, path):
    page, before = web.get(AT).json(), path.read_bytes()

    def refused(change) -> str:
        timeline = json.loads(json.dumps(page["timeline"]))
        change(timeline)
        answer = save(web, page["was"], timeline)
        assert answer.status_code == 400
        assert path.read_bytes() == before
        return answer.json()["detail"]

    assert "text has no words" in refused(lambda t: t["shots"][0]["overlays"].append({"text": " "}))
    assert "not used here" in refused(lambda t: t["shots"][0].update(speed=2))
    assert "ends at 1, before it starts" in refused(lambda t: t["shots"][0].update(start=2, end=1))
    verse = next(i for i, c in enumerate(page["timeline"]["cards"]) if c["kind"] == "verse")
    assert "Scripture" in refused(lambda t: t["cards"][verse].update(text="Something else."))
    assert save(web, page["was"], ["not", "one"]).status_code == 400
    assert web.put(AT, json={"was": page["was"], "timeline": page["timeline"]},
                   headers={"x-mstudio": ""}).status_code == 403  # fmt: skip


def test_it_opens_with_the_takes_chosen_now(web, path):
    (path.parent / "picks.json").write_text(json.dumps({"E01-S02": {"take": 3}}))
    page = web.get(AT).json()
    assert page["timeline"]["shots"][1]["take"] == 3
    assert any("E01-S01: no take is chosen" in p for p in page["problems"])


def test_it_waits_while_the_cut_is_made(web, path, monkeypatch):
    go = threading.Event()
    monkeypatch.setattr(server, "update_timeline", lambda *_: go.wait(5))
    monkeypatch.setattr(server, "make_captions", lambda *_: None)
    monkeypatch.setattr(server, "cut", lambda *_: None)
    page = web.get(AT).json()
    try:
        web.post(f"{ONE}/cut", json={})
        assert "being made" in save(web, page["was"], page["timeline"]).json()["detail"]
    finally:
        go.set()


@needs_ffmpeg
def test_it_says_before_cutting_what_would_stop_the_cut(web, path, root):
    folder = path.parent
    for shot in SHOTS:
        clip = folder / "takes" / shot / "1.mp4"
        clip.parent.mkdir(parents=True)
        run("-f", "lavfi", "-i", "color=gray:s=90x160:r=24:d=12", "-pix_fmt", "yuv420p", clip)
    (folder / "picks.json").write_text(json.dumps({shot: {"take": 1} for shot in SHOTS}))
    page = web.get(AT).json()
    assert page["clips"]["E01-S01"]["seconds"] == 12
    timeline = page["timeline"]
    timeline |= {"music": [], "sting": None}
    for shot in timeline["shots"]:
        shot["vo"] = []
    first = save(web, page["was"], timeline).json()
    assert first["problems"] == []
    timeline["shots"][0]["overlays"] = [{"text": "Low", "y": 95}, {"text": "Late", "at": 13}]
    second = save(web, first["was"], timeline).json()
    assert ["Late" in p for p in second["problems"]] == [True]
    timeline["shots"][0]["overlays"].pop()
    third = save(web, second["was"], timeline).json()
    assert ["too low" in p for p in third["problems"]] == [True]


@needs_ffmpeg
def test_a_note_looks_on_the_page_as_it_will_in_the_cut(tmp_path):
    def colours(style: str, size: float) -> tuple[bytes, tuple[int, ...]]:
        file = tmp_path / "note.png"
        file.write_bytes(draw_note("Mill Road", style, 0, size, None, Design()))
        command = [binary("ffmpeg"), "-v", "error", "-i", file, "-f", "rawvideo"]
        raw = subprocess.run([*command, "-pix_fmt", "rgba", "-"], capture_output=True).stdout
        assert len(raw) == WIDTH * HEIGHT * 4
        solid = [raw[i : i + 4] for i in range(0, len(raw), 4) if raw[i + 3] > 200]
        assert raw[3] == 0  # clear in the corner
        return raw, tuple(max(set(solid), key=solid.count))

    raw, ink = colours("note", 84)
    assert ink == pytest.approx((0x1F, 0x3A, 0x93, 230), abs=4)  # 90 percent
    rows = [y for y in range(HEIGHT) if any(raw[y * WIDTH * 4 + 3 : (y + 1) * WIDTH * 4 : 4])]
    assert (rows[0] + rows[-1]) / 2 == pytest.approx(HEIGHT / 2, abs=20)
    assert colours("printed", 52)[1] == pytest.approx((0xF2, 0xF0, 0xE8, 255), abs=4)


@needs_ffmpeg
def test_the_page_gets_a_note_and_only_a_sound_one(web):
    at = "/api/series/sample/note.png"
    good = web.get(at, params={"text": "Come home", "font": "Homemade Apple"})
    assert (good.status_code, good.headers["content-type"]) == (200, "image/png")
    for bad in (
        {"font": "Arial"},
        {"size": 0},
        {"size": "nan"},
        {"style": "x"},
        {"text": "x" * 501},
    ):
        assert web.get(at, params={"text": "a"} | bad).status_code in (400, 422), bad
    assert "could not draw" in web.get(at, params={"text": "漢字"}).json()["detail"]


@pytest.fixture
def paid_for(root):
    (root / "sample/voices.json").write_text('{"voiceover": "leo"}')
    scope = plan_scope("sample/s01e01", root)
    write_approval(scope, 5, hashes(scope))
    return scope


def add(web, **body) -> dict:
    """Add a line, and wait for it to be read."""
    line = {"name": "E01-S02", "at": 1.25, "words": "It was in the drawer.", "keep": True} | body
    answer = web.post(f"{ONE}/line", json=line)
    assert answer.status_code == 200, answer.text
    while (job := web.get("/api/job").json())["running"]:
        threading.Event().wait(0.01)
    return job


def test_a_line_is_added_where_the_scene_was_paused(web, path, paid_for, fake):
    before = web.get(AT).json()["timeline"]
    assert add(web)["error"] is None
    assert [body for _, body in fake.paid] == [{"text": "It was in the drawer.", "voice_id": "leo"}]
    after = web.get(AT).json()
    before["shots"][1]["vo"] = [{"file": "vo/E01-S02", "at": 1.25, "gain_db": 0}]
    assert after["timeline"] == before
    assert after["voices"]["vo/E01-S02"]["url"]
    line = web.get(ONE).json()["cut"]["voiceover"][0]
    assert (line["file"], line["words"], line["old"]) == (
        "vo/E01-S02",
        "It was in the drawer.",
        False,
    )
    assert read_approval(paid_for).holds
    assert read_approval(paid_for).limit_usd == 5


def test_a_second_line_on_a_scene_leaves_the_first_and_is_read_again_alone(web, paid_for, fake):
    for words in ("One.", "Two."):
        assert add(web, words=words)["error"] is None
    files = [v["file"] for v in web.get(AT).json()["timeline"]["shots"][1]["vo"]]
    assert files == ["vo/E01-S02", "vo/E01-S02-2"]
    web.post(f"{ONE}/voiceover", json={"again": ["vo/E01-S02-2"]})
    while web.get("/api/job").json()["running"]:
        threading.Event().wait(0.01)
    said = [body["text"] for _, body in fake.paid]
    assert (said.count("One."), said.count("Two.")) == (1, 2)


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ({"words": "[sigh]"}, "no words to read"),
        ({"words": " "}, "no words to read"),
        ({"name": "E01-S99"}, "has no shot E01-S99"),
    ],
)
def test_a_line_that_cannot_be_added_costs_and_changes_nothing(
    web, path, paid_for, fake, body, why
):
    script = path.with_name("script.md")
    was = script.read_text(), path.read_text()
    assert why in add(web, **body)["error"]
    assert fake.paid == []
    assert (script.read_text(), path.read_text()) == was


def test_a_line_that_cannot_be_read_is_not_added(web, path, paid_for, fake, root):
    script = path.with_name("script.md")
    was = script.read_text(), path.read_text()
    fake.off = True
    assert add(web)["error"]
    fake.off = False
    (root / "sample/voices.json").write_text("{}")
    assert "Choose a voice in Cast" in add(web)["error"]
    (path.parent / "approvals.json").unlink()
    (root / "sample/voices.json").write_text('{"voiceover": "leo"}')
    assert "no approved plan" in add(web)["error"]
    assert fake.paid == []
    assert (script.read_text(), path.read_text()) == was


def test_the_cut_is_not_changed_while_a_line_is_added(web, paid_for, fake):
    page = web.get(AT).json()
    tried = []

    def meanwhile() -> None:
        fake.during = None
        tried.append(save(web, page["was"], page["timeline"]))

    fake.during = meanwhile
    assert add(web)["error"] is None
    assert tried[0].status_code == 400
    assert "a line is being added" in tried[0].json()["detail"]
