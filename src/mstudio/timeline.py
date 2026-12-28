"""timeline.json: how an episode's chosen takes become one video.

A person or an agent edits it, so reading it is strict and says what is wrong and where. Every
time inside a shot counts from where that shot starts playing, so shots can be moved, trimmed
or taken out without touching any other line.
"""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path
from typing import Any

from mstudio.files import read_picks, write
from mstudio.problem import StudioError
from mstudio.series import SERIES_DIR, Plan, episode_dir, plan_episode

FILE = "timeline.json"
VERSION = 1

VOICE_AT = 0.8  # seconds into its shot
MUSIC_AT_END = 15  # seconds of theme that every episode closes on
THEME_DB = -18
STING_BEFORE_END = 1.0
STING_DB = -6

Say = Callable[[str], None]


@dataclass(frozen=True)
class Voice:
    """A voiceover file laid over a shot."""

    file: str  # in the episode's folder. The extension can be left out
    at: float = VOICE_AT
    gain_db: float = 0


@dataclass(frozen=True)
class ShotCut:
    id: str
    take: int | None = None
    start: float = 0  # where in the take to begin
    end: float | None = None  # and to stop. None is the take's own end
    gain_db: float = 0
    vo: tuple[Voice, ...] = ()
    overlays: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Music:
    """A stretch of music, from inside one shot to the end of another."""

    file: str  # in the series' audio folder. The extension can be left out
    first: str  # "from" in the file
    to: str
    at: float = 0  # seconds into the first shot
    start: float = 0  # where in the music to begin
    gain_db: float = THEME_DB


@dataclass(frozen=True)
class Sting:
    file: str
    shot: str
    at: float
    gain_db: float = STING_DB


@dataclass(frozen=True)
class Timeline:
    shots: tuple[ShotCut, ...]
    music: tuple[Music, ...] = ()
    sting: Sting | None = None
    cards: tuple[dict, ...] = ()
    version: int = field(default=VERSION, kw_only=True)


def make_timeline(plan: Plan, picks: dict[str, dict]) -> Timeline:
    """An episode's first timeline: the script's order, the chosen takes and the usual music."""
    voices: dict[str, list[str]] = {}
    for file, shot, _ in voice_files(plan):
        voices.setdefault(shot, []).append(file)
    shots = tuple(
        ShotCut(
            id=p.shot.id,
            take=picks.get(p.shot.id, {}).get("take"),
            vo=tuple(
                Voice(file, round(VOICE_AT + i * p.shot.seconds / len(files), 2))
                for files in [voices.get(p.shot.id, [])]
                for i, file in enumerate(files)
            ),
        )
        for p in plan.shots
    )
    last = plan.shots[-1].shot
    sting = Sting("sting", last.id, max(0, last.seconds - STING_BEFORE_END))
    return Timeline(shots, _theme(plan), sting)


def voice_files(plan: Plan) -> list[tuple[str, str, str]]:
    """Each voiceover line's file, shot and words. A shot's second line is vo/E01-S05-2."""
    found, count = [], {}
    for line in plan.episode.voiceover:
        n = count[line.shot] = count.get(line.shot, 0) + 1
        found.append((f"vo/{line.shot}{f'-{n}' if n > 1 else ''}", line.shot, line.text))
    return found


def _theme(plan: Plan) -> tuple[Music, ...]:
    """The theme under every shot with voiceover and the last 15 seconds, joined where they meet."""
    shots = [p.shot for p in plan.shots]
    spoken = {v.shot for v in plan.episode.voiceover}
    left, tail, at = MUSIC_AT_END, 0, 0.0
    for i in range(len(shots) - 1, -1, -1):
        tail, at = i, max(0.0, shots[i].seconds - left)
        left -= shots[i].seconds
        if left <= 0:
            break
    music: list[Music] = []
    for i, shot in enumerate(shots):
        if i < tail and shot.id not in spoken:
            continue
        if music and music[-1].to == shots[i - 1].id:
            music[-1] = replace(music[-1], to=shot.id)
        else:
            begins = at if i == tail and shot.id not in spoken else 0
            music.append(Music("theme", shot.id, shot.id, at=round(begins, 2)))
    return tuple(music)


