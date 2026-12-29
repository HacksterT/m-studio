"""How each shot of an episode opens: fresh, on a still, or on the last frame of an earlier shot.

starts.json                        which, by shot. One not named there is built fresh from its
                                   portraits and place
takes/stills/<shot>/<n>.json       what still n was made from, written as soon as it is paid for
takes/stills/<shot>/<n>.png        still n
takes/frames/<shot>-<n>.png        the last frame of a take, taken out the first time it is wanted
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from mstudio.approvals import plan_scope, require_approval
from mstudio.assets import Assets
from mstudio.ffmpeg import run
from mstudio.files import read_picks, write, write_json
from mstudio.media import Media, MediaError, picture_suffix
from mstudio.problem import StudioError
from mstudio.prompt import write_still
from mstudio.refs import SUFFIXES, Gallery
from mstudio.script import Shot
from mstudio.series import SERIES_DIR, Plan, episode_dir, plan_episode, read_cast
from mstudio.spend import Budget, dollars

FILE = "starts.json"
STILLS = 2  # made at a time

Say = Callable[[str], None]


@dataclass(frozen=True)
class Start:
    """The frame a shot opens on."""

    kind: str  # "still" or "last"
    name: str  # as a take's note records it: "E01-S02 take 1"
    picture: Path | None
    waits: str | None = None  # why there is no picture yet


@dataclass(frozen=True)
class Still:
    number: int
    note: Path  # its .json
    picture: Path | None  # None if it is paid for and not copied here yet


def start_of(folder: Path, plan: Plan, shot: str) -> Start | None:
    """What a shot opens on, or None if it is built fresh."""
    how = read_starts(folder).get(shot)
    if how is None:
        return None
    if how.get("from") == "still":
        number = how.get("still")
        found = next((s.picture for s in stills(folder, shot) if s.number == number), None)
        waits = None if found else f"still {number} is not on this Mac"
        return Start("still", f"still {number}", found, waits)
    before = how.get("of") or shot_before(plan, shot)
    if before not in _earlier(plan, shot):
        return Start("last", f"{before}", None, f"{before} does not come before it any more")
    return end_of(folder, before)


def end_of(folder: Path, shot: str) -> Start:
    """How a shot ends, for another to open on: the last frame of its chosen take."""
    take = read_picks(folder).get(shot, {}).get("take")
    if not take:
        return Start("last", shot, None, f"{shot} has no take chosen yet")
    try:
        frame = last_frame(folder, shot, take)
        waits = None if frame else f"{shot} take {take} is not on this Mac"
    except StudioError:  # one bad clip must not close the page
        frame, waits = None, f"{shot} take {take} cannot be read"
    return Start("last", f"{shot} take {take}", frame, waits)


def same_place(plan: Plan, shot: Shot, assets: Assets) -> bool | None:
    """Whether a shot stays where the one before it was. None if either names no place."""
    before = next((p.shot for p in plan.shots if p.shot.id == shot_before(plan, shot.id)), None)
    if before is None or _flashback(before) != _flashback(shot):
        return False
    here, there = set(shot.refs) & assets.places, set(before.refs) & assets.places
    return bool(here & there) if here and there else None


def shot_before(plan: Plan, shot: str) -> str | None:
    return next(iter(_earlier(plan, shot)[-1:]), None)


def last_of(folder: Path, plan: Plan, shot: str) -> str | None:
    """The shot whose last frame this one opens on, if it opens on one."""
    how = read_starts(folder).get(shot, {})
    return (how.get("of") or shot_before(plan, shot)) if how.get("from") == "last" else None


def lasts(folder: Path, plan: Plan, shot: Shot, assets: Assets) -> list[str]:
    """The shots whose last frame is offered: the one before, and the nearest in the same place.

    They differ when something else was cut in between, as a flashback is.
    """
    base = still_base(plan, shot, assets, folder)
    found = [shot_before(plan, shot.id), base and base[0], last_of(folder, plan, shot.id)]
    return [id for id in dict.fromkeys(found) if id]


def _earlier(plan: Plan, shot: str) -> list[str]:
    ids = [p.shot.id for p in plan.shots]
    return ids[: ids.index(shot)]


def last_frame(folder: Path, shot: str, take: int) -> Path | None:
    """The last frame of a take, or None if the take is not here."""
    clip = folder / "takes" / shot / f"{take}.mp4"
    if not clip.is_file():
        return None
    frame = folder / "takes" / "frames" / f"{shot}-{take}.png"
    if not frame.is_file() or frame.stat().st_mtime < clip.stat().st_mtime:
        frame.parent.mkdir(parents=True, exist_ok=True)
        # Each frame of the last second is written over the one before. V leaves out a cover.
        colour = "scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=rgb24"
        draft = frame.with_name(f"{frame.stem}.part.png")
        run("-sseof", "-1", "-i", clip, "-map", "0:V:0", "-vf", colour, "-update", "1", draft)
        draft.replace(frame)
    return frame


def stills(folder: Path, shot: str) -> list[Still]:
    here = folder / "takes" / "stills" / shot
    notes = sorted(here.glob("*.json"), key=lambda p: int(p.stem))
    return [
        Still(
            int(p.stem),
            p,
            next((f for s in SUFFIXES if (f := p.with_suffix(s)).is_file()), None),
        )
        for p in notes
    ]


def choose_start(
    episode: str,
    shot: str,
    how: str,
    still: int | None = None,
    root: Path = SERIES_DIR,
    of: str | None = None,
) -> None:
    """Record how a shot opens: "fresh", "still" and which, or "last" and of which shot.

    Without `of` it is the shot before, whichever that comes to be.
    """
    plan, folder = _open(episode, shot, root)
    starts = read_starts(folder)
    if how == "fresh":
        starts.pop(shot, None)
    elif how == "last":
        before = shot_before(plan, shot)
        if not before:
            raise StudioError(f"{shot} is the first shot, so there is none before it")
        if of and of not in _earlier(plan, shot):
            raise StudioError(f"{of} does not come before {shot}")
        starts[shot] = {"from": "last"} | ({"of": of} if of and of != before else {})
    else:
        if not any(s.number == still and s.picture for s in stills(folder, shot)):
            raise StudioError(f"{shot} has no still {still}")
        starts[shot] = {"from": "still", "still": still}
    write_json(folder / FILE, dict(sorted(starts.items())))


def still_base(plan: Plan, shot: Shot, assets: Assets, folder: Path) -> tuple[str, int] | None:
    """The take whose last frame a still is built on: the nearest earlier one in the same place."""
    picks, found = read_picks(folder), None
    here = set(shot.refs) & assets.places
    for p in plan.shots:
        if p.shot.id == shot.id:
            break
        same = here & set(p.shot.refs) and _flashback(p.shot) == _flashback(shot)
        take = picks.get(p.shot.id, {}).get("take")
        if same and take and (folder / "takes" / p.shot.id / f"{take}.mp4").is_file():
            found = (p.shot.id, take)
    return found


def still_words(folder: Path, shot: Shot) -> str:
    """What the last stills of a shot were told to show, or the shot's own words."""
    for still in reversed(stills(folder, shot.id)):
        if words := json.loads(still.note.read_text("utf-8")).get("words"):
            return words
    return shot.prompt


