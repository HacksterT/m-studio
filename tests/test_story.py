"""An episode read as a story, and the season it belongs to."""

from mstudio.approvals import hashes, plan_scope, write_approval
from mstudio.page import show_episode
from mstudio.story import is_settled, read_season, settle

ONE, TWO = "sample/s01e01", "sample/s01e02"
SCRIPT = "season-01/e01/script.md"


def told(root, fake) -> dict:
    return show_episode(ONE, fake.media(), root)["story"]


def test_a_season_is_read_in_order(root, edit):
    settle(TWO, root)
    season = read_season(ONE, root)
    assert [(e["name"], e["number"], e["settled"]) for e in season] == [
        (ONE, 1, False),
        (TWO, 2, True),
    ]
    assert season[0]["hook"] == "she hides a letter a moment too late."
    edit(SCRIPT, " · **Hook:** she hides a letter a moment too late.", "")
    assert read_season(ONE, root)[0]["hook"] is None


def test_one_that_cannot_be_read_does_not_close_the_others(root, fake):
    (root / "sample/season-01/e02/script.md").write_text("nothing")
    assert read_season(ONE, root) == []
    assert show_episode(ONE, fake.media(), root)["title"] == "The Envelope"


def test_an_episode_with_a_budget_was_settled_before(root):
    scope = plan_scope(ONE, root)
    assert not is_settled(ONE, root)
    write_approval(scope, 5, hashes(scope))
    assert is_settled(ONE, root)


def test_the_story_and_the_scenes_say_the_same(root, fake):
    story = told(root, fake)
    assert story["text"].startswith("Night. Mara hides an envelope")
    assert story["jot"] == "Psalm 46:10"
    assert (story["untold"], story["unwritten"]) == ([], [])


def test_a_line_only_one_of_them_has_is_said(root, fake, edit):
    edit(SCRIPT, "> **MARA:** He kept it.", "> **MARA:** *(to herself)* He never sent it.")
    edit(SCRIPT, '- S05: "I should have mailed it."', '- S05: "[sigh] I should have... mailed it!"')
    story = told(root, fake)
    assert story["untold"] == [["MARA", "*(to herself)* He never sent it."]]
    assert story["unwritten"] == [["MARA", "He kept it."]]


def test_a_line_split_between_two_scenes_is_still_told(root, fake, edit):
    edit(SCRIPT, "> **MARA:** He kept it.\n", "> **MARA:** Couldn\u2019t sleep. He kept it.\n")
    assert told(root, fake)["untold"] == []


def test_words_on_the_screen_are_shown_with_their_scene(root, fake, edit):
    note = "- S05, handwritten in blue: *I should have mailed it. (J.)*"
    edit(SCRIPT, note, f"{note}\n- S04, two notes:\n  - *One.*\n  - *Two.*")
    assert told(root, fake)["on_screen"] == [
        {"shot": "E01-S05", "words": "I should have mailed it. (J.)"},
        {"shot": "E01-S04", "words": "two notes:\n  - One.\n  - Two."},
    ]
