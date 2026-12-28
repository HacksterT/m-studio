"""Writing files so that a stop half way cannot leave half of one."""

import json
import shutil
from pathlib import Path

from mstudio.problem import StudioError


def write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(f"{path.name}.part")
    draft.write_bytes(data)
    shutil.move(draft, path)


def write_json(path: Path, data: dict) -> None:
    write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode())


def read_picks(folder: Path) -> dict[str, dict]:
    """A series' or an episode's picks.json: which take was chosen, by picture or shot."""
    path = folder / "picks.json"
    try:
        return json.loads(path.read_text("utf-8")) if path.is_file() else {}
    except ValueError:
        raise StudioError(f"{path} is damaged. Restore it from the series' own repo") from None


def write_picks(folder: Path, picks: dict[str, dict]) -> None:
    write_json(folder / "picks.json", dict(sorted(picks.items())))
