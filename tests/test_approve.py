import json

import pytest

from mstudio.approvals import NotApproved, plan_scope, read_approval, refs_scope, require_approval
from mstudio.cli import main

PLAN = ["approve", "sample/s01e01", "plan", "--budget", "30"]
REFS = ["approve", "sample", "refs", "--budget", "6"]


def test_approving_a_plan_shows_it_and_records_the_limit(root, capsys, fake, terminal):
    terminal("sample/s01e01")
    assert main(PLAN, root, fake.media()) == 0
    out = capsys.readouterr().out
    assert "E01-S02" in out
    assert "Total      $10.32" in out
    saved = json.loads((root / "sample/season-01/e01/approvals.json").read_text())["plan"]
    assert saved["limit_usd"] == 30
    assert set(saved["files"]) == {"script.md", "assets.md", "refs.json"}
    assert require_approval(plan_scope("sample/s01e01", root)).limit_usd == 30


def test_the_cast_has_its_own_approval(root, capsys, fake, terminal):
    terminal("sample")
    assert main(REFS, root, fake.media()) == 0
    assert "10 cast pictures, 4 takes of each\nAbout $3.40" in capsys.readouterr().out
    assert require_approval(refs_scope("sample", root)).limit_usd == 6
    assert read_approval(plan_scope("sample/s01e01", root)) is None


@pytest.mark.parametrize("command", [PLAN, REFS])
def test_approve_refuses_outside_a_terminal(root, capsys, fake, monkeypatch, command):
    monkeypatch.setattr("builtins.input", lambda prompt: pytest.fail("it asked"))
    assert main(command, root, fake.media()) == 1
    assert "only in a terminal" in capsys.readouterr().err
    assert not list(root.rglob("approvals.json"))


@pytest.mark.parametrize("typed", ["", "yes", "sample/s01e02"])
def test_the_wrong_name_approves_nothing(root, capsys, fake, terminal, typed):
    terminal(typed)
    assert main(PLAN, root, fake.media()) == 1
    assert "Not approved." in capsys.readouterr().err
    assert not list(root.rglob("approvals.json"))


@pytest.mark.parametrize("limit", ["0", "-5", "nan", "inf"])
def test_a_limit_that_limits_nothing_is_refused(root, capsys, fake, terminal, limit):
    terminal("sample")
    assert main(["approve", "sample", "refs", f"--budget={limit}"], root, fake.media()) == 1
    assert "above zero" in capsys.readouterr().err
    assert not list(root.rglob("approvals.json"))


def test_approve_needs_prices(root, capsys, fake, terminal):
    terminal("sample/s01e01")
    fake.off = True
    assert main(PLAN, root, fake.media()) == 1
    assert "media-services-start.sh" in capsys.readouterr().err
    assert not list(root.rglob("approvals.json"))


def test_approve_says_when_the_estimate_does_not_fit(root, capsys, fake, terminal):
    terminal("sample/s01e01")
    assert main([*PLAN[:-1], "5"], root, fake.media()) == 0
    assert "does not fit" in capsys.readouterr().out


@pytest.mark.parametrize("file", ["season-01/e01/script.md", "assets.md", "refs.json"])
def test_a_change_withdraws_the_approval_and_names_the_file(root, fake, terminal, file):
    terminal("sample/s01e01")
    main(PLAN, root, fake.media())
    path = root / "sample" / file
    path.write_text(path.read_text("utf-8") + "\n", "utf-8")
    with pytest.raises(NotApproved, match=f"withdrawn: {path.name} changed"):
        require_approval(plan_scope("sample/s01e01", root))


def test_an_edit_made_while_the_plan_is_on_screen_withdraws_it(root, fake, terminal, monkeypatch):
    terminal("")
    script = root / "sample/season-01/e01/script.md"

    def edit_then_type(prompt):
        script.write_text(script.read_text("utf-8") + "\n", "utf-8")
        return "sample/s01e01"

    monkeypatch.setattr("builtins.input", edit_then_type)
    main(PLAN, root, fake.media())
    with pytest.raises(NotApproved, match="script.md changed"):
        require_approval(plan_scope("sample/s01e01", root))


def test_status_before_and_after(root, capsys, fake, terminal):
    main(["status", "sample/s01e01"], root, fake.media())
    assert "plan not approved. Troy approves it with: mstudio approve" in capsys.readouterr().out
    terminal("sample/s01e01")
    main(PLAN, root, fake.media())
    capsys.readouterr()
    main(["status", "sample/s01e01"], root, fake.media())
    out = capsys.readouterr().out
    assert "up to $30.00" in out
    assert "Spent  $0.00" in out
    assert "Left   $30.00" in out


def test_plan_prices_the_shots_and_the_pictures_apart(root, capsys, fake):
    assert main(["plan", "sample/s01e01"], root, fake.media()) == 0
    out = capsys.readouterr().out
    assert "E01-S02   6s  3 takes   $2.52  dialogue" in out
    assert out.endswith(
        "Cost of every planned take at 720p\n"
        "  Shots      $9.80\n"
        "  Pictures   $0.52\n"
        "  Voiceover  $0.0004\n"
        "  Total      $10.32\n"
    )
    assert fake.paid == []
