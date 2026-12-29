"""Changing a shot's words from the page."""

import pytest

from mstudio.approvals import hashes, plan_scope, read_approval, write_approval
from mstudio.problem import StudioError
from mstudio.series import plan_episode
from mstudio.words import add_line, save_line, save_script, save_story, save_words

ONE, SHOT = "sample/s01e01", "E01-S04"
NEW = "Close-up on Mara's hands as she tears the envelope open and lets it fall."


@pytest.fixture
def script(root):
    return root / "sample/season-01/e01/script.md"


@pytest.fixture
def scope(root):
    return plan_scope(ONE, root)


def words(root, shot: str = SHOT) -> str:
    return next(p.shot.prompt for p in plan_episode(ONE, root).shots if p.shot.id == shot)


def test_only_those_words_change(root, script):
    before, was = script.read_text(), words(root)
    save_words(ONE, SHOT, was, f"  {NEW[:20]}\n\n{NEW[20:]}\n", False, root)  # as typed
    assert words(root) == " ".join(f"{NEW[:20]} {NEW[20:]}".split())
    save_words(ONE, SHOT, words(root), was, False, root)
    assert script.read_text() == before


def test_the_same_limit_is_approved_again_only_if_asked(root, scope):
    write_approval(scope, 30, hashes(scope))
    save_words(ONE, SHOT, words(root), NEW, True, root)
    assert read_approval(scope).holds
    assert read_approval(scope).limit_usd == 30
    save_words(ONE, SHOT, NEW, f"{NEW} She sits.", False, root)
    assert not read_approval(scope).holds


def test_an_approval_that_no_longer_held_is_not_brought_back(root, scope, script):
    write_approval(scope, 30, hashes(scope))
    script.write_text(script.read_text() + "\n")
    save_words(ONE, SHOT, words(root), NEW, True, root)
    assert not read_approval(scope).holds


def test_no_approval_is_made_up(root, scope):
    save_words(ONE, SHOT, words(root), NEW, True, root)
    assert read_approval(scope) is None


@pytest.mark.parametrize(
    ("typed", "why"),
    [
        ("", "has no prompt"),
        ("Too short.", "has no prompt, or a very short one"),
        ("**E01-S09** · 5s · Refs: MARA · Audio: rain and wind, no dialogue", "would not read as"),
        ("## VO and then a good many more words than forty of them", "unknown section"),
    ],
)
def test_words_that_would_break_the_script_are_refused(root, script, scope, typed, why):
    write_approval(scope, 30, hashes(scope))
    before = script.read_text()
    with pytest.raises(StudioError, match=why):
        save_words(ONE, SHOT, words(root), typed, True, root)
    assert script.read_text() == before
    assert read_approval(scope).holds


def test_an_edit_made_elsewhere_is_not_written_over(root, script):
    before = script.read_text()
    with pytest.raises(StudioError, match="changed outside this page"):
        save_words(ONE, SHOT, "what it said before", NEW, False, root)
    with pytest.raises(StudioError, match="has no shot E01-S99"):
        save_words(ONE, "E01-S99", "", NEW, False, root)
    assert script.read_text() == before


LINE = "I should have mailed it."
DIRECTED = "[sigh] I should have <soft>mailed it.</soft>"


def test_a_voiceover_line_is_changed_and_nothing_else(root, script, scope):
    write_approval(scope, 30, hashes(scope))
    before = script.read_text()
    save_line(ONE, "E01-S05", LINE, f" {DIRECTED}\n", True, root)
    assert script.read_text() == before.replace(f'- S05: "{LINE}"', f'- S05: "{DIRECTED}"')
    assert read_approval(scope).holds
    save_line(ONE, "E01-S05", DIRECTED, LINE, False, root)
    assert script.read_text() == before


@pytest.mark.parametrize(
    ("shot", "was", "typed", "why"),
    [
        ("E01-S05", LINE, "", "would not read as E01-S05's voiceover"),
        ("E01-S05", LINE, "[sigh]", "would not read as E01-S05's voiceover"),
        ("E01-S05", "what it said before", "New words.", "changed outside this page"),
        ("E01-S04", LINE, "New words.", "changed outside this page"),
    ],
)
def test_a_voiceover_line_that_cannot_be_saved_is_left(root, script, scope, shot, was, typed, why):
    write_approval(scope, 30, hashes(scope))
    before = script.read_text()
    with pytest.raises(StudioError, match=why):
        save_line(ONE, shot, was, typed, True, root)
    assert script.read_text() == before
    assert read_approval(scope).holds


