import shutil
from pathlib import Path

import pytest

SAMPLE = Path(__file__).resolve().parents[1] / "series" / "sample"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A series folder holding only a copy of the sample, as in a fresh clone."""
    shutil.copytree(SAMPLE, tmp_path / "series" / "sample")
    return tmp_path / "series"


@pytest.fixture
def edit(root: Path):
    """Replace text in one of the sample's files. The text must be there exactly once."""

    def replace(file: str, old: str, new: str) -> None:
        path = root / "sample" / file
        text = path.read_text("utf-8")
        assert text.count(old) == 1, f"{old!r} is in {file} {text.count(old)} times"
        path.write_text(text.replace(old, new), "utf-8")

    return replace
