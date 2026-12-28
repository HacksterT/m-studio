"""mstudio check: the sample passes, and each thing it catches names the file and line."""

import shutil

import pytest

from mstudio.cli import main

E01 = "season-01/e01/script.md"
E02 = "season-01/e02/script.md"


def test_the_sample_passes(root, capsys):
    assert main(["check", "sample"], root) == 0
    assert "sample is good: 2 scripts, 12 shots, 60 seconds" in capsys.readouterr().out


def test_the_sample_in_this_repo_passes(capsys):
    assert main(["check", "sample"]) == 0


@pytest.mark.parametrize(
    ("file", "old", "new", "where", "message"),
    [
        (E01, "4s · Refs: MARA, KITCHEN", "4s Refs: MARA, KITCHEN", f"{E01}:28", "does not parse"),
        (E01, "MARA, ENVELOPE", "MARA, LETTER", f"{E01}:31", "LETTER, which assets.md does not"),
        (E01, "**E01-S03**", "**E01-S04**", f"{E01}:28", "E01-S04 is out of order"),
        (E01, "**E01-S01** · 5s", "**E01-S01** · 2s", f"{E01}:22", "outside 3 to 15"),
        (E01, "**E01-S01** · 5s", "**E01-S01** · 16s", f"{E01}:22", "outside 3 to 15"),
        (E01, "**E01-S06**", "**E02-S06**", f"{E01}:37", "is in episode 1's script"),
        (E02, "**E02-S02b**", "**E02-S02**", f"{E02}:21", "E02-S02 is out of order"),
        (E01, "**Jot:** Psalm", "Jot: Psalm", f"{E01}:1", "no **Jot:** line"),
        (E01, "## Script\n", "", f"{E01}:1", "no ## Script section"),
        (E01, "# Episode 1:", "# Episode 3:", f"{E01}:1", "is Episode 3, in the folder e01"),
        (E01, "## VO\n\n- S05", "## VO\n\n- S09", f"{E01}:42", "E01-S09, which is not a shot"),
        (E01, "- S05, handwritten", "- S09, handwritten", f"{E01}:46", "which is not a shot"),
        (
            E01,
            "Close-up on Mara alone at the table, looking down. She says quietly:",
            "Mara:",
            f"{E01}:28",
            "has no prompt",
        ),
        ("refs.json", '"PORCH": [', '"PORCH-2": [', f"{E01}:37", "PORCH, which is missing from"),
        ("refs.json", '"PORCH": [', '"PORCH-2": [', "refs.json:9", "PORCH-2 is not defined"),
        (
            "refs.json",
            '{"episodes": [2, 2]',
            '{"episodes": [3, 3]',
            f"{E02}:18",
            "no pictures of it for episode 2",
        ),
        ("refs.json", '{"episodes": [2, 2]', '{"episodes": [1, 2]', "refs.json:2", "two entries"),
        (
            "refs.json",
            '"MARA-full-coat"]',
            '"MARA-full-hat"]',
            "refs.json:3",
            "picture MARA-full-hat",
        ),
        ("refs.json", '"MARA-34": ', '"MARA-35": ', "refs.json:12", "picture MARA-35 is not"),
        ("refs.json", '    "MARA-34": "MARA-front",\n', "", "refs.json:3", 'MARA-34 is the "same"'),
        (
            "refs.json",
            '"from": {',
            '"from": {"MARA-front": "MARA-34",',
            "refs.json:11",
            "MARA-34 is made from itself",
        ),
        ("refs.json", '"MARA-34": "MARA-front"', '"MARA-34": 3', "refs.json:11", "from is not"),
        (
            "refs.json",
            '"MARA-full-coat"]',
            '"MARA-full-coat", "MARA-full-dress"]',
            "refs.json:2",
            "4 pictures, over 3",
        ),
        ("refs.json", '"PORCH": [', '"PORCH": [,', "refs.json:9", "is not JSON"),
    ],
)
def test_check_names_the_file_and_line(root, edit, capsys, file, old, new, where, message):
    edit(file, old, new)
    assert main(["check", "sample"], root) == 1
    found = capsys.readouterr().err.splitlines()
    assert any(line.startswith(f"series/sample/{where}: ") and message in line for line in found), (
        found
    )


def test_an_episode_has_at_least_five_shots_and_a_verse(root, capsys):
    path = root / "sample" / E01
    text = path.read_text("utf-8")
    cut = text[: text.index("**E01-S05**")]
    path.write_text(cut, "utf-8")
    assert main(["check", "sample"], root) == 1
    err = capsys.readouterr().err
    assert "4 shots, and an episode has at least five" in err
    assert "no verse card" in err


def test_a_gap_in_the_episodes_is_found(root, capsys):
    shutil.rmtree(root / "sample" / "season-01" / "e01")
    assert main(["check", "sample"], root) == 1
    assert "series/sample/season-01: episodes are not e01" in capsys.readouterr().err


@pytest.mark.parametrize("file", ["assets.md", "refs.json"])
def test_a_missing_file_is_named(root, capsys, file):
    (root / "sample" / file).unlink()
    assert main(["check", "sample"], root) == 1
    assert capsys.readouterr().err == f"series/sample/{file}: is missing\n"


def test_an_unknown_series_is_named(root, capsys):
    assert main(["check", "nothing"], root) == 1
    assert "no series called nothing" in capsys.readouterr().err