def update_timeline(episode: str, say: Say, root: Path = SERIES_DIR) -> Path:
    """Write an episode's timeline, or put newly chosen takes into the one it has."""
    plan = plan_episode(episode, root)
    folder = episode_dir(episode, root)
    path, picks = folder / FILE, read_picks(folder)
    if not path.is_file():
        timeline = make_timeline(plan, picks)
        write(path, render(timeline).encode())
        say(f"{path} written")
    else:
        old = read_timeline(path)
        shots = []
        for shot in old.shots:
            take = picks.get(shot.id, {}).get("take", shot.take)
            if take != shot.take:
                say(f"{shot.id} is now take {take}")
                if shot.take and (shot.start or shot.end is not None):
                    say(f"  It is still trimmed as take {shot.take} was, so look at that")
            shots.append(replace(shot, take=take))
        timeline = replace(old, shots=tuple(shots))
        if timeline == old:
            say(f"{path} is up to date")
        else:
            write(path, render(timeline).encode())
        _compare(plan, timeline, say)
    if waiting := [shot.id for shot in timeline.shots if shot.take is None]:
        say(f"No take chosen yet: {', '.join(waiting)}")
    return path


def _compare(plan: Plan, timeline: Timeline, say: Say) -> None:
    """Say where the script has moved on. It may be a hand edit, so nothing is put back."""
    here = {shot.id: shot for shot in timeline.shots}
    known = [p.shot.id for p in plan.shots]
    for shot in known:
        if shot not in here:
            say(f'{shot} is in the script and not here. To use it, add {{"id": "{shot}"}} in place')
    for shot in here:
        if shot not in known:
            say(f"{shot} is here and not in the script")
    for file, shot, _ in voice_files(plan):
        if shot in here and not here[shot].vo:
            say(f'{shot} has voiceover in the script and not here. To use it, add "{file}" to it')


def read_timeline(path: Path) -> Timeline:
    if not path.is_file():
        raise StudioError(f"there is no {path}. Write it with: mstudio timeline <episode>")
    try:
        data = json.loads(path.read_text("utf-8"))
    except json.JSONDecodeError as e:
        raise StudioError(f"{path}:{e.lineno}: is not JSON: {e.msg}") from None
    reader = _Reader()
    timeline = reader.timeline(data)
    if reader.problems:
        raise StudioError("\n".join(f"{path}: {p}" for p in reader.problems))
    return timeline


def render(timeline: Timeline) -> str:
    """The file's text, with a line to each shot and stretch of music."""
    data = asdict(timeline)
    for music in data["music"]:
        music["from"] = music.pop("first")
    order = ["file", "from", "at", "to", "start", "gain_db"]
    data["music"] = [{key: m[key] for key in order} for m in data["music"]]

    def one(value: object) -> str:
        return json.dumps(value, ensure_ascii=False)

    def many(values: list) -> str:
        return "[\n" + ",\n".join(f"    {one(v)}" for v in values) + "\n  ]" if values else "[]"

    return (
        f'{{\n  "version": {VERSION},\n  "shots": {many(data["shots"])},\n'
        f'  "music": {many(data["music"])},\n  "sting": {one(data["sting"])},\n'
        f'  "cards": {many(data["cards"])}\n}}\n'
    )


