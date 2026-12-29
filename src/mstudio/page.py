"""What the studio page shows: one episode, step by step, read fresh from its files.

Reads only. The page has no state of its own, so it and the command line can be mixed freely.
"""

import hashlib
import math
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from mstudio.advice import cautions
from mstudio.approvals import Scope, cut_scope, hashes, plan_scope, read_approval, refs_scope
from mstudio.bible import is_described, read_characters
from mstudio.captions import without_captions
from mstudio.ffmpeg import probe
from mstudio.files import read_picks
from mstudio.heard import read_heard
from mstudio.media import Media, MediaError, Prices, estimate_plan
from mstudio.problem import StudioError
from mstudio.prompt import write_still
from mstudio.refs import TAKES, Gallery, needed, prompt_for
from mstudio.series import (
    SERIES_DIR,
    VOICEOVER,
    Cast,
    Plan,
    check_series,
    episode_dir,
    plan_episode,
    read_cast,
    read_voices,
)
from mstudio.shoot import Ready, Shoot, prepare
from mstudio.spend import Budget
from mstudio.starts import (
    STILLS,
    end_of,
    last_of,
    lasts,
    same_place,
    shot_before,
    still_base,
    still_words,
    stills,
)
from mstudio.story import is_settled, read_season, tell
from mstudio.suggest import suggested
from mstudio.timeline import FILE as TIMELINE
from mstudio.timeline import voice_files
from mstudio.vo import find_sound, heard_file

STEPS = (
    ("story", "Story"),
    ("cast", "Cast"),
    ("plan", "Plan and budget"),
    ("scenes", "Scenes"),
    ("cut", "Cut"),
    ("release", "Release"),
)
ROOM = 1.3  # a suggested limit, over the estimate, to leave something for a second try


def list_series(root: Path = SERIES_DIR) -> list[dict]:
    """Every series and its episodes. One that has problems is listed with them."""
    found = []
    for folder in sorted(p for p in root.iterdir() if (p / "season-01").is_dir()):
        try:
            episodes = [
                {"name": f"{folder.name}/s{f.parent.name[-2:]}{f.name}", "title": e.title}
                for f, e in check_series(folder.name, root).items()
            ]
            found.append({"name": folder.name, "episodes": episodes, "problem": None})
        except StudioError as e:
            found.append({"name": folder.name, "episodes": [], "problem": str(e)})
    return found


def show_episode(name: str, media: Media, root: Path = SERIES_DIR) -> dict:
    """Everything the page needs for one episode."""
    plan, folder = plan_episode(name, root), episode_dir(name, root)
    series = name.split("/")[0]
    cast = read_cast(series, root)
    try:
        prices, off = media.prices(), None
    except MediaError as e:  # everything but paying still works
        prices, off = None, str(e)

    pictures = _cast(series, plan.episode.number, cast, prices, root)
    voices = read_voices(series, cast, root)
    shots = _shots(name, cast, voices, prices, root)
    cut = _cut(name, folder, voices, prices, root)
    speak = dict.fromkeys(tag for shot in shots for tag, _ in shot["lines"])
    if any(v["url"] is None for v in cut["voiceover"]):
        speak[VOICEOVER] = None
    voiceless = [tag for tag in speak if tag not in voices]
    to_make = [p["price"] for p in pictures if p["state"] in ("ready", "waiting")]
    whole = estimate_plan(plan, prices).total if prices else None
    gates = {
        "refs": _gate(refs_scope(series, root), sum(to_make) if prices else None),
        "plan": _gate(plan_scope(name, root), whole),
        "cut": _gate(cut_scope(name, root), None),
    }
    done = {
        "story": is_settled(name, root),
        "cast": all(p["state"] == "chosen" for p in pictures) and not voiceless,
        "plan": gates["plan"]["state"] == "approved",
        "scenes": all(s["chosen"] for s in shots),
        "cut": cut["video"] is not None,
        "release": cut["released"] is not None,
    }
    now = next((key for key, _ in STEPS if not done[key]), "release")
    return {
        "name": name,
        "series": series,
        "title": plan.episode.title,
        "number": plan.episode.number,
        "seconds": plan.episode.seconds,
        "media_off": off,
        "steps": [
            {"key": k, "label": label, "done": done[k], "now": k == now} for k, label in STEPS
        ],
        "gates": gates,
        "season": read_season(name, root),
        "story": tell(plan.episode, [line for shot in shots for line in shot["lines"]])
        | {"script": (folder / "script.md").read_text("utf-8")},
        "people": _people(root / series, plan, cast),
        "cast": pictures,
        "voiceless": voiceless,
        "shots": shots,
        "cut": cut,
        "takes_each": TAKES,
    }


