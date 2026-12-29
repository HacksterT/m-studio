"""The studio page's server: the same work and limits as the commands, and closed to others."""

import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from mstudio import server
from mstudio.approvals import cut_scope, plan_scope, refs_scope, require_approval, write_approval
from mstudio.problem import StudioError
from mstudio.server import create_app

ONE = "/api/episode/sample/s01e01"
PAGE = {"x-mstudio": "page"}


@pytest.fixture
def web(root, fake, monkeypatch, tmp_path) -> TestClient:
    monkeypatch.setattr("mstudio.shoot.time.sleep", fake.finish_all)
    app = create_app(root, fake.media, ui=tmp_path / "none")
    return TestClient(app, base_url="http://127.0.0.1", headers=PAGE)


@pytest.fixture
def folder(root):
    return root / "sample/season-01/e01"


def show(web) -> dict:
    answer = web.get(ONE)
    assert answer.status_code == 200, answer.text
    return answer.json()


def do(web, action: str, **body) -> dict:
    """Press a button, and wait for its job if it starts one."""
    answer = web.post(f"{ONE}/{action}", json=body)
    assert answer.status_code == 200, answer.text
    for _ in range(400):
        job = web.get("/api/job").json()
        if not job or not job["running"]:
            return job or answer.json()
        threading.Event().wait(0.01)
    raise AssertionError("the job never ended")


def approve(web, gate: str, limit: float | None = None):
    files = show(web)["gates"][gate]["files"]
    return web.post(f"{ONE}/approve", json={"gate": gate, "limit": limit, "files": files})


def now(web) -> str:
    return next(s["key"] for s in show(web)["steps"] if s["now"])


def test_it_lists_every_series_and_says_what_is_wrong_with_one(web, root):
    assert web.get("/api/series").json() == [
        {
            "name": "sample",
            "problem": None,
            "episodes": [
                {"name": "sample/s01e01", "title": "The Envelope"},
                {"name": "sample/s01e02", "title": "The Ticket"},
            ],
        }
    ]
    (root / "sample/assets.md").unlink()
    (series,) = web.get("/api/series").json()
    assert series["episodes"] == []
    assert "assets.md: is missing" in series["problem"]


def test_an_episode_starts_at_its_story(web, root):
    assert now(web) == "story"
    assert [e["settled"] for e in show(web)["season"]] == [False, False]
    do(web, "settle")
    assert now(web) == "cast"
    assert [e["settled"] for e in show(web)["season"]] == [True, False]
    story = show(web)["story"]
    do(web, "words", kind="story", was=story["text"], words="She burns it.", keep=False)
    assert now(web) == "cast"  # settled once, and still open to change
    changed = show(web)["story"]
    assert changed["text"] == "She burns it."
    script = changed["script"].replace("The Envelope", "The Letter")
    do(web, "words", kind="script", was=changed["script"], words=script, keep=False)
    assert show(web)["title"] == show(web)["season"][0]["title"] == "The Letter"


def test_then_its_cast(web):
    do(web, "settle")
    page = show(web)
    assert page["title"] == "The Envelope"
    states = {p["name"]: p["state"] for p in page["cast"]}
    assert states["MARA-front"] == "ready"
    assert states["MARA-34"] == "waiting"
    assert page["gates"]["refs"]["state"] == "none"
    assert page["gates"]["refs"]["estimate"] == pytest.approx(sum(p["price"] for p in page["cast"]))
    assert page["gates"]["refs"]["suggested"] > page["gates"]["refs"]["estimate"]


def test_nothing_is_paid_for_without_an_approval(web, fake, root):
    (root / "sample/voices.json").write_text('{"voiceover": "leo"}')
    job = do(web, "pictures")
    assert "no approved refs" in job["error"]
    assert "no approved plan" in do(web, "voiceover")["error"]
    assert fake.paid == []


