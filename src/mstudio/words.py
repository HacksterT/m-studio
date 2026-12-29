"""Changing what a shot says from the page. The script stays the only copy of its words."""

from pathlib import Path

from mstudio.approvals import hashes, plan_scope, read_approval, write_approval
from mstudio.files import write
from mstudio.problem import ParseError, StudioError
from mstudio.script import with_words
from mstudio.series import SERIES_DIR, plan_episode


def save_words(
    episode: str, shot: str, was: str, words: str, keep: bool, root: Path = SERIES_DIR
) -> None:
    """Put a shot's new words in script.md.

    A changed script withdraws the budget's approval. `keep` is Troy approving the same limit
    again in the same press, and does nothing unless the approval held until now.
    """
    plan, scope = plan_episode(episode, root), plan_scope(episode, root)
    now = next((p.shot.prompt for p in plan.shots if p.shot.id == shot), None)
    if now is None:
        raise StudioError(f"{episode} has no shot {shot}")
    if now != was:
        raise StudioError(f"{shot} was changed outside this page. Look at it again")
    approval = read_approval(scope)
    script = scope.files[0]
    try:
        changed = with_words(script.read_text("utf-8"), shot, words)
    except ParseError as e:
        raise StudioError("; ".join(p.message for p in e.problems)) from None
    write(script, changed.encode())
    if keep and approval and approval.holds:
        write_approval(scope, approval.limit_usd, hashes(scope))
