"""timeline.json: how an episode's chosen takes become one video.

A person or an agent edits it, so reading it is strict and says what is wrong and where. Every
time inside a shot counts from where that shot starts playing, so shots can be moved, trimmed
or taken out without touching any other line.
"""

import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path
from typing import Any

from mstudio.files import read_picks, write
from mstudio.lettering import FONTS, Design, read_design
from mstudio.problem import StudioError
from mstudio.script import Episode
from mstudio.series import SERIES_DIR, Plan, episode_dir, plan_episode

FILE = "timeline.json"
VERSION = 1

VOICE_AT = 0.8  # seconds into its shot
MUSIC_AT_END = 15  # seconds of theme that every episode closes on
THEME_DB = -18
STING_BEFORE_END = 1.0
STING_DB = -6

NOTE_AT = 0.5
NOTE_Y = 42  # percent of the way down the frame
NOTE_BELOW = 14  # each further note on a shot
PRINTED = re.compile(r"\b(print|typed|ticket|receipt|screen|phone)", re.I)
OTHER_HAND = re.compile(r"\b(different|another)\b", re.I)

Say = Callable[[str], None]


@dataclass(frozen=True)
class Voice:
    """A voiceover file laid over a shot."""

    file: str  # in the episode's folder. The extension can be left out
    at: float = VOICE_AT
    gain_db: float = 0


@dataclass(frozen=True)
class Overlay:
    """Words on a shot, handwritten ("note") or on a plain card ("printed")."""

    text: str
    style: str = "note"
    x: float = 50  # its centre, in percent of the frame
    y: float = NOTE_Y
    turn: float = 2  # degrees, anticlockwise
    size: float = 84
    at: float = NOTE_AT
    seconds: float | None = None  # None is to the end of its shot
    font: str | None = None  # None is the series' own


@dataclass(frozen=True)
class ShotCut:
    id: str
    take: int | None = None
    start: float = 0  # where in the take to begin
    end: float | None = None  # and to stop. None is the take's own end
    gain_db: float = 0
    vo: tuple[Voice, ...] = ()
    overlays: tuple[Overlay, ...] = ()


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
class Still:
    """One picture out of a shot."""

    shot: str
    at: float = 0


@dataclass(frozen=True)
class VerseCard:
    """The script's verse, over a blurred still."""

    kind: str = field(default="verse", kw_only=True)
    text: str
    reference: str
    still: Still
    seconds: float = 5


@dataclass(frozen=True)
class EndCard:
    """The series' own lines, on black."""

    kind: str = field(default="end", kw_only=True)
    lines: tuple[str, ...]
    seconds: float = 3


@dataclass(frozen=True)
class Timeline:
    shots: tuple[ShotCut, ...]
    music: tuple[Music, ...] = ()
    sting: Sting | None = None
    cards: tuple[VerseCard | EndCard, ...] = ()  # after the last shot
    version: int = field(default=VERSION, kw_only=True)


def make_timeline(plan: Plan, picks: dict[str, dict], design: Design | None = None) -> Timeline:
    """An episode's first timeline: the script's order and words, the chosen takes, the usual
    music and cards."""
    notes = _overlays(plan.episode)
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
            overlays=tuple(notes.get(p.shot.id, ())),
        )
        for p in plan.shots
    )
    last = plan.shots[-1].shot
    sting = Sting("sting", last.id, max(0, last.seconds - STING_BEFORE_END))
    return Timeline(shots, _theme(plan), sting, _cards(plan, notes, design or Design()))


def _overlays(episode: Episode) -> dict[str, list[Overlay]]:
    """The notes the script gives in full, by shot. The rest need a person."""
    found: dict[str, list[Overlay]] = {}
    for item in episode.overlays:
        if item.needs_person:
            continue
        here, style = found.setdefault(item.shot, []), item.style or ""
        made = Overlay(item.text, y=NOTE_Y + NOTE_BELOW * len(here))
        if PRINTED.search(style):
            made = replace(made, style="printed", turn=0, size=52)
        elif OTHER_HAND.search(style):
            made = replace(made, font="Homemade Apple", size=64)
        here.append(made)
    return found


def _cards(
    plan: Plan, notes: dict[str, list[Overlay]], design: Design
) -> tuple[VerseCard | EndCard, ...]:
    """The verse over the shot with the note, or the last shot, and then the end card."""
    shots = [p.shot for p in plan.shots]
    shot = next((s for s in shots if s.id in notes), shots[-1])
    still = Still(shot.id, round(shot.seconds / 2, 2))
    lines = [line.replace("{reference}", plan.episode.jot) for line in design.end_card]
    if own := plan.episode.end_card:  # this episode's, in place of the series' first line
        words = re.search(r"\*([^*]+)\*", own)
        lines[0] = " ".join((words[1] if words else own).split())
    verses = [VerseCard(v.text, v.reference, still) for v in plan.episode.verses]
    return (*verses, EndCard(tuple(lines)))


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
        timeline = make_timeline(plan, picks, read_design(folder.parent.parent))
        write(path, render(timeline).encode())
        say(f"{path} written")
    else:
        old = read_timeline(path)
        timeline = with_picks(old, picks)
        for shot, new in zip(old.shots, timeline.shots, strict=True):
            if new.take != shot.take:
                say(f"{shot.id} is now take {new.take}")
                if shot.take and (shot.start or shot.end is not None):
                    say(f"  It is still trimmed as take {shot.take} was, so look at that")
        if timeline == old:
            say(f"{path} is up to date")
        else:
            write(path, render(timeline).encode())
        _compare(plan, timeline, say)
    if waiting := [shot.id for shot in timeline.shots if shot.take is None]:
        say(f"No take chosen yet: {', '.join(waiting)}")
    if by_hand := [item for item in plan.episode.overlays if item.needs_person]:
        say("Overlays that need a person to write them:")
        for item in by_hand:
            say(f"  line {item.line}: {item.source}")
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
    for shot, notes in _overlays(plan.episode).items():
        shown = [overlay.text for overlay in here[shot].overlays] if shot in here else []
        for note in notes if shot in here else ():
            if note.text not in shown:
                say(f'{shot} has a note in the script and not here: "{note.text}"')
    if gone := unused_verses(plan.episode, timeline):
        say(f"The script has a verse card that is not here: {', '.join(gone)}")
    if not any(isinstance(card, EndCard) for card in timeline.cards):
        say("There is no end card here")


