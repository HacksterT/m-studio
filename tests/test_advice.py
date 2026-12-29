"""Warnings about a shot's words. They cost nothing, and stop nothing."""

from dataclasses import replace

import pytest

from mstudio.advice import cautions
from mstudio.cli import main
from mstudio.page import show_episode
from mstudio.series import plan_episode

NAME = "sample/s01e01"


@pytest.fixture
def shot(root):
    return next(p.shot for p in plan_episode(NAME, root).shots if p.shot.id == "E01-S03")


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ("Joel walks away. Mara folds the towel.", "“walks away” does not say where"),
        ("Joel hurries out, and the door slams.", "“hurries out” does not say where"),
        ("Joel walks away toward the stairs.", None),
        ("Joel walks off a porch into the rain.", None),
        ("Mara goes back to the table.", None),
        ("Mara looks back. She turns away.", None),  # she goes nowhere
        ('Mara says: "He walks away."', None),  # said, not done
        ("Mara finds a note in the drawer.", "“note” may be drawn with made-up writing"),
        ("A laptop screen lights the kitchen.", "“screen” may be drawn"),
        ("Mara finds a note in the drawer, out of focus.", None),
        ("Mara unfolds a blank letter.", None),
        ("Joel waits behind the screen door. Rain beads on the screen.", None),
        ("Mara sits down. *(Overlay the note in the edit.)*", None),
    ],
)
def test_words_that_often_go_wrong(shot, words, said):
    found = cautions(replace(shot, prompt=words))
    assert (len(found) == 1 and said in found[0]) if said else found == []


def test_more_words_than_the_shot_has_time_for(shot):
    long = replace(shot, prompt=f'Mara says: "{"word " * 13}" and then: "{"word " * 2}"', seconds=5)
    (found,) = cautions(long)
    assert "15 spoken words need about 5 seconds, and the shot is 5" in found
    assert cautions(replace(long, seconds=6)) == []


def test_they_are_shown_before_paying_and_stop_nothing(root, fake, edit, capsys):
    edit("season-01/e01/script.md", "alone at the table, looking down.", "as she walks away.")
    shown = {s["id"]: s for s in show_episode(NAME, fake.media(), root)["shots"]}
    assert "does not say where" in shown["E01-S03"]["cautions"][0]
    assert not any("say where" in p for p in shown["E01-S03"]["problems"])
    assert shown["E01-S01"]["cautions"] == []
    main(["shoot", NAME, "--dry-run"], root, fake.media())
    assert "Worth a look  “walks away”" in capsys.readouterr().out
