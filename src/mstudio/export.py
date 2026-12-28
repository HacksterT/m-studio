"""Gate 2: the finished file leaves only if Troy approved that exact cut."""

import hashlib
import shutil
from pathlib import Path

from mstudio.approvals import cut_scope, require_approval
from mstudio.problem import StudioError
from mstudio.series import SERIES_DIR


def export(episode: str, root: Path = SERIES_DIR) -> Path:
    """Copy the approved cut to out/<series>-<episode>.mp4."""
    scope = cut_scope(episode, root)
    cut = scope.files[0]
    if not cut.is_file():
        raise StudioError(f"there is no cut of {episode}. Make it with: mstudio cut {episode}")
    approval = require_approval(scope)
    out = cut.with_name(f"{episode.replace('/', '-')}.mp4")
    draft = out.with_name(f"{out.name}.part")
    shutil.copyfile(cut, draft)
    # The copy itself is what was approved, even if the cut was made again meanwhile.
    if hashlib.sha256(draft.read_bytes()).hexdigest() != approval.files[cut.name]:
        draft.unlink()
        raise StudioError(f"the cut of {episode} changed while it was copied, so nothing left")
    draft.replace(out)
    return out
