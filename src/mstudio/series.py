"""Find a series on disk, check it, and work out what an episode needs."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from mstudio.assets import (
    Assets,
    Refs,
    check_refs,
    parse_assets,
    parse_refs,
    pictures_for,
    with_sources,
)
from mstudio.problem import ParseError, Problem, StudioError
from mstudio.script import Episode, Shot, check_episode, parse_episode

SERIES_DIR = Path(__file__).resolve().parents[2] / "series"
NAME = re.compile(r"^([a-z0-9-]+)/s(\d{2})e(\d{2})$")

VOICEOVER = "voiceover"  # its entry in voices.json, beside the characters'

TAKES = 2
TAKES_WITH_DIALOGUE = 3


class CheckFailed(StudioError):
    """Problems in a series' files, one line each: path:line: message."""

    def __init__(self, found: list[str]):
        self.found = found
        super().__init__("\n".join(found))


@dataclass(frozen=True)
class ShotPlan:
    shot: Shot
    pictures: tuple[str, ...]
    takes: int


@dataclass(frozen=True)
class Plan:
    name: str
    episode: Episode
    shots: tuple[ShotPlan, ...]


def episode_dir(name: str, root: Path = SERIES_DIR) -> Path:
    """The folder of an episode named like sample/s01e01."""
    match = NAME.match(name)
    if not match:
        raise StudioError(f"{name} is not an episode name. Use the form sample/s01e01")
    folder = root / match[1] / f"season-{match[2]}" / f"e{match[3]}"
    if not (folder / "script.md").is_file():
        raise StudioError(f"there is no script at {_shown(folder / 'script.md', root)}")
    return folder


def series_dir(series: str, root: Path = SERIES_DIR) -> Path:
    """The folder of a series named like sample."""
    folder = root / series
    if not re.fullmatch(r"[a-z0-9-]+", series) or not folder.is_dir():
        raise StudioError(f"there is no series called {series}")
    return folder


@dataclass(frozen=True)
class Cast:
    """A series' pictures: their prompts, and which are used where."""

    assets: Assets
    refs: Refs

    @property
    def characters(self) -> frozenset[str]:
        return self.assets.characters

    @property
    def pictures(self) -> tuple[str, ...]:
        """Every picture any episode can use, each after the one it is made from."""
        ranges = (r for ranges in self.refs.tags.values() for r in ranges)
        return with_sources(self.refs, (p for r in ranges for p in r.pictures))


def read_cast(series: str, root: Path = SERIES_DIR) -> Cast:
    """Refuses if the assets have problems."""
    found: list[str] = []
    assets, refs = _read_assets(series_dir(series, root), root, found)
    if found:
        raise CheckFailed(found)
    return Cast(assets, refs)


def read_voices(series: str, cast: Cast, root: Path = SERIES_DIR) -> dict[str, str]:
    """voices.json: the voice id of each character who has one, and of the voiceover."""
    path = series_dir(series, root) / "voices.json"
    if not path.is_file():
        return {}
    try:
        voices = json.loads(path.read_text("utf-8"))
    except ValueError:
        voices = None
    if not isinstance(voices, dict) or not all(isinstance(v, str) for v in voices.values()):
        raise StudioError(f'{_shown(path, root)}: is not {{"MARA": "<voice id>"}}, by character')
    unknown = [tag for tag in voices if tag not in cast.characters and tag != VOICEOVER]
    if unknown:
        raise StudioError(
            f"{_shown(path, root)}: {', '.join(unknown)} is not a character in assets.md"
        )
    return {tag: voice.strip() for tag, voice in voices.items() if voice.strip()}


