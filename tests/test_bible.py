"""The bible's characters on the page, as they are written."""

import pytest

from mstudio.bible import is_described, read_characters
from mstudio.media import Media
from mstudio.page import show_episode


def people(root, fake, episode: str) -> list[tuple[str, bool]]:
    media: Media = fake.media()
    return [(p["name"], p["here"]) for p in show_episode(episode, media, root)["people"]]


def test_each_character_is_read_as_written(root):
    mara, young, joel = read_characters(root / "sample")
    assert mara == {
        "name": "Mara Lane (lead), 35",
        "about": [
            {
                "label": None,
                "words": "Repairs clocks and answers questions a day late. Kinder than she sounds.",
            },
            {"label": "Look", "words": "35, with short black hair and a gray sweater."},
            {"label": "Voice", "words": "Low and dry."},
        ],
    }
    assert joel["about"][0]["words"] == (
        "Walks in without knocking, and always with rain on his coat."
    )
    assert "envelope" not in str(young) + str(joel)  # the next section is not theirs


def test_those_in_the_episode_come_first(root, fake):
    mara, young, joel = "Mara Lane (lead), 35", "Young Mara, 20", "Joel Reyes, 40"
    assert people(root, fake, "sample/s01e01") == [(mara, True), (young, True), (joel, True)]
    script = root / "sample/season-01/e01/script.md"
    script.write_text(script.read_text().replace("YOUNG-MARA, ", "").replace("YOUNG-MARA", "MARA"))
    assert people(root, fake, "sample/s01e01") == [(mara, True), (joel, True), (young, False)]


@pytest.mark.parametrize(
    ("tag", "name", "same"),
    [
        ("JOEL-40", "Joel Reyes, 40", True),
        ("MARA", "Mara Lane (lead), 35", True),
        ("MARA", "Young Mara, 20", False),
        ("YOUNG-MARA", "Young Mara, 20", True),
        ("MARA", "Marabel", False),
        ("MARA", "", False),
    ],
)
def test_a_heading_is_matched_by_its_first_words(tag, name, same):
    assert is_described(tag, name) is same


def test_a_series_without_one_still_opens(root, fake):
    bible = root / "sample/bible.md"
    bible.write_text("# Notes\n\nNothing yet.\n")
    assert people(root, fake, "sample/s01e01") == []
    bible.unlink()
    assert people(root, fake, "sample/s01e01") == []