def test_the_cast_is_made_and_chosen_in_rounds(web, fake, root):
    assert approve(web, "refs", 6).status_code == 200
    assert require_approval(refs_scope("sample", root)).limit_usd == 6
    job = do(web, "pictures", again=["MARA-front"])
    assert (job["error"], len(fake.paid)) == (None, 1)
    front = next(p for p in show(web)["cast"] if p["name"] == "MARA-front")
    assert (front["state"], len(front["takes"])) == ("choose", 4)
    assert web.get(front["takes"][0]["url"]).status_code == 200

    do(web, "pick-picture", name="MARA-front", take=2)
    cast = {p["name"]: p for p in show(web)["cast"]}
    assert (cast["MARA-front"]["state"], cast["MARA-front"]["chosen"]) == ("chosen", 2)
    assert cast["MARA-34"]["state"] == "ready"
    assert show(web)["gates"]["refs"]["spent"] == pytest.approx(0.32)


def whole_cast(web) -> None:
    approve(web, "refs", 20)
    for _ in range(4):
        do(web, "pictures")
        for picture in show(web)["cast"]:
            if picture["state"] == "choose":
                do(web, "pick-picture", name=picture["name"], take=1)


def test_from_the_cast_to_every_take_chosen(web, fake, root):
    do(web, "settle")
    whole_cast(web)
    assert now(web) == "cast"  # nobody has a voice yet
    voices = root / "sample/voices.json"
    voices.write_text(json.dumps({"MARA": "iris", "JOEL-40": "rex", "voiceover": "leo"}))
    assert now(web) == "plan"
    assert approve(web, "plan", 20).status_code == 200
    assert now(web) == "scenes"

    do(web, "shoot", again=["E01-S01"])
    first = show(web)["shots"][0]
    assert [t["number"] for t in first["takes"]] == [1]
    assert first["to_pay"] == first["planned"] - 1  # it counts as one of the planned

    assert do(web, "shoot")["error"] is None
    for shot in show(web)["shots"]:
        assert shot["to_pay"] == 0
        do(web, "pick-take", name=shot["id"], take=1)
    assert now(web) == "cut"
    do(web, "voiceover")
    assert show(web)["cut"]["voiceover"][0]["url"].startswith("/files/sample/season-01/e01/vo/")


def test_a_choice_made_while_pictures_are_made_adds_nothing_to_the_price(web, fake, root):
    approve(web, "refs", 20)
    do(web, "pictures", again=["JOEL-40-front"])
    count = len(fake.paid)
    ready = [p["name"] for p in show(web)["cast"] if p["state"] == "ready"]

    def choose() -> None:  # it unlocks JOEL-40-full, which was not in what was agreed to
        fake.during = None
        body = {"name": "JOEL-40-front", "take": 1}
        assert web.post(f"{ONE}/pick-picture", json=body).status_code == 200

    fake.during = choose
    assert do(web, "pictures")["error"] is None
    assert len(fake.paid) - count == len(ready)
    states = {p["name"]: p["state"] for p in show(web)["cast"]}
    assert states["JOEL-40-full"] == "ready"


def test_a_take_made_before_its_words_changed_says_so(web, fake, root):
    whole_cast(web)
    approve(web, "plan", 20)
    voices = root / "sample/voices.json"
    voices.write_text(json.dumps({"MARA": "iris", "JOEL-40": "rex", "voiceover": "leo"}))
    do(web, "shoot", again=["E01-S01"])
    assert [t["old"] for t in show(web)["shots"][0]["takes"]] == [False]
    script = root / "sample/season-01/e01/script.md"
    script.write_text(script.read_text().replace("kitchen counter", "kitchen window", 1))
    approve(web, "plan", 20)
    do(web, "shoot", again=["E01-S01"])
    assert [t["old"] for t in show(web)["shots"][0]["takes"]] == [True, False]


def test_a_voiceover_line_is_directed_on_the_page_and_sent_so(web, fake, root):
    (root / "sample/voices.json").write_text('{"voiceover": "rex"}')
    approve(web, "plan", 5)
    was, words = "I should have mailed it.", "[sigh] I should have mailed it."
    body = {"name": "E01-S05", "was": was, "words": words, "keep": True, "kind": "voiceover"}
    do(web, "words", **body)
    assert show(web)["gates"]["plan"]["state"] == "approved"
    assert [v["words"] for v in show(web)["cut"]["voiceover"]] == [words]
    do(web, "voiceover")
    assert fake.paid[-1][1] == {"text": words, "voice_id": "rex"}


