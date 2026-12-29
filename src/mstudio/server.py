"""The studio page: the whole workflow in a browser, on this Mac only.

Each button does what the command of the same name does, through the same function, so the
approvals and limits are the same ones. Slow or paid work runs one job at a time.

It can spend money, so it answers only to this Mac's own address, and only to its own page: a
request that changes anything needs a header that another site cannot send.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

import uvicorn
from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from mstudio.approvals import cut_scope, hashes, plan_scope, refs_scope, write_approval
from mstudio.captions import make_captions
from mstudio.cut import cut
from mstudio.edit import open_edit, save_edit
from mstudio.export import export
from mstudio.files import write
from mstudio.heard import hear_new
from mstudio.lettering import FONTS, draw_note, read_design
from mstudio.media import Media
from mstudio.page import list_series, show_episode
from mstudio.problem import StudioError
from mstudio.refs import make, pick
from mstudio.series import SERIES_DIR, plan_episode, read_cast, series_dir
from mstudio.shoot import pick as pick_take
from mstudio.shoot import prepare, shoot
from mstudio.starts import choose_start, make_stills
from mstudio.story import settle
from mstudio.suggest import dismiss
from mstudio.timeline import update_timeline
from mstudio.vo import SOUNDS, add_voiceover, find_sound, make_voiceover, read_lines, set_aside
from mstudio.voices import audition, choose_voice, open_voices
from mstudio.words import save_line, save_script, save_story, save_words

PORT = 12290
UI = Path(__file__).resolve().parents[2] / "ui" / "dist"
HEADER = "x-mstudio"
SHOWN = {".png", ".jpg", ".webp", ".mp4", *SOUNDS}
LARGEST_SOUND = 200_000_000

Say = Callable[[str], None]


@dataclass
class Job:
    """One piece of work, and what it has said so far."""

    kind: str
    episode: str
    title: str
    lines: list[str] = field(default_factory=list)
    running: bool = True
    error: str | None = None


class Desk:
    """Runs one job at a time, and keeps the last one to be read."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.job: Job | None = None

    @property
    def running(self) -> Job | None:
        return self.job if self.job and self.job.running else None

    def start(self, kind: str, episode: str, title: str, work: Callable[[Say], None]) -> Job:
        with self._lock:
            if self.running:
                raise StudioError(f"still busy: {self.running.title}")
            job = self.job = Job(kind, episode, title)

        def run() -> None:
            try:
                work(lambda line: job.lines.append(line.strip("\n")))
            except StudioError as e:
                job.error = str(e)
            except Exception as e:  # a page that waits for ever would hide it
                job.error = f"the studio failed: {type(e).__name__}: {e}"
                raise
            finally:
                job.running = False

        # Not a daemon: a paid clip on its way is waited for if the server is asked to stop.
        threading.Thread(target=run, name=kind).start()
        return job


class Approve(BaseModel):
    gate: str
    files: dict[str, str]  # the hashes that were on screen
    limit: float | None = None


class Again(BaseModel):
    again: list[str] = []


class Pick(BaseModel):
    name: str
    take: int


class Words(BaseModel):
    name: str = ""  # the shot, if it is one of its
    was: str  # the words that were on screen
    words: str
    keep: bool  # approve the same limit for the script as it will be
    kind: Literal["shot", "voiceover", "story", "script"] = "shot"


class NewLine(BaseModel):
    name: str  # the shot
    at: Annotated[float, Field(ge=0, allow_inf_nan=False)]  # seconds into it, as it is trimmed
    words: str
    keep: bool  # as in Words


class Dismiss(BaseModel):
    name: str
    kind: Literal["shot", "still"]


class PickStart(BaseModel):
    name: str
    start: Literal["fresh", "last", "still"]
    still: int | None = None
    of: str | None = None  # the shot whose last frame it is, if not the one before


class Name(BaseModel):
    name: str


class Stills(BaseModel):
    name: str
    words: str | None = None  # what they show, if not the shot's own words


class PickVoice(BaseModel):
    name: str
    voice: str


class Edit(BaseModel):
    was: str | None  # the version the page opened
    timeline: Any


Number = Annotated[float, Query(allow_inf_nan=False)]
draw = lru_cache(maxsize=256)(draw_note)  # the page asks again for each it has shown


