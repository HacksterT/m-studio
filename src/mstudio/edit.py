"""Editing an episode's timeline from the page: what it shows, and saving what comes back.

timeline.json stays the only copy. The page sends the whole of it, and it is read as strictly as
one edited by hand. It is refused if the file changed after the page read it.
"""

import hashlib
import json
from pathlib import Path

from mstudio.cut import check_cut
from mstudio.files import read_picks, write
from mstudio.lettering import FONTS, read_design
from mstudio.page import file_url, length_of
from mstudio.problem import StudioError
from mstudio.series import SERIES_DIR, episode_dir, plan_episode
from mstudio.shoot import Reel
from mstudio.timeline import (
    FILE,
    Timeline,
    check_verses,
    make_timeline,
    parse_timeline,
    read_timeline,
    render,
    with_picks,
)
from mstudio.vo import find_sound


def open_edit(episode: str, root: Path = SERIES_DIR) -> dict:
    """The timeline with the takes chosen now, and what is needed to show it. Writes nothing."""
    plan, folder = plan_episode(episode, root), episode_dir(episode, root)
    series, path = folder.parent.parent, folder / FILE
    picks, design = read_picks(folder), read_design(series)
    first = make_timeline(plan, picks, design)
    timeline = with_picks(read_timeline(path), picks) if path.is_file() else first
    shots = {s.id: s for s in (*first.shots, *timeline.shots)}.values()
    clips = {s.id: Reel(folder).path(s.id, s.take, ".mp4") for s in shots if s.take}
    voices = {v.file: find_sound(folder, v.file) for s in shots for v in s.vo}
    return {
        "was": _version(path),
        "timeline": _data(timeline),
        "first": _data(first),  # what a new one would be, to put things back from
        "clips": {shot: _shown(clip, root) for shot, clip in clips.items() if clip.is_file()},
        "voices": {name: _shown(sound, root) for name, sound in voices.items() if sound},
        "words": {p.shot.id: p.shot.prompt for p in plan.shots},
        "by_hand": [
            {"shot": o.shot, "words": o.source} for o in plan.episode.overlays if o.needs_person
        ],
        "fonts": list(FONTS),
        "note_font": design.note_font,
        "problems": check_cut(timeline, folder),
    }


def save_edit(episode: str, was: str | None, data: object, root: Path = SERIES_DIR) -> dict:
    """Write a timeline that came from the page. Returns its version, and what stops a cut.

    One that could not be cut yet is still saved, so work is never lost to a missing file.
    """
    plan, folder = plan_episode(episode, root), episode_dir(episode, root)
    path = folder / FILE
    if _version(path) != was:
        raise StudioError(f"{FILE} was changed outside this page. Open it again to go on")
    timeline = parse_timeline(data)
    check_verses(plan.episode, timeline)
    write(path, render(timeline).encode())
    return {"was": _version(path), "problems": check_cut(timeline, folder)}


def _data(timeline: Timeline) -> dict:
    return json.loads(render(timeline))


def _shown(path: Path, root: Path) -> dict:
    return {"url": file_url(path, root), "seconds": length_of(path)}


def _version(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