def story(root) -> str:
    return plan_episode(ONE, root).episode.story


def test_the_story_is_changed_and_nothing_else(root, script, scope):
    write_approval(scope, 30, hashes(scope))
    before, was = script.read_text(), story(root)
    told = "Night. Mara burns the letter.\n\n> **MARA:** He kept it."
    save_story(ONE, was, f"\n{told}  \n\n", True, root)
    assert story(root) == told
    assert script.read_text() == before.replace(was, told)
    assert read_approval(scope).holds
    save_story(ONE, told, was, False, root)
    assert script.read_text() == before


@pytest.mark.parametrize(
    ("typed", "why"),
    [
        (" \n", "would be empty"),
        ('She leaves.\n\n## VO\n\n- S05: "More."', "another part of the script"),
        ("She leaves.\n\n## Later", "unknown section"),
    ],
)
def test_a_story_that_would_break_the_script_is_refused(root, script, typed, why):
    before = script.read_text()
    with pytest.raises(StudioError, match=why):
        save_story(ONE, story(root), typed, False, root)
    with pytest.raises(StudioError, match="changed outside this page"):
        save_story(ONE, "what it said before", "New words.", False, root)
    assert script.read_text() == before


def test_the_whole_script_is_checked_before_it_is_saved(root, script, scope):
    write_approval(scope, 30, hashes(scope))
    before = script.read_text()
    for old, new, why in (
        ("Refs: MARA, KITCHEN", "Refs: MARA, CELLAR", "CELLAR, which assets.md does not define"),
        ("# Episode 1:", "# Episode 2:", "in the folder e01"),
        ("- S05:", "- S25:", "which is not a shot here"),
    ):
        with pytest.raises(StudioError, match=why):
            save_script(ONE, before, before.replace(old, new), True, root)
    with pytest.raises(StudioError, match="changed outside this page"):
        save_script(ONE, "what it said before", before, True, root)
    assert script.read_text() == before
    assert read_approval(scope).holds
    longer = before.replace("**E01-S01** · 5s", "**E01-S01** · 8s")
    save_script(ONE, before, longer.replace("\n", "\r\n"), True, root)
    assert script.read_text() == longer
    assert read_approval(scope).holds


@pytest.mark.parametrize(
    ("shot", "before", "after"),
    [
        ("E01-S02", '\n- S05: "I should', '\n- S02: "New."\n- S05: "I should'),
        ("E01-S05", 'mailed it."\n\n## Over', 'mailed it."\n- S05: "New."\n\n## Over'),
        ("E01-S06", 'mailed it."\n\n## Over', 'mailed it."\n- S06: "New."\n\n## Over'),
    ],
)
def test_a_new_line_goes_in_the_order_of_the_scenes(root, script, scope, shot, before, after):
    write_approval(scope, 30, hashes(scope))
    was = script.read_text()
    assert was.count(before) == 1
    add_line(ONE, shot, " New.\n", True, root)
    assert script.read_text() == was.replace(before, after)
    assert read_approval(scope).holds


def test_a_new_line_never_renames_the_ones_a_scene_has(root, script):
    lines = '- S05: "One."\n- S06: "Six."\n- S05: "Two."'
    script.write_text(script.read_text().replace(f'- S05: "{LINE}"', lines))
    add_line(ONE, "E01-S05", "Three.", False, root)
    said = [(v.shot, v.text) for v in plan_episode(ONE, root).episode.voiceover]
    assert [text for shot, text in said if shot == "E01-S05"] == ["One.", "Two.", "Three."]


@pytest.mark.parametrize("empty", ["## VO\n\n", ""])
def test_a_script_with_no_voiceover_gets_its_first_line(root, script, empty):
    whole = f'## VO\n\n- S05: "{LINE}"\n\n'
    was = script.read_text()
    assert was.count(whole) == 1
    script.write_text(was.replace(whole, empty))
    add_line(ONE, "E01-S05", LINE, False, root)
    assert script.read_text() == was