def create_app(
    root: Path = SERIES_DIR, media: Callable[[], Media] = Media, ui: Path = UI
) -> FastAPI:
    app = FastAPI(title="m-studio", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    desk, saving = Desk(), threading.Lock()

    @app.middleware("http")
    async def only_from_the_page(request: Request, call_next):
        if request.method not in ("GET", "HEAD") and request.headers.get(HEADER) != "page":
            return JSONResponse({"detail": "only the studio page may do that"}, 403)
        return await call_next(request)

    @app.exception_handler(StudioError)
    async def say_why(_: Request, e: StudioError) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, 400)

    @app.get("/api/series")
    def series() -> list[dict]:
        return list_series(root)

    @app.get("/api/media")
    def media_() -> dict:
        """Whether media-services answers. Without it everything works but making new things."""
        service = media()
        return {"up": (why := service.unreachable()) is None, "url": service.url, "why": why}

    @app.get("/api/job")
    def job() -> Job | None:
        return desk.job

    @app.get("/api/episode/{series}/{episode}")
    def episode_(series: str, episode: str) -> dict:
        return show_episode(f"{series}/{episode}", media(), root)

    @app.post("/api/episode/{series}/{episode}/approve")
    def approve(series: str, episode: str, body: Approve) -> dict:
        """Troy's signature. It holds for exactly the files that were on screen."""
        name = f"{series}/{episode}"
        plan_episode(name, root)
        scopes = {
            "refs": lambda: refs_scope(series, root),
            "plan": lambda: plan_scope(name, root),
            "cut": lambda: cut_scope(name, root),
        }
        if body.gate not in scopes:
            raise StudioError(f"there is no approval called {body.gate}")
        scope = scopes[body.gate]()
        if scope.spends == (body.limit is None):
            raise StudioError("spending needs a limit, and a cut has none")
        now = hashes(scope)
        if body.gate == "cut" and "missing" in now.values():
            raise StudioError("there is no cut to approve")
        if body.files != now:
            raise StudioError("it changed since the page showed it. Look at it again")
        write_approval(scope, body.limit, now)
        return {"approved": body.gate}

    @app.post("/api/episode/{series}/{episode}/pictures")
    def pictures(series: str, episode: str, body: Again) -> Job:
        number = plan_episode(f"{series}/{episode}", root).episode.number
        again = tuple(dict.fromkeys(body.again))
        title = f"Making {', '.join(again)}" if again else "Making the pictures"
        return desk.start(
            "pictures",
            f"{series}/{episode}",
            title,
            lambda say: make(
                series, media(), say, episode=None if again else number, again=again, root=root
            ),
        )

    @app.post("/api/episode/{series}/{episode}/pick-picture")
    def pick_picture(series: str, episode: str, body: Pick) -> dict:
        said: list[str] = []
        pick(series, body.name, body.take, said.append, root)
        return {"said": said}

    @app.get("/api/episode/{series}/{episode}/voices")
    def voices(series: str, episode: str) -> dict:
        return open_voices(f"{series}/{episode}", media(), root)

    @app.post("/api/episode/{series}/{episode}/audition")
    def audition_(series: str, episode: str, body: PickVoice) -> Job:
        name = f"{series}/{episode}"
        title = f"Reading {body.name}'s line"
        return desk.start(
            "audition", name, title, lambda _: audition(name, body.name, body.voice, media(), root)
        )

    @app.post("/api/episode/{series}/{episode}/pick-voice")
    def pick_voice(series: str, episode: str, body: PickVoice) -> dict:
        choose_voice(f"{series}/{episode}", body.name, body.voice, media(), root)
        return {"voice": body.voice}

    @app.post("/api/episode/{series}/{episode}/shoot")
    def shoot_(series: str, episode: str, body: Again) -> Job:
        name, again = f"{series}/{episode}", tuple(dict.fromkeys(body.again))
        # A shot with a take chosen is finished, whatever number was planned.
        shots = show_episode(name, media(), root)["shots"]
        only = () if again else tuple(s["id"] for s in shots if s["chosen"] is None)
        if not again and not only:
            raise StudioError("every scene has a take chosen, so there is nothing to render")
        run = prepare(name, only=only, again=again, root=root)
        title = f"Rendering {', '.join(again)}" if again else "Rendering the scenes"

        def work(say: Say) -> None:
            try:
                shoot(run, media(), say)
            finally:  # a limit reached half way still leaves clips to hear
                hear_new(name, say, root)

        return desk.start("shoot", name, title, work)

    @app.post("/api/episode/{series}/{episode}/words")
    def words_(series: str, episode: str, body: Words) -> dict:
        if desk.running:
            raise StudioError(f"still busy: {desk.running.title}. Change the words after it")
        with saving:
            name, change = f"{series}/{episode}", (body.was, body.words, body.keep, root)
            if body.kind in ("story", "script"):
                (save_story if body.kind == "story" else save_script)(name, *change)
            else:
                save = save_line if body.kind == "voiceover" else save_words
                save(name, body.name, *change)
        return {"saved": body.kind}

    @app.post("/api/episode/{series}/{episode}/settle")
    def settle_(series: str, episode: str) -> dict:
        plan_episode(f"{series}/{episode}", root)
        settle(f"{series}/{episode}", root)
        return {"settled": True}

    @app.post("/api/episode/{series}/{episode}/dismiss")
    def dismiss_(series: str, episode: str, body: Dismiss) -> dict:
        with saving:
            dismiss(f"{series}/{episode}", body.name, body.kind, root)
        return {"dismissed": body.name}

    @app.post("/api/episode/{series}/{episode}/start")
    def start_(series: str, episode: str, body: PickStart) -> dict:
        choose_start(f"{series}/{episode}", body.name, body.start, body.still, root, body.of)
        return {"start": body.start}

    @app.post("/api/episode/{series}/{episode}/stills")
    def stills_(series: str, episode: str, body: Stills) -> Job:
        name = f"{series}/{episode}"
        return desk.start(
            "stills",
            name,
            f"Making stills for {body.name}",
            lambda say: make_stills(name, body.name, media(), say, root, body.words),
        )

    @app.post("/api/episode/{series}/{episode}/pick-take")
    def pick_shot(series: str, episode: str, body: Pick) -> dict:
        if desk.running and desk.running.kind in ("voiceover", "line"):
            raise StudioError("the voiceover is being made. Choose again in a moment")
        said: list[str] = []
        pick_take(f"{series}/{episode}", body.name, body.take, said.append, root)
        return {"said": said}

    @app.post("/api/episode/{series}/{episode}/voiceover")
    def voiceover(series: str, episode: str, body: Again) -> Job:
        name, again = f"{series}/{episode}", tuple(dict.fromkeys(body.again))
        return desk.start(
            "voiceover",
            name,
            "Making the voiceover",
            lambda say: make_voiceover(name, media(), say, again, root),
        )

    @app.post("/api/episode/{series}/{episode}/line")
    def line(series: str, episode: str, body: NewLine) -> Job:
        name = f"{series}/{episode}"
        return desk.start(
            "line",
            name,
            "Reading the new line",
            lambda say: add_voiceover(
                name, body.name, body.at, body.words, body.keep, media(), say, root
            ),
        )

    @app.post("/api/episode/{series}/{episode}/read")
    def read(series: str, episode: str) -> Job:
        """Everything that is said, to play an episode through. The voiceover is the cut's own."""
        name = f"{series}/{episode}"

        def work(say: Say) -> None:
            read_lines(name, media(), say, root)
            make_voiceover(name, media(), say, root=root)

        return desk.start("read", name, "Reading the lines", work)

    @app.post("/api/episode/{series}/{episode}/cut")
    def cut_(series: str, episode: str) -> Job:
        name = f"{series}/{episode}"

        def work(say: Say) -> None:
            update_timeline(name, say, root)
            try:
                make_captions(name, say, root)
            except StudioError as e:  # a cut without them can still be judged
                say(f"No new captions: {e}")
            cut(name, say, root)

        return desk.start("cut", name, "Making the cut", work)

    @app.get("/api/episode/{series}/{episode}/timeline")
    def timeline(series: str, episode: str) -> dict:
        return open_edit(f"{series}/{episode}", root)

    @app.put("/api/episode/{series}/{episode}/timeline")
    def save_timeline(series: str, episode: str, body: Edit) -> dict:
        if desk.running and desk.running.kind == "cut":
            raise StudioError("the cut is being made. Change it again in a moment")
        if desk.running and desk.running.kind == "line":
            raise StudioError("a line is being added to it. Change it again in a moment")
        with saving:
            return save_edit(f"{series}/{episode}", body.was, body.timeline, root)

    @app.get("/api/series/{series}/note.png")
    def note(
        series: str,
        text: Annotated[str, Query(max_length=500)],
        style: Literal["note", "printed"] = "note",
        turn: Number = 0,
        size: Annotated[Number, Query(gt=0, le=400)] = 84,
        font: str | None = None,
    ) -> Response:
        """A note as the cut will draw it, in the middle of a clear frame."""
        if font and font not in FONTS:
            raise StudioError(f"there is no font called {font}")
        design = read_design(series_dir(series, root))
        return Response(draw(text, style, turn, size, font, design), media_type="image/png")

    @app.post("/api/episode/{series}/{episode}/export")
    def export_(series: str, episode: str) -> dict:
        return {"file": str(export(f"{series}/{episode}", root))}

    @app.put("/api/series/{series}/music/{name}")
    async def music(series: str, name: str, suffix: str, request: Request) -> dict:
        """Put a theme or a sting in the series' audio folder. One it replaces is set aside."""
        read_cast(series, root)
        if name not in ("theme", "sting") or suffix.lower() not in SOUNDS:
            raise StudioError(f"music is a theme or a sting, as one of {', '.join(SOUNDS)}")
        if int(request.headers.get("content-length") or 0) > LARGEST_SOUND:
            raise StudioError("that file is too large for a piece of music")
        data = await request.body()
        if not data:
            raise StudioError("that file is empty")
        folder = series_dir(series, root) / "audio"
        if old := find_sound(folder, name):
            set_aside(old)
        write(folder / f"{name}{suffix.lower()}", data)
        return {"saved": name}

    @app.get("/files/{path:path}")
    def file(path: str) -> FileResponse:
        found = (root / path).resolve()
        inside = found.is_relative_to(root.resolve()) and found.suffix.lower() in SHOWN
        if not inside or not found.is_file():
            return JSONResponse({"detail": "no such file"}, 404)
        return FileResponse(found)

    if (ui / "index.html").is_file():
        app.mount("/", StaticFiles(directory=ui, html=True))
    else:

        @app.get("/")
        def unbuilt() -> PlainTextResponse:
            return PlainTextResponse("The page is not built. Run scripts/m-studio-start.sh", 503)

    return app


def serve(port: int = PORT) -> None:
    uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="warning")
