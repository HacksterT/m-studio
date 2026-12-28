import pytest

from mstudio.cli import main
from mstudio.series import plan_episode

EPISODE_1 = """\
sample/s01e01  Episode 1: The Envelope
6 shots, 30 seconds. 14 takes, 70 seconds to render.

Shots
  E01-S01   5s  2 takes
            MARA-front, MARA-34, MARA-full-coat, KITCHEN
  E01-S02   6s  3 takes  dialogue
            MARA-front, MARA-34, MARA-full-coat, JOEL-40-front, JOEL-40-full, KITCHEN
  E01-S03   4s  3 takes  dialogue
            MARA-front, MARA-34, MARA-full-coat, KITCHEN
  E01-S04   5s  2 takes
            MARA-front, MARA-34, MARA-full-coat, ENVELOPE
  E01-S05   4s  2 takes
            ENVELOPE
  E01-S06   6s  2 takes
            YOUNG-MARA-front, PORCH

Voiceover
  E01-S05   "I should have mailed it."

Overlays
  E01-S05   I should have mailed it. (J.)  [handwritten in blue]
"""

EPISODE_2 = """\
sample/s01e02  Episode 2: The Ticket
6 shots, 30 seconds. 14 takes, 71 seconds to render.

Shots
  E02-S01   5s  2 takes
            JOEL-40-front, JOEL-40-full, PORCH
  E02-S02   6s  3 takes  dialogue
            MARA-front, MARA-34, MARA-full-dress, JOEL-40-front, JOEL-40-full, PORCH
  E02-S02b  5s  3 takes  dialogue
            JOEL-40-front, JOEL-40-full
  E02-S03   4s  2 takes
            ENVELOPE
  E02-S04   5s  2 takes
            MARA-front, MARA-34, MARA-full-dress, PORCH
  E02-S05   5s  2 takes
            MARA-front, MARA-34, MARA-full-dress, JOEL-40-front, JOEL-40-full, PORCH

Overlays
  E02-S03   Mill Road → Harbor: 2 seats, "window"  [printed]

Overlays that need a person
  line 36: S04 (optional, if the clip runs long): lay the ticket's text over her face as a \
floating card.
"""


@pytest.mark.parametrize(
    ("name", "expected"), [("sample/s01e01", EPISODE_1), ("sample/s01e02", EPISODE_2)]
)
def test_the_plan_as_printed_without_prices(root, capsys, fake, name, expected):
    fake.off = True
    assert main(["plan", name], root, fake.media()) == 0
    out, err = capsys.readouterr()
    assert out == expected
    assert "media-services is not running" in err
    assert "media-services-start.sh" in err


def test_the_last_shot_of_episode_1_has_no_dialogue(root):
    last = plan_episode("sample/s01e01", root).shots[-1]
    assert (last.shot.id, last.shot.has_dialogue, last.takes) == ("E01-S06", False, 2)


def test_verses_and_the_end_card_are_read(root):
    one = plan_episode("sample/s01e01", root).episode
    assert [(v.text, v.reference) for v in one.verses] == [
        ("Be still, and know that I am God.", "Psalm 46:10 (KJV)")
    ]
    assert one.end_card is None
    two = plan_episode("sample/s01e02", root).episode
    assert [v.reference for v in two.verses] == ["Proverbs 17:17 (KJV)", "Psalm 46:10 (KJV)"]
    assert two.end_card == "*The end of the sample.*"


def test_an_episode_with_a_problem_is_not_planned(root, edit, capsys):
    edit("season-01/e01/script.md", "**E01-S01** · 5s", "**E01-S01** · 50s")
    assert main(["plan", "sample/s01e01"], root) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "outside 3 to 15" in err


@pytest.mark.parametrize("name", ["sample", "sample/e01", "sample/s01e09", "../sample/s01e01"])
def test_a_wrong_episode_name_is_refused(root, capsys, name):
    assert main(["plan", name], root) == 1
    assert capsys.readouterr().err