def _people(series: Path, plan: Plan, cast: Cast) -> list[dict]:
    """The bible's characters, with those in this episode first."""
    here = {tag for p in plan.shots for tag in p.shot.refs} & cast.characters
    found = [
        person | {"here": any(is_described(tag, person["name"]) for tag in here)}
        for person in read_characters(series)
    ]
    return sorted(found, key=lambda person: not person["here"])


def _gate(scope: Scope, estimate: float | None) -> dict:
    """One approval: whether it holds, and the hashes of what is on screen to be approved."""
    approval = read_approval(scope)
    state = "none" if approval is None else "approved" if approval.holds else "withdrawn"
    # A cut's hash is worked out once for each version of the file. It is large.
    files = {p.name: _print(p) for p in scope.files} if scope.gate == "cut" else hashes(scope)
    spent = Budget(scope).spent() if scope.spends else 0.0
    ahead = None if estimate is None else spent + estimate
    if scope.gate == "plan" and estimate is not None:
        ahead = max(estimate, spent)  # its estimate is for the whole episode, made or not
    return {
        "state": state,
        "limit": approval.limit_usd if approval else None,
        "approved_at": approval.approved_at if approval else None,
        "changed": list(approval.changed) if approval else [],
        "spent": spent,
        "estimate": estimate,
        "suggested": None if ahead is None else max(1, math.ceil(ahead * ROOM)),
        "files": files,
    }


def _cast(series: str, episode: int, cast: Cast, prices: Prices | None, root: Path) -> list[dict]:
    gallery, picks = Gallery(root / series), Gallery(root / series).picks()
    found = []
    for name in needed(series, episode, cast, root):
        source = cast.refs.sources.get(name)
        takes = [t for t in gallery.takes(name) if t.picture]
        chosen = gallery.chosen(name)
        if chosen:
            state = "chosen"
        elif takes:
            state = "choose"
        elif source and not gallery.chosen(source):
            state = "waiting"
        else:
            state = "ready"
        found.append(
            {
                "name": name,
                "label": label_of(name, cast.assets.pictures[name].character),
                "state": state,
                "source": source,
                "words": cast.assets.pictures[name].prompt,
                "sent": prompt_for(name, cast.assets, source),
                "chosen": picks.get(name, {}).get("take") if chosen else None,
                "picture": file_url(chosen, root) if chosen else None,
                "takes": [{"number": t.number, "url": file_url(t.picture, root)} for t in takes],
                "price": prices.images(TAKES, 1 if source else 0) if prices else 0,
            }
        )
    return found


VIEWS = {"front": "front portrait", "34": "three-quarter view", "full": "full length"}


def label_of(name: str, character: str | None) -> str:
    """A picture's name for reading: JOEL-40-front is "Joel, 40: front portrait"."""
    if not character or not name.startswith(f"{character}-"):
        return name.replace("-", " ").capitalize()
    view, *rest = name.removeprefix(f"{character}-").split("-")
    more = f" ({' '.join(rest)})" if rest else ""
    return f"{spell(character)}: {VIEWS.get(view, view)}{more}"


