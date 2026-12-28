"""Gate 2. The cut here is any small video, since only its contents matter."""

import json

import pytest

from mstudio.approvals import cut_scope, plan_scope, require_approval
from mstudio.cli import main
from mstudio.ffmpeg import binary, run
from mstudio.problem import StudioError

ONE = "sample/s01e01"


@pytest.fixture
def cut(root):
    path = root / "sample/season-01/e01/out/cut.mp4"
    path.parent.mkdir()
    path.write_bytes(b"a finished cut")
    return path


@pytest.fixture
def approve(root, terminal, monkeypatch):
    """Troy at a terminal, approving the cut."""
    monkeypatch.setattr("mstudio.cli.probe", lambda path: type("Info", (), {"seconds": 74.0}))

    def run_(typed: str = ONE) -> int:
        terminal(typed)
        return main(["approve", ONE, "cut"], root)

    return run_


def test_nothing_leaves_without_a_cut_or_an_approval(root, capsys):
    assert main(["export", ONE], root) == 1
    assert "there is no cut" in capsys.readouterr().err


def test_an_unapproved_cut_does_not_leave(root, cut, capsys):
    assert main(["export", ONE], root) == 1
    assert "mstudio approve sample/s01e01 cut" in capsys.readouterr().err
    assert list(cut.parent.iterdir()) == [cut]


def test_the_approved_file_leaves_exactly_as_it_was(root, cut, approve, capsys):
    assert approve() == 0
    assert "74.0 seconds" in capsys.readouterr().out
    assert main(["export", ONE], root) == 0
    assert (cut.parent / "sample-s01e01.mp4").read_bytes() == b"a finished cut"
    assert not list(cut.parent.glob("*.part"))


def test_a_new_cut_needs_a_new_approval(root, cut, approve, capsys):
    approve()
    cut.write_bytes(b"another cut")
    assert main(["export", ONE], root) == 1
    assert "cut.mp4 changed since" in capsys.readouterr().err
    main(["status", ONE], root)
    assert "made again since the one approved" in capsys.readouterr().out
    assert approve() == 0
    assert main(["export", ONE], root) == 0


def test_a_cut_replaced_during_the_copy_does_not_leave(root, cut, approve, monkeypatch, capsys):
    approve()
    monkeypatch.setattr(
        "mstudio.export.shutil.copyfile", lambda _, to: to.write_bytes(b"swapped in")
    )
    assert main(["export", ONE], root) == 1
    assert "changed while it was copied" in capsys.readouterr().err
    assert list(cut.parent.iterdir()) == [cut]


def test_the_wrong_name_or_no_terminal_approves_nothing(root, cut, approve, capsys):
    assert main(["approve", ONE, "cut"], root) == 1
    assert "only in a terminal" in capsys.readouterr().err
    assert approve("yes") == 1
    with pytest.raises(StudioError):
        require_approval(cut_scope(ONE, root))


def test_approving_a_cut_allows_no_spending(root, cut, approve):
    approve()
    saved = json.loads((root / "sample/season-01/e01/approvals.json").read_text())
    assert list(saved) == ["cut"]
    assert "limit_usd" not in saved["cut"]
    with pytest.raises(StudioError, match="no approved plan"):
        require_approval(plan_scope(ONE, root))


def test_a_budget_goes_with_spending_and_not_with_a_cut(root):
    for bad in (["approve", ONE, "plan"], ["approve", ONE, "cut", "--budget", "5"]):
        with pytest.raises(SystemExit):
            main(bad, root)


def test_what_has_no_captions_is_said_when_it_is_approved(root, cut, approve, capsys):
    folder = cut.parent.parent
    data = json.loads((folder / "timeline.json").read_text())
    data["shots"][1]["take"] = 1
    (folder / "timeline.json").write_text(json.dumps(data))
    clip = folder / "takes/E01-S02/1.mp4"
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"clip")
    approve()
    assert "Spoken without captions: E01-S02" in capsys.readouterr().out


def test_a_real_file_can_be_approved(root, cut, terminal):
    try:
        binary("ffprobe")
    except StudioError:
        pytest.skip("needs FFmpeg")
    run("-f", "lavfi", "-i", "color=black:s=64x64:d=1", cut)
    terminal(ONE)
    assert main(["approve", ONE, "cut"], root) == 0