def test_a_shot_that_is_chosen_is_not_rendered_again(web, fake, root):
    whole_cast(web)
    approve(web, "plan", 20)
    voices = root / "sample/voices.json"
    voices.write_text(json.dumps({"MARA": "iris", "JOEL-40": "rex", "voiceover": "leo"}))
    do(web, "shoot", again=["E01-S01"])
    do(web, "pick-take", name="E01-S01", take=1)
    first, *rest = show(web)["shots"]
    assert (first["to_render"], first["to_pay"]) == (0, 0)
    before = len(fake.paid)
    assert do(web, "shoot")["error"] is None
    assert len(fake.paid) - before == sum(s["to_pay"] for s in rest)
    assert len(show(web)["shots"][0]["takes"]) == 1
    for shot in rest:
        do(web, "pick-take", name=shot["id"], take=1)
    answer = web.post(f"{ONE}/shoot", json={})
    assert "nothing to render" in answer.json()["detail"]


def test_a_picture_has_a_name_for_reading(web):
    names = {p["name"]: p["label"] for p in show(web)["cast"]}
    assert names["MARA-34"] == "Mara: three-quarter view"
    assert names["MARA-full-coat"] == "Mara: full length (coat)"
    assert names["YOUNG-MARA-front"] == "Young Mara: front portrait"
    assert names["JOEL-40-front"] == "Joel, 40: front portrait"
    assert names["PORCH"] == "Porch"


def test_an_approval_is_only_for_what_was_on_screen(web, root):
    files = show(web)["gates"]["refs"]["files"]
    assets = root / "sample/assets.md"
    assets.write_text(assets.read_text() + "\n")
    answer = web.post(f"{ONE}/approve", json={"gate": "refs", "limit": 5, "files": files})
    assert answer.status_code == 400
    assert "changed since the page showed it" in answer.json()["detail"]
    assert not list(root.rglob("approvals.json"))


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ({"gate": "refs"}, "needs a limit"),
        ({"gate": "refs", "limit": 0}, "above zero"),
        ({"gate": "cut", "limit": 5}, "a cut has none"),
        ({"gate": "cut"}, "no cut to approve"),
        ({"gate": "all", "limit": 5}, "no approval called all"),
    ],
)
def test_an_approval_that_makes_no_sense_is_refused(web, root, body, why):
    files = show(web)["gates"].get(body["gate"], {"files": {}})["files"]
    answer = web.post(f"{ONE}/approve", json=body | {"files": files})
    assert answer.status_code == 400
    assert why in answer.json()["detail"]
    assert not list(root.rglob("approvals.json"))


def test_a_change_withdraws_the_approval_on_the_page_too(web, edit):
    approve(web, "plan", 20)
    edit("season-01/e01/script.md", "She opens it.", "She opens it slowly.")
    gate = show(web)["gates"]["plan"]
    assert (gate["state"], gate["changed"]) == ("withdrawn", ["script.md"])


def test_the_finished_file_is_approved_and_released(web, folder, monkeypatch):
    monkeypatch.setattr("mstudio.page.probe", lambda path: type("Info", (), {"seconds": 74.0}))
    video = folder / "out/cut.mp4"
    video.parent.mkdir()
    video.write_bytes(b"a cut")
    assert show(web)["cut"]["length"] == 74
    assert "no approved cut" in web.post(f"{ONE}/export", json={}).json()["detail"]
    assert approve(web, "cut").status_code == 200
    assert require_approval(cut_scope("sample/s01e01", folder.parents[2])).limit_usd is None
    assert show(web)["cut"]["released"] is None
    assert do(web, "export")["file"].endswith("sample-s01e01.mp4")
    assert show(web)["cut"]["released"].endswith("sample-s01e01.mp4")
    video.write_bytes(b"another cut")
    page = show(web)
    assert (page["gates"]["cut"]["state"], page["cut"]["released"]) == ("withdrawn", None)


def test_the_cut_is_made_in_one_go_and_goes_on_without_captions(web, monkeypatch):
    did = []

    def no_model(*_):
        raise StudioError("captions need the speech model")

    monkeypatch.setattr(server, "update_timeline", lambda *_: did.append("timeline"))
    monkeypatch.setattr(server, "make_captions", no_model)
    monkeypatch.setattr(server, "cut", lambda *_: did.append("cut"))
    job = do(web, "cut")
    assert did == ["timeline", "cut"]
    assert job["error"] is None
    assert "No new captions: captions need the speech model" in job["lines"]