def check_series(series: str, root: Path = SERIES_DIR) -> dict[Path, Episode]:
    """Every episode by its folder, or CheckFailed with everything wrong in the series."""
    folder = series_dir(series, root)
    seasons = sorted(p for p in folder.glob("season-*") if p.is_dir())
    folders = [e for season in seasons for e in sorted(season.glob("e[0-9]*")) if e.is_dir()]
    if not folders:
        raise StudioError(f"{series} has no episodes")

    found: list[str] = []
    for season in seasons:
        names = [e.name for e in folders if e.parent == season]
        if names != [f"e{i:02d}" for i in range(1, len(names) + 1)]:
            found.append(f"{_shown(season, root)}: episodes are not e01, e02 and so on")
    assets, refs = _read_assets(folder, root, found)
    episodes = {e: _read_episode(e, assets, refs, root, found) for e in folders}
    if found:
        raise CheckFailed(found)
    return episodes


def plan_episode(name: str, root: Path = SERIES_DIR) -> Plan:
    """What making an episode involves. Refuses if its script or the assets have problems."""
    folder = episode_dir(name, root)
    found: list[str] = []
    assets, refs = _read_assets(folder.parent.parent, root, found)
    episode = _read_episode(folder, assets, refs, root, found)
    if found:
        raise CheckFailed(found)
    return Plan(
        name=name,
        episode=episode,
        shots=tuple(
            ShotPlan(
                shot=shot,
                pictures=tuple(
                    p for tag in shot.refs for p in pictures_for(refs, tag, episode.number)
                ),
                takes=TAKES_WITH_DIALOGUE if shot.has_dialogue else TAKES,
            )
            for shot in episode.shots
        ),
    )


def check_script(name: str, text: str, root: Path = SERIES_DIR) -> None:
    """Refuse text that would not do as an episode's script.md."""
    folder = episode_dir(name, root)
    found: list[str] = []
    assets, refs = _read_assets(folder.parent.parent, root, found)
    _read_episode(folder, assets, refs, root, found, text)
    if found:
        raise CheckFailed(found)


def _read_assets(folder: Path, root: Path, found: list[str]) -> tuple[Assets | None, Refs | None]:
    assets = _parse(folder / "assets.md", parse_assets, root, found)
    refs = _parse(folder / "refs.json", parse_refs, root, found)
    if assets and refs is not None:
        path = folder / "refs.json"
        _report(path, check_refs(refs, assets, path.read_text("utf-8")), root, found)
    return assets, refs


def _read_episode(
    folder: Path,
    assets: Assets | None,
    refs: Refs | None,
    root: Path,
    found: list[str],
    text: str | None = None,
) -> Episode | None:
    """`text` is read as the script in place of the file's own."""
    path = folder / "script.md"
    episode = _parse(path, parse_episode, root, found, text)
    if not episode:
        return None
    problems = check_episode(episode)
    if folder.name != f"e{episode.number:02d}":
        problems.append(Problem(1, f"is Episode {episode.number}, in the folder {folder.name}"))
    for shot in episode.shots:
        for tag in shot.refs:
            if assets and tag not in assets.tags:
                problems.append(
                    Problem(shot.line, f"{shot.id} uses {tag}, which assets.md does not define")
                )
            elif refs is not None and tag not in refs.tags:
                problems.append(
                    Problem(shot.line, f"{shot.id} uses {tag}, which is missing from refs.json")
                )
            elif refs is not None and not pictures_for(refs, tag, episode.number):
                problems.append(
                    Problem(
                        shot.line,
                        f"{shot.id} uses {tag}, and refs.json has no pictures of it"
                        f" for episode {episode.number}",
                    )
                )
    _report(path, sorted(problems, key=lambda p: p.line), root, found)
    return episode


def _parse(path: Path, parse, root: Path, found: list[str], text: str | None = None):
    if not path.is_file():
        found.append(f"{_shown(path, root)}: is missing")
        return None
    try:
        return parse(path.read_text("utf-8") if text is None else text)
    except ParseError as e:
        _report(path, e.problems, root, found)
        return None


def _report(path: Path, problems: list[Problem], root: Path, found: list[str]) -> None:
    found.extend(f"{_shown(path, root)}:{p.line}: {p.message}" for p in problems)


def _shown(path: Path, root: Path) -> str:
    return str(path.relative_to(root.parent))