def make_stills(
    episode: str,
    shot: str,
    media: Media,
    say: Say,
    root: Path = SERIES_DIR,
    words: str | None = None,
) -> None:
    """Pay for two opening stills of a shot, or fetch any already paid for and not here.

    `words` say what they show. Without them they are told the whole shot.
    """
    if words is not None and not words.strip():
        raise StudioError("say what the still shows")
    plan, folder = _open(episode, shot, root)
    if _collect(folder, shot, media):
        say(f"{shot}  stills fetched, no charge")
        return
    cast = read_cast(episode.split("/")[0], root)
    gallery, budget = Gallery(folder.parent.parent), Budget(plan_scope(episode, root))
    require_approval(budget.scope)  # before the uploads, though those are free
    written = next(p.shot for p in plan.shots if p.shot.id == shot)
    base = still_base(plan, written, cast.assets, folder)
    if words == written.prompt:
        words = None  # left as it was, so nothing was said about the still itself
    prompt, names = write_still(written, cast.assets, cast.refs, base is not None, words)
    if missing := [name for name in names if not gallery.chosen(name)]:
        raise StudioError(f"not chosen yet, so nothing was sent: {', '.join(missing)}")
    sources = [last_frame(folder, *base)] if base else []
    sources += [gallery.chosen(name) for name in names]
    answer = media.generate_images(
        budget, f"still {shot}", prompt, STILLS, [media.upload_picture(p) for p in sources]
    )
    first = max([0, *(s.number for s in stills(folder, shot))]) + 1
    for n, image in enumerate(answer["images"], start=first):
        note = {
            "run_id": answer.get("run_id"),
            "url": image["url"],
            "prompt": prompt,
            "words": words,
            "from": [*([f"{base[0]} take {base[1]}"] if base else []), *names],
        }
        write_json(folder / "takes" / "stills" / shot / f"{n}.json", note)
    _collect(folder, shot, media)
    cost = answer.get("cost_usd")
    price = "cost not known" if cost is None else dollars(cost)
    say(f"{shot}  {len(answer['images'])} stills, {price}")


def read_starts(folder: Path) -> dict[str, dict]:
    path = folder / FILE
    try:
        return json.loads(path.read_text("utf-8")) if path.is_file() else {}
    except ValueError:
        raise StudioError(f"{path} is damaged. Restore it from the series' own repo") from None


def _collect(folder: Path, shot: str, media: Media) -> bool:
    """Copy any still that is paid for and not here. Returns whether there was one."""
    fetched = False
    for still in stills(folder, shot):
        if still.picture:
            continue
        try:
            data = media.download(json.loads(still.note.read_text("utf-8"))["url"])
        except MediaError as e:
            if e.status != 404:
                raise
            continue  # gone there too
        write(still.note.with_suffix(picture_suffix(data)), data)
        fetched = True
    return fetched


def _flashback(shot: Shot) -> bool:
    return shot.prompt.startswith("Flashback")


def _open(episode: str, shot: str, root: Path) -> tuple[Plan, Path]:
    plan = plan_episode(episode, root)
    known = [p.shot.id for p in plan.shots]
    if shot not in known:
        raise StudioError(f"{episode} has no shot {shot}. It has: {', '.join(known)}")
    return plan, episode_dir(episode, root)