def spell(tag: str) -> str:
    """A tag for reading: JOEL-40 is "Joel, 40"."""
    who = [w if w.isdigit() else w.capitalize() for w in tag.split("-")]
    age = f", {who.pop()}" if who[-1].isdigit() and len(who) > 1 else ""
    return f"{' '.join(who)}{age}"


def _shots(
    name: str, cast: Cast, voices: dict[str, str], prices: Prices | None, root: Path
) -> list[dict]:
    run = prepare(name, root=root)
    picks, work = run.reel.picks(), run.work()
    heard = read_heard(run.reel.folder)
    found = []
    for shot in run.shots:
        takes = [
            {
                "number": t.number,
                "url": file_url(t.clip, root) if t.clip else None,
                "status": t.note.get("status"),
                "error": t.note.get("error"),
                "old": shot.is_old(t.note),
                "heard": heard.get(shot.id, {}).get(str(t.number)),
            }
            for t in run.reel.takes(shot.id)
        ]
        chosen = picks.get(shot.id, {}).get("take")
        spoke = next(
            (t.note.get("voices") or {} for t in run.reel.takes(shot.id) if t.number == chosen), {}
        )
        before = [tag for tag, voice in spoke.items() if voices.get(tag, voice) != voice]
        remarks = [
            f"Take {chosen} was rendered with an earlier voice for {tag}. A new take has this one"
            for tag in before
        ]
        # One that waits for the shot before it is not part of what can be rendered now.
        idle = chosen or (shot.start and shot.start.waits)
        found.append(
            {
                "id": shot.id,
                "start": _start(run, shot, cast, prices, root),
                "seconds": shot.seconds,
                "words": shot.plan.shot.prompt,
                "cautions": cautions(shot.plan.shot),
                "suggested": suggested(run.reel.folder, shot.plan.shot),
                "audio": shot.plan.shot.audio,
                "who": [spell(t) for t in shot.plan.shot.refs if t in cast.characters],
                "place": [spell(t) for t in shot.plan.shot.refs if t in cast.assets.places],
                "lines": [list(line) for line in shot.prompt.lines] if shot.prompt else [],
                "readings": _readings(
                    root / run.plan.name.split("/")[0], shot, voices, prices, root
                ),
                "sent": shot.prompt.text if shot.prompt else None,
                "pictures": list(shot.pictures),
                "missing": run.missing([shot]),
                "problems": list(shot.problems),
                "remarks": [*work[shot.id].remarks, *remarks],
                "planned": shot.plan.takes,
                "to_render": 0 if idle else len(work[shot.id].new) + len(work[shot.id].resume),
                "to_pay": 0 if idle else len(work[shot.id].new),
                "price": run.price(shot, prices) if prices else 0,
                "takes": takes,
                "chosen": chosen,
            }
        )
    return found


def _readings(
    series: Path, shot: Ready, voices: dict[str, str], prices: Prices | None, root: Path
) -> list[dict]:
    """Each spoken line as the play-through has it, in the character's voice if it was read."""
    found = []
    for tag, line in shot.prompt.lines if shot.prompt else ():
        sound = heard_file(series, voices.get(tag, ""), line)
        made = sound.is_file()
        found.append(
            {
                "who": tag,
                "words": line,
                "url": file_url(sound, root) if made else None,
                "seconds": length_of(sound) if made else None,
                "price": prices.narration(line) if prices else 0,
            }
        )
    return found