class _Reader:
    """Turns JSON into a Timeline, and keeps every problem found on the way."""

    def __init__(self) -> None:
        self.problems: list[str] = []

    def timeline(self, data: object) -> Timeline | None:
        got = self._fields(data, Timeline, "the timeline")
        if got is None:
            return None
        if got.get("version") != VERSION:
            self.problems.append(f"version is {got.get('version')}, and this reads {VERSION}")
            return None
        shots = self._each(got.get("shots"), "shots", self._shot)
        music = self._each(got.get("music", []), "music", self._music)
        sting = got.get("sting")
        if sting is not None:
            sting = self._make(sting, Sting, "sting")
        cards = self._each(got.get("cards", []), "cards", self._raw)
        if not shots and not self.problems:
            self.problems.append("shots is empty")
        if self.problems:
            return None

        order = [shot.id for shot in shots]
        for shot in dict.fromkeys(order):
            if order.count(shot) > 1:
                self.problems.append(f"{shot} is in shots {order.count(shot)} times")
        for i, m in enumerate(music):
            gone = [shot for shot in (m.first, m.to) if shot not in order]
            self.problems += [f"music[{i}] names {shot}, which is not in shots" for shot in gone]
            if not gone and order.index(m.first) > order.index(m.to):
                self.problems.append(f"music[{i}] runs from {m.first} back to {m.to}")
        if sting and sting.shot not in order:
            self.problems.append(f"sting names {sting.shot}, which is not in shots")
        return Timeline(shots, music, sting, cards)

    def _shot(self, data: object, where: str) -> ShotCut | None:
        if isinstance(data, dict) and isinstance(data.get("id"), str):
            where = data["id"]
        if isinstance(data, dict):
            data = data | {
                "vo": self._each(
                    data.get("vo", []), f"{where} vo", lambda d, w: self._make(d, Voice, w)
                ),
                "overlays": self._each(data.get("overlays", []), f"{where} overlays", self._raw),
            }
        shot = self._make(data, ShotCut, where)
        if shot and shot.end is not None and shot.end <= shot.start:
            self.problems.append(f"{where} ends at {shot.end:g}, before it starts")
        return shot

    def _music(self, data: object, where: str) -> Music | None:
        if isinstance(data, dict):
            if "first" in data:
                self.problems.append(f"{where} has first, which is not used here")
                return None
            data = {("first" if key == "from" else key): value for key, value in data.items()}
        return self._make(data, Music, where)

    def _raw(self, data: object, where: str) -> dict | None:
        if isinstance(data, dict):
            return data
        self.problems.append(f"{where} is not an object")
        return None

    def _each(self, data: object, where: str, read: Callable[[object, str], Any]) -> tuple:
        if not isinstance(data, list):
            self.problems.append(f"{where} is not a list")
            return ()
        return tuple(read(item, f"{where}[{i}]") for i, item in enumerate(data))

    def _make(self, data: object, kind: type, where: str) -> Any:
        got = self._fields(data, kind, where)
        if got is None:
            return None
        before = len(self.problems)
        for name, value in got.items():
            says = name if name != "first" else "from"
            if name in ("id", "file", "first", "to", "shot"):
                if not isinstance(value, str) or not value:
                    self.problems.append(f"{where}: {says} is not a name")
            elif name == "take":
                if value is not None and (type(value) is not int or value < 1):
                    self.problems.append(f"{where}: take is not a take's number")
            elif name in ("start", "end", "at", "gain_db"):
                if value is None and name == "end":
                    continue
                if isinstance(value, bool) or not isinstance(value, int | float):
                    self.problems.append(f"{where}: {says} is not a number")
                elif name != "gain_db" and value < 0:
                    self.problems.append(f"{where}: {says} is before the start")
        return kind(**got) if len(self.problems) == before else None

    def _fields(self, data: object, kind: type, where: str) -> dict | None:
        """The object's fields if they are the right ones. A misspelled one would do nothing."""
        if not isinstance(data, dict):
            self.problems.append(f"{where} is not an object")
            return None
        known = {f.name: f for f in fields(kind)}
        extra = [name for name in data if name not in known]
        # Whatever has no default has to be there.
        needed = [n for n, f in known.items() if f.default is f.default_factory]
        lacks = [n for n in needed if n not in data]
        shown = {"first": "from"}
        self.problems += [f"{where} has {name}, which is not used here" for name in extra]
        self.problems += [f"{where} has no {shown.get(name, name)}" for name in lacks]
        return None if extra or lacks else data
