"""Captions: the script's exact words, at the times they are spoken.

The words are known, and only their timing is not. A speech model on this Mac hears each clip
and voiceover, and its words are matched to the script's in order. What it heard is never
shown. Where it differs from the script the line is flagged, because the take may be wrong.

captions.json, by shot or voiceover file. Times count from the start of that file, so a trim
changes nothing. They can be edited, and are kept until the take or the words change.
"""

import hashlib
import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from mstudio.files import write_json
from mstudio.problem import StudioError
from mstudio.prompt import write_prompt
from mstudio.script import without_tags
from mstudio.series import SERIES_DIR, Plan, episode_dir, plan_episode, read_cast
from mstudio.shoot import Reel
from mstudio.timeline import FILE as TIMELINE
from mstudio.timeline import ShotCut, Timeline, read_timeline, voice_files
from mstudio.vo import find_sound

FILE = "captions.json"
MODEL_DIR = "MSTUDIO_WHISPER_DIR"

LONGEST = 44  # characters at once: two lines
LINGER = 0.4  # seconds a caption stays after its last word
SHORTEST = 0.7
GUESS = 0.35  # seconds for a word that was not heard

Say = Callable[[str], None]


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class Caption:
    text: str
    at: float
    end: float


@dataclass(frozen=True)
class Spoken:
    """One sound file, the script's lines in it, and where it sits in its shot."""

    key: str
    shot: ShotCut
    sound: Path
    lines: tuple[str, ...]
    offset: float  # what to add to a time in the file for a time in the shot


def make_captions(episode: str, say: Say, root: Path = SERIES_DIR) -> None:
    """Time every spoken line whose take or words are new."""
    plan, folder = plan_episode(episode, root), episode_dir(episode, root)
    timeline = read_timeline(folder / TIMELINE)
    spoken = find_spoken(plan, timeline, folder, root)
    kept = read_captions(folder)
    entries = {}
    for s in spoken:
        if is_current(kept.get(s.key), s):
            entries[s.key] = kept[s.key]
            say(f"{s.key}  already timed")
            continue
        captions, differs = time_lines(s.lines, hear(s.sound))
        entries[s.key] = {
            "sound": _print(s.sound),
            "lines": list(s.lines),
            "captions": [{"text": c.text, "at": c.at, "end": c.end} for c in captions],
        }
        say(f"{s.key}  {len(captions)} captions")
        for line, heard in differs:
            say(f'  CHECK  the script says "{line}", and it sounds like "{heard}"')
    write_json(folder / FILE, entries)
    if not spoken:
        say(f"{episode} has nothing to caption")


def find_spoken(plan: Plan, timeline: Timeline, folder: Path, root: Path) -> list[Spoken]:
    """Every sound with words that need a caption, for the takes the timeline uses."""
    cast = read_cast(plan.name.split("/")[0], root)
    script = {p.shot.id: p.shot for p in plan.shots}
    voiced = {file: without_tags(words) for file, _, words in voice_files(plan)}
    found = []
    for shot in timeline.shots:
        if shot.id in script and script[shot.id].has_dialogue and shot.take:
            lines = write_prompt(script[shot.id], cast.assets, cast.refs).lines
            clip = Reel(folder).path(shot.id, shot.take, ".mp4")
            if clip.is_file():
                words = tuple(line for _, line in lines)
                found.append(Spoken(shot.id, shot, clip, words, -shot.start))
        for voice in shot.vo:
            words = voiced.get(str(Path(voice.file).with_suffix("")))
            sound = find_sound(folder, voice.file)
            # A note on screen is its own caption.
            if words and sound and not any(same_words(words, o.text) for o in shot.overlays):
                found.append(Spoken(voice.file, shot, sound, (words,), voice.at))
    return found


def without_captions(episode: str, root: Path = SERIES_DIR) -> list[str]:
    """What is spoken in an episode and has no captions, or old ones."""
    plan, folder = plan_episode(episode, root), episode_dir(episode, root)
    kept = read_captions(folder)
    spoken = find_spoken(plan, read_timeline(folder / TIMELINE), folder, root)
    return [s.key for s in spoken if not is_current(kept.get(s.key), s)]


def same_words(spoken: str, shown: str) -> bool:
    """Whether a note shows what is being said, though perhaps shortened or signed."""
    a, b = _units(spoken), _units(shown)
    match = SequenceMatcher(None, a, b, autojunk=False)
    return sum(m.size for m in match.get_matching_blocks()) >= len(a) / 2


def read_captions(folder: Path) -> dict[str, dict]:
    path = folder / FILE
    try:
        return json.loads(path.read_text("utf-8")) if path.is_file() else {}
    except ValueError:
        raise StudioError(f"{path} is damaged. Delete it, and captions will write it") from None


def is_current(entry: dict | None, spoken: Spoken) -> bool:
    """Whether captions were timed on this very sound, for these words."""
    return (
        entry is not None
        and entry.get("sound") == _print(spoken.sound)
        and entry.get("lines") == list(spoken.lines)
    )


def shown_captions(entry: dict, spoken: Spoken, seconds: float) -> list[Caption]:
    """An entry's captions in its shot's own time, without what was trimmed away."""
    try:
        found = [(str(c["text"]), float(c["at"]), float(c["end"])) for c in entry["captions"]]
    except (KeyError, TypeError, ValueError):
        raise StudioError(f'{FILE}: {spoken.key} needs "text", "at" and "end"') from None
    shown = []
    for text, at, end in found:
        at, end = max(0.0, at + spoken.offset), min(seconds, end + spoken.offset)
        if end - at > 0.1:
            shown.append(Caption(text, at, end))
    return shown


