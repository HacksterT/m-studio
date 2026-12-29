"""Wordings left for Troy on the page. Only a press there changes the script."""

import json

import pytest
from fastapi.testclient import TestClient

from mstudio.approvals import hashes, plan_scope, read_approval, write_approval
from mstudio.cli import main
from mstudio.problem import StudioError
from mstudio.server import create_app
from mstudio.suggest import suggest

NAME = "sample/s01e01"
ONE = f"/api/episode/{NAME}"
BETTER = 'Close-up on Mara alone at the table, her eyes on it. She says quietly: "He kept it."'


@pytest.fixture
def web(root, fake, tmp_path) -> TestClient:
    app = create_app(root, fake.media, ui=tmp_path / "none")
    return TestClient(app, base_url="http://127.0.0.1", headers={"x-mstudio": "page"})


def shot(web, id: str = "E01-S03") -> dict:
    return next(s for s in web.get(ONE).json()["shots"] if s["id"] == id)


def test_a_suggestion_changes_nothing_until_it_is_used(web, root):
    scope = plan_scope(NAME, root)
    write_approval(scope, 5, hashes(scope))
    script = scope.files[0].read_text()
    before = shot(web)
    assert main(["suggest", NAME, "E01-S03", BETTER, "--why", "It says where she looks"], root) == 0
    assert shot(web)["suggested"]["shot"] == {"words": BETTER, "why": "It says where she looks"}
    assert scope.files[0].read_text() == script
    assert read_approval(scope).holds

    use = {"name": "E01-S03", "was": before["words"], "words": BETTER, "keep": True}
    assert web.post(f"{ONE}/words", json=use).status_code == 200
    assert shot(web)["words"] == BETTER
    assert shot(web)["suggested"]["shot"] is None
    assert read_approval(scope).holds


def test_one_for_words_that_changed_since_is_not_shown(web, root, edit):
    suggest(NAME, "E01-S03", "shot", BETTER, "why", root)
    edit("season-01/e01/script.md", "alone at the table, looking down", "alone at the window")
    assert shot(web)["suggested"]["shot"] is None


def test_one_can_be_dismissed(web, root):
    suggest(NAME, "E01-S03", "shot", BETTER, "why", root)
    suggest(NAME, "E01-S03", "still", "Mara sits at the table.", "one moment", root)
    web.post(f"{ONE}/dismiss", json={"name": "E01-S03", "kind": "shot"})
    assert shot(web)["suggested"] == {
        "shot": None,
        "still": {"words": "Mara sits at the table.", "why": "one moment"},
    }


def test_one_for_a_still_goes_once_stills_were_made_from_other_words(web, root):
    suggest(NAME, "E01-S03", "still", "Mara sits at the table.", "one moment", root)
    made = root / "sample/season-01/e01/takes/stills/E01-S03/1.json"
    made.parent.mkdir(parents=True)
    made.write_text(json.dumps({"url": "/x", "words": "Mara stands."}))
    assert shot(web)["suggested"]["still"] is None


@pytest.mark.parametrize(
    ("id", "words", "why", "said"),
    [
        ("E01-S99", "x", "y", "no shot"),
        ("E01-S03", "  ", "y", "needs its words"),
        ("E01-S03", "x", " ", "and why"),
        ("E01-S01", 'Mara stands at the counter and says: "Hello."', "y", "does not say dialogue"),
        (
            "E01-S03",
            "Close-up on Mara alone at the table, looking down at it.",
            "y",
            "no quoted words",
        ),
    ],
)
def test_one_that_could_not_be_used_is_refused(root, id, words, why, said):
    with pytest.raises(StudioError, match=said):
        suggest(NAME, id, "shot", words, why, root)
    assert not (root / "sample/season-01/e01/suggestions.json").exists()


def test_what_it_says_already_is_not_a_suggestion(web, root):
    with pytest.raises(StudioError, match="already"):
        suggest(NAME, "E01-S03", "shot", shot(web)["words"], "why", root)
