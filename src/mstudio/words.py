"""Changing the script from the page: a shot's words, a voiceover line, the story, or all of it.

The script stays the only copy of them.
"""

from collections.abc import Callable
from pathlib import Path

from mstudio.approvals import hashes, plan_scope, read_approval, write_approval
from mstudio.files import write
from mstudio.problem import ParseError, StudioError
from mstudio.script import with_line, with_new_line, with_story, with_words
from mstudio.series import SERIES_DIR, check_script, plan_episode


def save_words(
    episode: str, shot: str, was: str, words: str, keep: bool, root: Path = SERIES_DIR
) -> None:
    """Put a shot's new words in script.md.

    A changed script withdraws the budget's approval. `keep` is Troy approving the same limit
    again in the same press, and does nothing unless the approval held until now.
    """
    plan = plan_episode(episode, root)
    now = next((p.shot.prompt for p in plan.shots if p.shot.id == shot), None)
    if now is None:
        raise StudioError(f"{episode} has no shot {shot}")
    if now != was:
        raise StudioError(f"{shot} was changed outside this page. Look at it again")
    _save(episode, lambda text: with_words(text, shot, words), keep, root)


def save_line(
    episode: str, shot: str, was: str, words: str, keep: bool, root: Path = SERIES_DIR
) -> None:
    """Put a voiceover line's new words in script.md. `keep` is as for a shot's."""
    lines = plan_episode(episode, root).episode.voiceover
    if (shot, was) not in {(v.shot, v.text) for v in lines}:
        raise StudioError(f"{shot}'s voiceover was changed outside this page. Look at it again")
    _save(episode, lambda text: with_line(text, shot, was, words), keep, root)


def add_line(episode: str, shot: str, words: str, keep: bool, root: Path = SERIES_DIR) -> None:
    """Put one more line of voiceover on a shot in script.md. `keep` is as for a shot's words."""
    _save(episode, lambda text: with_new_line(text, shot, words), keep, root)


def try_line(episode: str, shot: str, words: str, root: Path = SERIES_DIR) -> None:
    """Refuse what `add_line` would, and change nothing."""
    if shot not in {p.shot.id for p in plan_episode(episode, root).shots}:
        raise StudioError(f"{episode} has no shot {shot}")
    script = plan_scope(episode, root).files[0]
    _changed(script, lambda text: with_new_line(text, shot, words))


def save_story(episode: str, was: str, words: str, keep: bool, root: Path = SERIES_DIR) -> None:
    """Put a new telling of the story in script.md. The shots are not changed by it."""
    if plan_episode(episode, root).episode.story != was:
        raise StudioError("the story was changed outside this page. Look at it again")
    _save(episode, lambda text: with_story(text, words), keep, root)


def save_script(episode: str, was: str, words: str, keep: bool, root: Path = SERIES_DIR) -> None:
    """Replace all of script.md, if what replaces it would pass every check."""
    words = words.replace("\r\n", "\n").rstrip() + "\n"

    def change(text: str) -> str:
        if text != was:
            raise StudioError("the script was changed outside this page. Look at it again")
        check_script(episode, words, root)
        return words

    _save(episode, change, keep, root)


def _save(episode: str, change: Callable[[str], str], keep: bool, root: Path) -> None:
    scope = plan_scope(episode, root)
    approval, script = read_approval(scope), scope.files[0]
    write(script, _changed(script, change).encode())
    if keep and approval and approval.holds:
        write_approval(scope, approval.limit_usd, hashes(scope))


def _changed(script: Path, change: Callable[[str], str]) -> str:
    try:
        return change(script.read_text("utf-8"))
    except ParseError as e:
        raise StudioError("; ".join(p.message for p in e.problems)) from None