def unused_verses(episode: Episode, timeline: Timeline) -> list[str]:
    here = {card.reference for card in timeline.cards if isinstance(card, VerseCard)}
    return [verse.reference for verse in episode.verses if verse.reference not in here]


def check_verses(episode: Episode, timeline: Timeline) -> None:
    """Refuse a verse card that is not the script's, to the letter. That is Scripture."""
    script = {(verse.text, verse.reference) for verse in episode.verses}
    for card in timeline.cards:
        if isinstance(card, VerseCard) and (card.text, card.reference) not in script:
            raise StudioError(
                f"the {card.reference} card is not what the script has. Scripture is checked"
                " there, so correct the script or copy the card from it"
            )


def read_timeline(path: Path) -> Timeline:
    if not path.is_file():
        raise StudioError(f"there is no {path}. Write it with: mstudio timeline <episode>")
    try:
        data = json.loads(path.read_text("utf-8"))
    except json.JSONDecodeError as e:
        raise StudioError(f"{path}:{e.lineno}: is not JSON: {e.msg}") from None
    return parse_timeline(data, f"{path}: ")


def parse_timeline(data: object, where: str = "") -> Timeline:
    """What is in a timeline.json, or everything wrong with it."""
    reader = _Reader()
    timeline = reader.timeline(data)
    if reader.problems:
        raise StudioError("\n".join(f"{where}{p}" for p in reader.problems))
    return timeline


def with_picks(timeline: Timeline, picks: dict[str, dict]) -> Timeline:
    """The same cut, of the takes that are chosen now."""
    shots = (replace(s, take=picks.get(s.id, {}).get("take", s.take)) for s in timeline.shots)
    return replace(timeline, shots=tuple(shots))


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


NUMBERS = ("start", "end", "at", "gain_db", "x", "y", "turn", "size", "seconds")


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
        cards = self._each(got.get("cards", []), "cards", self._card)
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
        for i, card in enumerate(cards):
            if isinstance(card, VerseCard) and card.still.shot not in order:
                self.problems.append(
                    f"cards[{i}] has a still of {card.still.shot}, which is not in shots"
                )
        return Timeline(shots, music, sting, cards)

    def _shot(self, data: object, where: str) -> ShotCut | None:
        if isinstance(data, dict) and isinstance(data.get("id"), str):
            where = data["id"]
        if isinstance(data, dict):
            data = data | {
                "vo": self._each(
                    data.get("vo", []), f"{where} vo", lambda d, w: self._make(d, Voice, w)
                ),
                "overlays": self._each(
                    data.get("overlays", []),
                    f"{where} overlays",
                    lambda d, w: self._make(d, Overlay, w),
                ),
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

    def _card(self, data: object, where: str) -> VerseCard | EndCard | None:
        kind = data.get("kind") if isinstance(data, dict) else None
        if kind == "verse":
            if "still" in data:
                data = data | {"still": self._make(data["still"], Still, f"{where} still")}
            return self._make(data, VerseCard, where)
        if kind == "end":
            lines = data.get("lines")
            if not isinstance(lines, list) or not all(isinstance(x, str) and x for x in lines):
                self.problems.append(f"{where}: lines is not a list of words to show")
                return None
            return self._make(data | {"lines": tuple(lines)}, EndCard, where)
        self.problems.append(f'{where} is not a card. Its kind is "verse" or "end"')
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
            elif name in ("text", "reference"):
                if not isinstance(value, str) or not value.strip():
                    self.problems.append(f"{where}: {says} has no words")
            elif name == "style":
                if value not in ("note", "printed"):
                    self.problems.append(f'{where}: style is not "note" or "printed"')
            elif name == "font":
                if value is not None and str(value) not in FONTS:
                    self.problems.append(f"{where}: font is not one of {', '.join(FONTS)}")
            elif name == "take":
                if value is not None and (type(value) is not int or value < 1):
                    self.problems.append(f"{where}: take is not a take's number")
            elif name in NUMBERS:
                if value is None and (name == "end" or (name == "seconds" and kind is Overlay)):
                    continue
                if isinstance(value, bool) or not isinstance(value, int | float):
                    self.problems.append(f"{where}: {says} is not a number")
                elif name in ("start", "end", "at") and value < 0:
                    self.problems.append(f"{where}: {says} is before the start")
                elif name in ("size", "seconds") and value <= 0:
                    self.problems.append(f"{where}: {says} is not above zero")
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