def _start(run: Shoot, shot: Ready, cast: Cast, prices: Prices | None, root: Path) -> dict:
    """What the shot opens on, and what a new still of it would be made from."""
    folder, start, words = run.reel.folder, shot.start, shot.plan.shot
    base = still_base(run.plan, words, cast.assets, folder)
    _, names = write_still(words, cast.assets, cast.refs, framed=base is not None)
    made_from = [label_of(n, cast.assets.pictures[n].character) for n in names]
    sources = len(names) + (base is not None)
    return {
        "kind": start.kind if start else "fresh",
        "url": file_url(start.picture, root) if start and start.picture else None,
        "waits": start.waits if start else None,
        "last": last_of(folder, run.plan, shot.id),
        "ends": [
            {
                "shot": end,
                "url": file_url(found.picture, root) if found.picture else None,
                "waits": found.waits,
            }
            for end in lasts(folder, run.plan, words, cast.assets)
            for found in [end_of(folder, end)]
        ],
        "before": shot_before(run.plan, shot.id),
        "same_place": same_place(run.plan, words, cast.assets),
        "stills": [
            {"number": s.number, "url": file_url(s.picture, root)}
            for s in stills(folder, shot.id)
            if s.picture
        ],
        "still": int(start.name.split()[1]) if start and start.kind == "still" else None,
        "still_from": [*([f"a frame of {base[0]}"] if base else []), *made_from],
        "still_words": still_words(folder, words),
        "still_price": prices.images(STILLS, sources) if prices else 0,
    }


def _cut(
    name: str, folder: Path, voices: dict[str, str], prices: Prices | None, root: Path
) -> dict:
    plan, audio = plan_episode(name, root), folder.parent.parent / "audio"
    problem, waiting = None, []
    timeline = folder / TIMELINE
    if timeline.is_file():
        try:
            waiting = without_captions(name, root)
        except StudioError as e:
            problem = str(e)
    voiceover, picks = [], read_picks(folder)
    for file, shot, words in voice_files(plan):
        sound, made = find_sound(folder, file), picks.get(file)
        voiceover.append(
            {
                "file": file,
                "shot": shot,
                "words": words,
                "url": file_url(sound, root) if sound else None,
                "seconds": length_of(sound) if sound else None,
                "price": prices.narration(words) if prices else 0,
                "old": made is not None
                and (made["text"], made["voice"]) != (words, voices.get(VOICEOVER)),
            }
        )
    music = [
        {"name": n, "url": file_url(sound, root) if (sound := find_sound(audio, n)) else None}
        for n in ("theme", "sting")
    ]
    out = folder / "out"
    video, released = out / "cut.mp4", out / f"{name.replace('/', '-')}.mp4"
    approval = read_approval(cut_scope(name, root))
    made = video.is_file()
    sent = made and approval and approval.holds and released.is_file()
    return {
        "timeline": timeline.is_file(),
        "problem": problem,
        "waiting": waiting,
        "voiceover": voiceover,
        "letter_price": prices.narration("a") if prices else 0,
        "music": music,
        "video": file_url(video, root) if made else None,
        "made_at": video.stat().st_mtime if made else None,
        "length": length_of(video) if made else None,
        "old": made
        and any(
            p.is_file() and p.stat().st_mtime > video.stat().st_mtime
            for p in (
                *(timeline, folder / "captions.json", folder / "picks.json"),
                *(audio.parent / "lettering.json", audio.parent / "logo.png"),
                *(find_sound(folder, file) or folder for file, _, _ in voice_files(plan)),
                *(find_sound(audio, n) or audio for n in ("theme", "sting")),
            )
        ),
        "released": str(released) if sent and _print(released) == _print(video) else None,
    }


def file_url(path: Path, root: Path) -> str:
    """Where the page finds a file. Its time is in the address, so a new one is never missed."""
    return f"/files/{quote(path.relative_to(root).as_posix())}?v={path.stat().st_mtime_ns}"


def _print(path: Path) -> str:
    return (
        _hash(path, path.stat().st_mtime_ns, path.stat().st_size) if path.is_file() else "missing"
    )


@lru_cache(maxsize=32)
def _hash(path: Path, *_version: int) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def length_of(path: Path) -> float | None:
    """A clip's or sound's length in seconds, if it can be read."""
    return _length(path, path.stat().st_mtime_ns)


@lru_cache(maxsize=256)
def _length(path: Path, _version: int) -> float | None:
    try:
        return probe(path).seconds
    except StudioError:
        return None