def test_one_job_at_a_time(web, monkeypatch):
    go = threading.Event()
    monkeypatch.setattr(server, "update_timeline", lambda *_: go.wait(5))
    monkeypatch.setattr(server, "make_captions", lambda *_: None)
    monkeypatch.setattr(server, "cut", lambda *_: None)
    try:
        assert web.post(f"{ONE}/cut", json={}).json()["running"] is True
        answer = web.post(f"{ONE}/pictures", json={})
        assert answer.status_code == 400
        assert "still busy: Making the cut" in answer.json()["detail"]
    finally:
        go.set()


def test_a_failure_nobody_foresaw_ends_the_job_and_is_shown(web, monkeypatch):
    monkeypatch.setattr(threading, "excepthook", lambda *_: None)
    monkeypatch.setattr(server, "update_timeline", lambda *_: 1 / 0)
    job = do(web, "cut")
    assert (job["running"], "ZeroDivisionError" in job["error"]) == (False, True)


def test_without_media_services_it_still_opens(web, fake):
    assert web.get("/api/media").json() == {"up": True, "url": "http://fake", "why": None}
    fake.off = True
    link = web.get("/api/media").json()
    assert link["up"] is False
    assert "not running" in link["why"]
    page = show(web)
    assert "not running" in page["media_off"]
    assert page["gates"]["refs"]["estimate"] is None


def test_music_is_added_and_an_old_one_set_aside(web, root):
    audio = root / "sample/audio"
    at = "/api/series/sample/music/theme"
    assert web.put(f"{at}?suffix=.MP3", content=b"one").status_code == 200
    assert (audio / "theme.mp3").read_bytes() == b"one"
    assert web.put(f"{at}?suffix=.wav", content=b"two").status_code == 200
    assert (audio / "theme.wav").read_bytes() == b"two"
    assert not (audio / "theme.mp3").exists()
    assert (audio / "earlier/theme.1.mp3").read_bytes() == b"one"
    music = {m["name"]: m["url"] for m in show(web)["cut"]["music"]}
    assert music["theme"].startswith("/files/sample/audio/theme.wav")
    assert music["sting"] is None
    for bad in (
        f"{at}?suffix=.sh",
        f"{at}?suffix=/../x.mp3",
        "/api/series/sample/music/x?suffix=.mp3",
    ):
        assert web.put(bad, content=b"x").status_code == 400
    assert web.put(f"{at}?suffix=.mp3", content=b"").status_code == 400


def test_another_site_cannot_use_it(web, root):
    files = show(web)["gates"]["refs"]["files"]
    body = {"gate": "refs", "limit": 5, "files": files}
    assert web.post(f"{ONE}/approve", json=body, headers={"x-mstudio": ""}).status_code == 403
    assert web.put("/api/series/sample/music/theme?suffix=.mp3", content=b"x",
                   headers={"x-mstudio": ""}).status_code == 403  # fmt: skip
    assert web.get(ONE, headers={"host": "evil.example"}).status_code == 400
    assert not list(root.rglob("approvals.json"))


def test_it_serves_only_pictures_and_sound_from_the_series(web, root):
    (root.parent / "secret.png").write_bytes(b"x")
    for path in ("sample/assets.md", "sample/refs.json", "../secret.png", "%2e%2e/secret.png",
                 "sample/none.png", "sample"):  # fmt: skip
        assert web.get(f"/files/{path}").status_code == 404, path


def test_the_page_itself_is_served_when_it_is_built(root, fake, tmp_path):
    ui = tmp_path / "ui"
    ui.mkdir()
    (ui / "index.html").write_text("<p>the page</p>")
    web = TestClient(create_app(root, fake.media, ui=ui), base_url="http://127.0.0.1")
    assert "the page" in web.get("/").text
    without = TestClient(create_app(root, fake.media, ui=tmp_path), base_url="http://127.0.0.1")
    assert "m-studio-start.sh" in without.get("/").text


def test_opening_the_page_is_quick(web, root):
    write_approval(plan_scope("sample/s01e01", root), 5, {})
    began = time.monotonic()
    for _ in range(5):
        show(web)
    assert time.monotonic() - began < 2
