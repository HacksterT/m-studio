"""The start and stop scripts, against a media-services that is only two files that say so."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def run(tmp_path):
    """Run a script. `up` is whether media-services answers, and `history` what it says."""
    tools, media = tmp_path / "bin", tmp_path / "media/scripts"
    repo = tmp_path / "repo"
    for folder in (tools, media, repo / "scripts", repo / ".venv/bin"):
        folder.mkdir(parents=True)
    for script in SCRIPTS.iterdir():
        (repo / "scripts" / script.name).write_bytes(script.read_bytes())

    def tool(path: Path, text: str) -> None:
        path.write_text(f"#!/bin/bash\n{text}\n")
        path.chmod(0o755)

    tool(repo / ".venv/bin/mstudio", "")
    for name in ("start", "stop"):
        tool(media / f"media-services-{name}.sh", f"echo RAN {name}")
    tool(tools / "open", 'echo "OPENED $1"')

    def run_(name: str, up: bool, history: str | None = "{}", busy: bool = False, **env: str):
        answer = "exit 22" if history is None else f"echo '{history}'"
        tool(tools / "curl", f'{"" if up else "exit 7"}\ncase "$*" in *history*) {answer};; esac')
        tool(tools / "pgrep", f"exit {0 if busy else 1}")
        env = {
            "PATH": f"{tools}:{os.environ['PATH']}",
            "MEDIA_SERVICES_DIR": str(media.parent),
        } | env
        script = repo / "scripts" / f"m-studio-{name}.sh"
        done = subprocess.run(["bash", script], env=env, capture_output=True, text=True)
        return done.returncode, done.stdout

    return run_


def test_start_starts_what_is_not_running(run):
    code, said = run("start", up=False)
    assert (code, "RAN start" in said) == (0, True)
    assert "The studio is ready" in said


def test_start_leaves_a_running_one_alone(run):
    code, said = run("start", up=True)
    assert code == 0
    assert "RAN" not in said
    assert "OPENED http://127.0.0.1:8410" in said


def test_stop_stops_it(run):
    assert "RAN stop" in run("stop", up=True, history='{"runs":[{"status":"done"}]}')[1]
    assert "RAN stop" in run("stop", up=False)[1]


@pytest.mark.parametrize(
    "state",
    [{"history": '{"runs":[{"status":"pending"}]}'}, {"history": None}, {"busy": True}],
)
def test_stop_refuses_when_a_render_could_be_lost(run, state):
    code, said = run("stop", up=True, **state)
    assert code == 1
    assert "Not stopped" in said
    assert "RAN" not in said


def test_a_missing_media_services_is_a_message(run, tmp_path):
    for name in ("start", "stop"):
        code, said = run(name, up=False, MEDIA_SERVICES_DIR=str(tmp_path / "nowhere"))
        assert code == 1
        assert "Set MEDIA_SERVICES_DIR" in said
