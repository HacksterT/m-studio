"""The start and stop scripts, in a copy of the repo where every tool only says what it did."""

import os
import subprocess
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def run(tmp_path):
    """Run a script. `running` is whether a studio is, and `busy` whether it has a job."""
    tools, repo = tmp_path / "bin", tmp_path / "repo"
    for folder in (tools, repo / "scripts", repo / ".venv/bin", repo / "ui/node_modules"):
        folder.mkdir(parents=True)
    for name in ("package-lock.json", "node_modules/.package-lock.json"):
        (repo / "ui" / name).write_text("{}")
    for script in SCRIPTS.iterdir():
        copy = repo / "scripts" / script.name
        copy.write_bytes(script.read_bytes())
        copy.chmod(0o755)
    log = tmp_path / "did.txt"

    def tool(path: Path, text: str) -> None:
        path.write_text(f"#!/bin/bash\n{text}\n")
        path.chmod(0o755)

    tool(repo / ".venv/bin/python", "echo 12290")
    tool(repo / ".venv/bin/mstudio", f'echo "SERVED $*" >> "{log}"; touch "{tmp_path}/up"; sleep 2')
    tool(tools / "open", f'echo "OPENED $1" >> "{log}"')
    tool(tools / "npm", f'echo "NPM $*" >> "{log}"')
    tool(tools / "sleep", "/bin/sleep 0.02")

    def run_(name: str, *args: str, running: bool = False, busy: bool = False, builds: bool = True):
        log.write_text("")
        (tmp_path / "up").unlink(missing_ok=True)
        if running:
            (tmp_path / "up").touch()
        victim = subprocess.Popen(["/bin/sleep", "30"]) if running else None
        state = "true" if busy else "false"
        tool(tools / "curl", f'[ -f "{tmp_path}/up" ] && echo \'{{"running":{state}}}\'')
        tool(tools / "pgrep", f"echo {victim.pid}" if victim else "exit 1")
        tool(tools / "ps", 'echo "mstudio serve --port 12290"')
        if not builds:
            tool(tools / "npm", "exit 1")
        done = subprocess.run(
            ["bash", repo / "scripts" / f"m-studio-{name}.sh", *args],
            env={"PATH": f"{tools}:{os.environ['PATH']}", "HOME": str(tmp_path)},
            capture_output=True,
            text=True,
        )
        for _ in range(100):  # it is started in the background, and may not have spoken yet
            if "is up" not in done.stdout or "SERVED" in log.read_text():
                break
            time.sleep(0.02)
        stopped = False
        if victim:
            try:
                stopped = victim.wait(0.5) != 0
            except subprocess.TimeoutExpired:
                victim.kill()
                victim.wait()
        return done.returncode, done.stdout, log.read_text(), stopped

    return run_


def test_start_builds_starts_and_opens_the_page(run):
    code, said, did, _ = run("start")
    assert (code, "The studio is up:  http://127.0.0.1:12290" in said) == (0, True)
    assert "NPM run build" in did
    assert "SERVED serve --port 12290" in did
    assert "OPENED http://127.0.0.1:12290" in did


def test_start_leaves_a_busy_studio_alone(run):
    code, said, did, stopped = run("start", running=True, busy=True)
    assert (code, stopped) == (0, False)
    assert "was not restarted" in said
    assert "OPENED" in did
    assert "SERVED" not in did


def test_start_restarts_an_idle_one(run):
    code, _, did, stopped = run("start", running=True)
    assert (code, stopped) == (0, True)
    assert "SERVED" in did


def test_a_page_that_does_not_build_is_not_started(run):
    code, said, did, _ = run("start", builds=False)
    assert (code, "The build failed" in said) == (1, True)
    assert "SERVED" not in did


def test_stop(run):
    assert run("stop")[:2] == (0, "The studio was not running.\n")
    code, said, _, stopped = run("stop", running=True)
    assert (code, stopped) == (0, True)
    assert "The studio is stopped" in said


def test_stop_refuses_while_it_is_busy_unless_forced(run):
    code, said, _, stopped = run("stop", running=True, busy=True)
    assert (code, stopped) == (1, False)
    assert "--force" in said
    assert run("stop", "--force", running=True, busy=True)[3] is True


def test_neither_touches_media_services():
    for script in SCRIPTS.iterdir():
        assert "media-services-st" not in script.read_text()