def time_lines(
    lines: tuple[str, ...], heard: list[Word]
) -> tuple[list[Caption], list[tuple[str, str]]]:
    """The lines as captions, and each line that was heard differently with what was heard."""
    tokens = [(i, token) for i, line in enumerate(lines) for token in line.split()]
    script = [(unit, n) for n, (_, token) in enumerate(tokens) for unit in _units(token)]
    sounds = [(unit, word) for word in heard for unit in _units(word.text)]
    match = SequenceMatcher(None, [u for u, _ in script], [u for u, _ in sounds], autojunk=False)

    times: list[tuple[float, float] | None] = [None] * len(tokens)
    instead: dict[int, None] = {}  # lines that differ
    said: dict[int, list[Word]] = {}
    for kind, a, b, c, d in match.get_opcodes():
        if kind == "equal":
            for (_, n), (_, word) in zip(script[a:b], sounds[c:d], strict=True):
                start, end = times[n] or (word.start, word.end)
                times[n] = (min(start, word.start), max(end, word.end))
                said.setdefault(tokens[n][0], []).append(word)
            continue
        if kind == "replace":  # said differently, but said then
            start, end = sounds[c][1].start, sounds[d - 1][1].end
            for i, (_, n) in enumerate(script[a:b]):
                step = (end - start) / (b - a)
                now = (start + i * step, start + (i + 1) * step)
                was = times[n] or now
                times[n] = (min(was[0], now[0]), max(was[1], now[1]))
        near = script[a:b] or script[a - 1 : a] or script[:1]  # an extra word joins the one before
        touched = list(dict.fromkeys(tokens[n][0] for _, n in near))
        instead.update(dict.fromkeys(touched))
        for line in touched[:1]:
            said.setdefault(line, []).extend(word for _, word in sounds[c:d])

    _fill(times)
    captions = []
    for i in range(len(lines)):
        captions += _captions([(t, times[n]) for n, (line, t) in enumerate(tokens) if line == i])
    for n, (now, after) in enumerate(zip(captions, captions[1:], strict=False)):
        captions[n] = Caption(now.text, now.at, max(now.at, min(now.end, after.at)))
    differs = []
    for i in sorted(instead):
        words = dict.fromkeys(said.get(i, []))
        differs.append((lines[i], " ".join(word.text for word in words) or "nothing"))
    return captions, differs


def _fill(times: list[tuple[float, float] | None]) -> None:
    """Give words that were not heard the time between their neighbours."""
    n = 0
    while n < len(times):
        if times[n] is not None:
            n += 1
            continue
        stop = next((m for m in range(n, len(times)) if times[m] is not None), len(times))
        count = stop - n
        before = times[n - 1][1] if n else None
        after = times[stop][0] if stop < len(times) else None
        if before is None:
            before = max(0.0, (after or 0.0) - GUESS * count) if after is not None else 0.0
        if after is None:
            after = before + GUESS * count
        step = max(0.0, after - before) / count
        for i in range(count):
            times[n + i] = (before + i * step, before + (i + 1) * step)
        n = stop


def _captions(words: list[tuple[str, tuple[float, float]]]) -> list[Caption]:
    """One line as captions of at most two lines, broken where the sense breaks."""
    text = " ".join(word for word, _ in words)
    if len(text) > LONGEST and len(words) > 1:

        def cost(i: int) -> float:
            left = " ".join(word for word, _ in words[:i])
            ends = {".": 24, "!": 24, "?": 24, ",": 14, ";": 14, ":": 14}.get(left[-1], 0)
            return abs(len(text) - 2 * len(left)) - ends

        i = min(range(1, len(words)), key=cost)
        return _captions(words[:i]) + _captions(words[i:])
    at, end = words[0][1][0], words[-1][1][1]
    return [Caption(text, round(at, 2), round(max(end + LINGER, at + SHORTEST), 2))]


SHORT = {"can't": "can not", "won't": "will not", "cannot": "can not", "gonna": "going to"}
ENDINGS = (("n't", " not"), ("'re", " are"), ("'ve", " have"), ("'ll", " will"), ("'m", " am"),
           ("'d", " would"), ("'s", " is"))  # fmt: skip


def _units(text: str) -> list[str]:
    """Words as they are matched: no case or punctuation, and contractions spelled out."""
    units = []
    for word in re.findall(r"[^\W_]+(?:'[^\W_]+)*", text.lower().replace("’", "'")):
        word = SHORT.get(word, word)
        for ending, full in ENDINGS:
            if word.endswith(ending):
                word = word.removesuffix(ending) + full
                break
        units += word.split()
    return units


def _print(sound: Path) -> str:
    return hashlib.sha256(sound.read_bytes()).hexdigest()[:16]


def hear(sound: Path) -> list[Word]:
    """The words in a file and when each is said, by the speech model on this Mac."""
    folder = os.environ.get(MODEL_DIR)
    if not folder or not (Path(folder) / "model.bin").is_file():
        raise StudioError(
            f"captions need the speech model media-services keeps. Set {MODEL_DIR} to its"
            " data/models/faster-whisper-small folder. Nothing is downloaded"
        )
    try:
        from faster_whisper import WhisperModel  # large, and nothing else here needs it
    except ImportError:
        raise StudioError(
            "captions need the speech library. Get it with: uv sync --group captions"
        ) from None
    model = _MODELS.get(folder)
    if model is None:
        model = _MODELS[folder] = WhisperModel(
            folder, device="cpu", compute_type="int8", local_files_only=True
        )
    segments, _ = model.transcribe(str(sound), word_timestamps=True, language="en")
    return [
        Word(w.word.strip(), float(w.start), float(w.end)) for s in segments for w in s.words or ()
    ]


_MODELS: dict[str, object] = {}  # loading takes a second, so once a run
