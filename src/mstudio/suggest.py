"""Wordings an agent proposes for a shot, or for its opening still, with the reason.

suggestions.json     by shot, then "shot" or "still": the words, why, and the words they replace

A suggestion changes nothing. Troy uses, edits or dismisses it on the studio page. One made for
words that have changed since is out of date, and is not shown.
"""

import json
from dataclasses import replace
from pathlib import Path

from mstudio.files import write_json
from mstudio.problem import ParseError, StudioError
from mstudio.prompt import write_prompt
from mstudio.script import Shot, with_words
from mstudio.series import SERIES_DIR, episode_dir, plan_episode, read_cast
from mstudio.starts import still_words

FILE = "suggestions.json"
KINDS = ("shot", "still")


def suggest(
    episode: str, shot: str, kind: str, words: str, why: str, root: Path = SERIES_DIR
) -> None:
    """Leave a wording for Troy to look at, in place of any left before."""
    folder, now = _find(episode, shot, root)
    words, why = " ".join(words.split()), " ".join(why.split())
    if not words or not why:
        raise StudioError("a suggestion needs its words, and why")
    was = _was(folder, now, kind)
    if words == " ".join(was.split()):
        raise StudioError(f"that is what {shot} says already")
    if kind == "shot":
        cast = read_cast(episode.split("/")[0], root)
        try:  # one that could not be saved or sent is no use to him
            with_words((folder / "script.md").read_text("utf-8"), shot, words)
            write_prompt(replace(now, prompt=words), cast.assets, cast.refs)
        except ParseError as e:
            raise StudioError("; ".join(p.message for p in e.problems)) from None
    left = _read(folder)
    left.setdefault(shot, {})[kind] = {"words": words, "why": why, "was": was}
    write_json(folder / FILE, dict(sorted(left.items())))


def suggested(folder: Path, shot: Shot) -> dict[str, dict | None]:
    """What is suggested for a shot as it is now, by kind."""
    left = _read(folder).get(shot.id, {})
    return {
        kind: {"words": s["words"], "why": s["why"]}
        if (s := left.get(kind)) and s["was"] == _was(folder, shot, kind)
        else None
        for kind in KINDS
    }


def dismiss(episode: str, shot: str, kind: str, root: Path = SERIES_DIR) -> None:
    folder, _ = _find(episode, shot, root)
    left = _read(folder)
    left.get(shot, {}).pop(kind, None)
    write_json(folder / FILE, {id: kinds for id, kinds in left.items() if kinds})


def _was(folder: Path, shot: Shot, kind: str) -> str:
    return shot.prompt if kind == "shot" else still_words(folder, shot)


def _find(episode: str, shot: str, root: Path) -> tuple[Path, Shot]:
    plan = plan_episode(episode, root)
    found = next((p.shot for p in plan.shots if p.shot.id == shot), None)
    if found is None:
        raise StudioError(f"{episode} has no shot {shot}")
    return episode_dir(episode, root), found


def _read(folder: Path) -> dict[str, dict]:
    path = folder / FILE
    try:
        return json.loads(path.read_text("utf-8")) if path.is_file() else {}
    except ValueError:
        raise StudioError(f"{path} is damaged. Delete it, and suggest again") from None
