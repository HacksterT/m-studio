"""What is really said in each take, heard on this Mac and compared with the words it was sent.

heard.json     by shot and take: its lines, how any differ, and when the speech starts and stops

It hears words and sees nothing. A take can say its lines and still show the wrong thing, so it
never chooses one. It is kept with the episode, beside picks.json, to count how often it agrees.
"""

import json
from collections.abc import Callable
from pathlib import Path

from mstudio import captions
from mstudio.advice import SAID
from mstudio.files import write_json
from mstudio.problem import StudioError
from mstudio.series import SERIES_DIR, episode_dir, plan_episode
from mstudio.shoot import Reel

FILE = "heard.json"

Say = Callable[[str], None]


def hear_takes(episode: str, say: Say, root: Path = SERIES_DIR) -> None:
    """Hear every take that was not heard yet."""
    folder = episode_dir(episode, root)
    reel, heard = Reel(folder), read_heard(folder)
    for p in plan_episode(episode, root).shots:
        for take in reel.takes(p.shot.id):
            done = heard.setdefault(p.shot.id, {})
            if not take.clip or str(take.number) in done or not take.note.get("prompt"):
                continue
            entry = done[str(take.number)] = _compare(take.note["prompt"], take.clip)
            write_json(folder / FILE, {id: takes for id, takes in heard.items() if takes})
            say(f"{p.shot.id} take {take.number}  {in_words(entry)}")


def hear_new(episode: str, say: Say, root: Path = SERIES_DIR) -> None:
    """Hear what was just rendered. Whatever goes wrong here, the clips are paid for and fine."""
    try:
        hear_takes(episode, say, root)
    except Exception as e:
        say(f"The words were not checked: {e}")


def _compare(prompt: str, clip: Path) -> dict:
    """The words it was sent, which may not be the script's any more, against those heard."""
    lines, words = tuple(SAID.findall(prompt)), captions.hear(clip)
    if lines:
        differs = captions.time_lines(lines, words)[1]
    else:
        differs = [("", " ".join(w.text for w in words))] if words else []
    return {
        "lines": list(lines),
        "differs": [list(d) for d in differs],
        "from": round(words[0].start, 1) if words else None,
        "to": round(words[-1].end, 1) if words else None,
    }


def in_words(entry: dict) -> str:
    if not entry["differs"]:
        return "says its words" if entry["lines"] else "no one speaks, as written"
    return "; ".join(_difference(*d) for d in entry["differs"])


def _difference(line: str, heard: str) -> str:
    if not line:
        return f'heard "{heard}", and no one should speak'
    return f'"{line}" was not heard' if heard == "nothing" else f'heard "{heard}" for "{line}"'


def agreement(episode: str, root: Path = SERIES_DIR) -> str:
    """How the takes chosen, and those passed over, did in the check."""
    folder = episode_dir(episode, root)
    picks, right = Reel(folder).picks(), {True: [], False: []}
    for shot, takes in read_heard(folder).items():
        if chosen := picks.get(shot, {}).get("take"):
            for number, entry in takes.items():
                right[int(number) == chosen].append(not entry["differs"])
    kept, passed = right[True], right[False]
    return (
        f"Right in {sum(kept)} of the {len(kept)} takes chosen,"
        f" and wrong in {len(passed) - sum(passed)} of the {len(passed)} passed over"
    )


def read_heard(folder: Path) -> dict[str, dict]:
    path = folder / FILE
    try:
        return json.loads(path.read_text("utf-8")) if path.is_file() else {}
    except ValueError:
        raise StudioError(f"{path} is damaged. Delete it, and the takes are heard again") from None
