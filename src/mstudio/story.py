"""The first step: an episode read as a story, and the season it belongs to.

story.json, beside script.md, says that Troy settled an episode's story. It allows nothing and
is not an approval: it is how the page knows to go on. Later edits leave it as it is.
"""

import re
from pathlib import Path

from mstudio.approvals import plan_scope, read_approval
from mstudio.files import write_json
from mstudio.problem import StudioError
from mstudio.script import Episode, spoken, without_tags
from mstudio.series import SERIES_DIR, check_series, episode_dir

FILE = "story.json"


def settle(episode: str, root: Path = SERIES_DIR) -> None:
    write_json(episode_dir(episode, root) / FILE, {"settled": True})


def is_settled(episode: str, root: Path = SERIES_DIR) -> bool:
    """One whose budget was ever approved was settled before there was a step for it."""
    if (episode_dir(episode, root) / FILE).is_file():
        return True
    return read_approval(plan_scope(episode, root)) is not None


def read_season(episode: str, root: Path = SERIES_DIR) -> list[dict]:
    """The episodes of this one's season in order. Empty if one of them cannot be read."""
    series, season = episode.split("/")[0], episode_dir(episode, root).parent
    try:
        episodes = check_series(series, root)
    except StudioError:  # the page says so, and this episode can still be worked on
        return []
    found = []
    for folder, e in episodes.items():
        if folder.parent == season:
            name = f"{series}/s{season.name[-2:]}{folder.name}"
            settled = is_settled(name, root)
            found.append(
                {"name": name, "number": e.number, "title": e.title, "hook": e.hook}
                | {"settled": settled}
            )
    return found


def tell(episode: Episode, lines: list[tuple[str, str]]) -> dict:
    """The story, and what only it or only the shots say. `lines` are the shots' spoken ones.

    The script tells an episode twice, as a story and as shots, and only the shots are made.
    """
    voiced = [("voiceover", v.text) for v in episode.voiceover]
    told = spoken(episode.story)
    return {
        "jot": episode.jot,
        "hook": episode.hook,
        "text": episode.story,
        "untold": _missing(told, [lines, voiced]),
        "unwritten": _missing([*lines, *voiced], [told]),
        "on_screen": [
            {"shot": o.shot, "words": o.text or _bare(o.source)} for o in episode.overlays
        ],
        "verses": [{"words": v.text, "reference": v.reference} for v in episode.verses],
        "end_card": episode.end_card,
    }


def _bare(source: str) -> str:
    """An overlay a person has to make, without the marks and the shot it begins with."""
    return re.sub(r"^S\d\d[a-z]?[,:]?\s*", "", source.replace("*", ""))


def _missing(lines: list[tuple[str, str]], places: list[list[tuple[str, str]]]) -> list[list[str]]:
    """The lines said in none of the places. One may be split between two shots."""
    said = [f" {' '.join(_words(words) for _, words in place)} " for place in places]
    return [[who, line] for who, line in lines if not any(f" {_words(line)} " in s for s in said)]


def _words(line: str) -> str:
    """Only the words of a line, so that a comma or a stage direction makes no difference."""
    line = re.sub(r"\*?\([^)]*\)\*?", " ", without_tags(line)).lower().replace("\u2019", "'")
    return " ".join(re.findall(r"[a-z0-9']+", line))
