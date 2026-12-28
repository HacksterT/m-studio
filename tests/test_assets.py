import pytest

from mstudio.assets import parse_assets, parse_refs, pictures_for
from mstudio.problem import ParseError

STYLE = "## [STYLE] block\n\nAppend:\n\n> Vertical.\n\n"


def test_the_sample_defines_its_characters_locations_and_props(root):
    assets = parse_assets((root / "sample" / "assets.md").read_text("utf-8"))
    assert assets.tags == {"MARA", "YOUNG-MARA", "JOEL-40", "KITCHEN", "PORCH", "ENVELOPE"}


def test_pictures_carry_their_notes_and_prompts(root):
    assets = parse_assets((root / "sample" / "assets.md").read_text("utf-8"))
    coat = assets.pictures["MARA-full-coat"]
    assert coat.note == "Episode 1"
    assert coat.prompt.startswith("Full-body shot of the same woman in a long green coat.")
    assert assets.pictures["PORCH"].prompt.startswith("A wooden front porch in the rain")


def test_the_style_and_flashback_blocks(root):
    assets = parse_assets((root / "sample" / "assets.md").read_text("utf-8"))
    assert assets.style.startswith("Vertical 9:16 frame.")
    assert assets.flashback.startswith("Flashback treatment:")


def test_a_character_picture_named_in_capitals_is_not_a_tag():
    assets = parse_assets(f"{STYLE}## Cast\n\n### MARA\n\n**MARA-34**\n> A portrait.")
    assert assets.tags == {"MARA"}
    assert "MARA-34" in assets.pictures


@pytest.mark.parametrize(
    ("text", "line", "message"),
    [
        (f"{STYLE}## Places\n\n**PORCH**\n\n**KITCHEN**\n> A kitchen.", 9, "no > prompt"),
        (f"{STYLE}**PORCH**\n> A.\n\n**PORCH**\n> B.", 10, "twice"),
        ("## Places\n\n**PORCH**\n> A porch.", 1, "STYLE"),
    ],
)
def test_assets_that_cannot_be_used_are_errors(text, line, message):
    with pytest.raises(ParseError) as e:
        parse_assets(text)
    [problem] = e.value.problems
    assert problem.line == line
    assert message in problem.message


@pytest.mark.parametrize(
    "text",
    [
        '{\n"MARA": ["MARA-front"]}',
        '{\n"MARA": [{"episodes": [2, 1], "pictures": ["MARA-front"]}]}',
        '{\n"MARA": [{"episodes": [1, 1], "pictures": []}]}',
        '{\n"MARA": [{"episodes": [1, 1], "pictures": "MARA-front"}]}',
        '{\n"MARA": oops}',
    ],
)
def test_a_malformed_refs_file_names_the_line(text):
    with pytest.raises(ParseError) as e:
        parse_refs(text)
    assert [p.line for p in e.value.problems] == [2]


def test_ranges_are_inclusive():
    refs = parse_refs('{"MARA": [{"episodes": [2, 3], "pictures": ["MARA-front"]}]}')
    assert [bool(pictures_for(refs, "MARA", n)) for n in (1, 2, 3, 4)] == [
        False, True, True, False,
    ]  # fmt: skip
