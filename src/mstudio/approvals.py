"""Troy's approvals: what was approved, up to what limit, and whether it still holds.

There are two gates. "plan" and "refs" allow spending, up to a limit. "cut" allows one finished
file to leave, and has no limit.

An approval is kept in approvals.json beside the thing it covers, with the hashes of the files it
was given for. It guards against mistakes, not against someone editing the file.
"""

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from mstudio.problem import StudioError
from mstudio.series import SERIES_DIR, episode_dir, series_dir

FILE = "approvals.json"


class NotApproved(StudioError):
    """Nothing may be paid for, or leave: no approval, or one that a change has withdrawn."""


@dataclass(frozen=True)
class Scope:
    """What an approval belongs to: an episode's plan or its cut, or a series' cast."""

    name: str  # sample/s01e01, or sample
    gate: str  # "plan", "refs" or "cut"
    folder: Path  # where approvals.json and spend.jsonl are
    files: tuple[Path, ...]  # a change to any of these withdraws the approval

    @property
    def command(self) -> str:
        budget = " --budget <dollars>" if self.spends else ""
        return f"mstudio approve {self.name} {self.gate}{budget}"

    @property
    def spends(self) -> bool:
        return self.gate != "cut"


@dataclass(frozen=True)
class Approval:
    limit_usd: float | None  # None for a cut
    approved_at: str
    files: dict[str, str]  # the hash of each file approved, by name
    changed: tuple[str, ...]  # files changed since, by name

    @property
    def holds(self) -> bool:
        return not self.changed


def plan_scope(episode: str, root: Path = SERIES_DIR) -> Scope:
    folder = episode_dir(episode, root)
    series = folder.parent.parent
    files = (folder / "script.md", series / "assets.md", series / "refs.json")
    return Scope(episode, "plan", folder, files)


def refs_scope(series: str, root: Path = SERIES_DIR) -> Scope:
    folder = series_dir(series, root)
    return Scope(series, "refs", folder, (folder / "assets.md", folder / "refs.json"))


def cut_scope(episode: str, root: Path = SERIES_DIR) -> Scope:
    folder = episode_dir(episode, root)
    return Scope(episode, "cut", folder, (folder / "out" / "cut.mp4",))


def hashes(scope: Scope) -> dict[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing"
        for path in scope.files
    }


def read_approval(scope: Scope) -> Approval | None:
    entry = _read(scope).get(scope.gate)
    if entry is None:
        return None
    try:
        limit = check_limit(entry["limit_usd"]) if scope.spends else None
        files = entry["files"]
        now = hashes(scope)
        changed = tuple(name for name in now if files.get(name) != now[name])
        return Approval(limit, entry["approved_at"], files, changed)
    except (AttributeError, KeyError, TypeError):
        raise StudioError(f"{scope.folder / FILE} is damaged. {_again(scope)}") from None


def require_approval(scope: Scope) -> Approval:
    """The approval in force, or NotApproved with what to do about it."""
    approval = read_approval(scope)
    if approval is None:
        raise NotApproved(f"{scope.name} has no approved {scope.gate}. {_again(scope)}")
    if not approval.holds:
        raise NotApproved(
            f"the {scope.gate} approval of {scope.name} is withdrawn:"
            f" {' and '.join(approval.changed)} changed since. {_again(scope)}"
        )
    return approval


def write_approval(scope: Scope, limit_usd: float | None, files: dict[str, str]) -> None:
    """Record an approval of files with these hashes, keeping any other gate's."""
    data = _read(scope)
    data[scope.gate] = {
        **({"limit_usd": check_limit(limit_usd)} if scope.spends else {}),
        "approved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "files": files,
    }
    path = scope.folder / FILE
    draft = path.with_suffix(".tmp")
    draft.write_text(json.dumps(data, indent=2) + "\n", "utf-8")
    draft.replace(path)


def check_limit(limit: float) -> float:
    if isinstance(limit, bool) or not math.isfinite(limit) or limit <= 0:
        raise StudioError(f"a budget is a number of dollars above zero, not {limit}")
    return float(limit)


def _read(scope: Scope) -> dict:
    path = scope.folder / FILE
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text("utf-8"))
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise StudioError(f"{path} is damaged. Restore it from the series' own repo")
    return data


def _again(scope: Scope) -> str:
    return f"Troy approves it with: {scope.command}"
