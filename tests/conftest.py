import shutil
from pathlib import Path

import httpx
import pytest

from fake_media import FakeMedia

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


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """No test may reach a real service. One is often running on this Mac, and it charges."""

    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to use the network")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    monkeypatch.delenv("MSTUDIO_WHISPER_DIR", raising=False)  # nor load the speech model


@pytest.fixture
def fake() -> FakeMedia:
    return FakeMedia()


@pytest.fixture
def terminal(monkeypatch):
    """Sit someone at a terminal who types this when asked."""

    def sit(typed: str) -> None:
        monkeypatch.setattr("sys.stdin.isatty", lambda: True)
        monkeypatch.setattr("sys.stdout.isatty", lambda: True)
        monkeypatch.setattr("builtins.input", lambda prompt: typed)

    return sit
