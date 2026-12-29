"""Make an episode's voiceover, a file to each line under ## VO, and rough readings of the rest.

vo/<shot>.mp3     the line, made here or put there by hand. Any sound file with that name is used
vo/earlier/       readings that --again replaced
picks.json        "vo/<shot>": what was made here, and where media-services keeps it

audio/voices/<voice>-<line>.mp3, in the series' folder, is a voice saying a line: an audition, or
a storyboard's reading of what is spoken in a shot. It never reaches a cut.

A file that is there always wins, so a line recorded or made elsewhere only has to be put in
place. vo/ is not in git, and a fresh checkout fetches what was made here back for free.
"""

import hashlib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from mstudio.approvals import plan_scope
from mstudio.files import read_picks, write, write_picks
from mstudio.lettering import read_design
from mstudio.media import Media, MediaError
from mstudio.problem import ParseError, StudioError
from mstudio.prompt import write_prompt
from mstudio.series import (
    SERIES_DIR,
    VOICEOVER,
    episode_dir,
    plan_episode,
    read_cast,
    read_voices,
    series_dir,
)
from mstudio.spend import Budget, dollars
from mstudio.timeline import FILE, Voice, make_timeline, read_timeline, render, voice_files
from mstudio.words import add_line, try_line

SOUNDS = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".aif", ".aiff", ".ogg")

Say = Callable[[str], None]


def find_sound(folder: Path, name: str) -> Path | None:
    """The sound file of this name, whose extension can be left out."""
    path = folder / name
    if path.suffix.lower() in SOUNDS:
        return path if path.is_file() else None
    found = [p for s in SOUNDS if (p := path.with_name(path.name + s)).is_file()]
    if len(found) > 1:
        names = " and ".join(p.name for p in found)
        raise StudioError(f"{path.parent} has both {names}. Keep the one to use")
    return found[0] if found else None


def make_voiceover(
    episode: str,
    media: Media,
    say: Say,
    again: tuple[str, ...] = (),
    root: Path = SERIES_DIR,
) -> None:
    """Make each line that has no file, and new readings of those in `again`, each a shot for all
    of its lines, or one line's file."""
    plan = plan_episode(episode, root)
    folder = episode_dir(episode, root)
    series = episode.split("/")[0]
    lines = voice_files(plan)
    if unknown := [shot for shot in again if shot not in {n for f, s, _ in lines for n in (f, s)}]:
        raise StudioError(f"{episode} has no voiceover on {', '.join(unknown)}")
    if not lines:
        say(f"{episode} has no voiceover")
        return
    voice = read_voices(series, read_cast(series, root), root).get(VOICEOVER)
    budget = Budget(plan_scope(episode, root))
    # Sent, and never known to have ended: it may be paid for.
    lost = {e.what for e in budget.entries() if not e.settled}

    for name, shot, words in lines:
        picks = read_picks(folder)
        made, here = picks.get(name), find_sound(folder, name)
        what, more = f"voiceover {name}", f"mstudio vo {episode} --again {shot}"
        anew = shot in again or name in again
        if here and not made and anew:
            raise StudioError(f"{here} was put there by hand. Move it away to have one made")
        if here and not anew:
            if made and (made["text"], made["voice"]) != (words, voice):
                say(f"{shot}  its words or voice have changed. Make it again with: {more}")
            else:
                say(f"{shot}  {here.name} is here")
            continue
        if made and not anew and (made["text"], made["voice"]) == (words, voice):
            try:
                write(folder / f"{name}.mp3", media.download(made["url"]))
            except MediaError as e:
                if e.status != 404:
                    raise
                raise StudioError(
                    f"{shot}'s voiceover is gone here and in media-services. Make it again"
                    f" with: {more}"
                ) from None
            say(f"{shot}  fetched back, no charge")
            continue
        if what in lost and not anew:
            say(f"{shot}  was asked for and its answer lost, so it was not asked for again: {more}")
            continue
        if not voice:
            raise StudioError(
                f'{shot} has voiceover, and voices.json has no "{VOICEOVER}" voice. Name one, or'
                f" put the sound at {folder / name}.wav or .mp3"
            )
        _read_line(folder, name, shot, words, voice, budget, media, say)


def _read_line(
    folder: Path,
    name: str,
    shot: str,
    words: str,
    voice: str,
    budget: Budget,
    media: Media,
    say: Say,
) -> None:
    answer = media.synthesize(budget, f"voiceover {name}", words, voice)
    # Recorded before it is copied, so a stop between the two costs nothing.
    entry = {"run_id": answer.get("run_id"), "url": answer["url"]}
    write_picks(folder, read_picks(folder) | {name: entry | {"voice": voice, "text": words}})
    if here := find_sound(folder, name):
        set_aside(here)
    write(folder / f"{name}.mp3", media.download(answer["url"]))
    cost = answer.get("cost_usd")
    say(f"{shot}  made, {'cost not known' if cost is None else dollars(cost)}")


def add_voiceover(
    episode: str,
    shot: str,
    at: float,
    words: str,
    keep: bool,
    media: Media,
    say: Say,
    root: Path = SERIES_DIR,
) -> None:
    """Read a new line, then put it in the script and in the cut, `at` seconds into its shot.

    It is read first, so a line that could not be is in neither. `keep` is as in words.py.
    """
    words = " ".join(words.split())
    try_line(episode, shot, words, root)
    plan, folder = plan_episode(episode, root), episode_dir(episode, root)
    series = folder.parent.parent
    path = folder / FILE
    if path.is_file():
        timeline = read_timeline(path)
    else:
        timeline = make_timeline(plan, read_picks(folder), read_design(series))
    if shot not in {s.id for s in timeline.shots}:
        raise StudioError(f"{shot} is left out of the cut. Put it back first")
    voice = read_voices(series.name, read_cast(series.name, root), root).get(VOICEOVER)
    if not voice:
        raise StudioError("nobody is chosen to read voiceover yet. Choose a voice in Cast")
    n = 1 + sum(v.shot == shot for v in plan.episode.voiceover)
    name = f"vo/{shot}{f'-{n}' if n > 1 else ''}"
    _read_line(folder, name, shot, words, voice, Budget(plan_scope(episode, root)), media, say)
    add_line(episode, shot, words, keep, root)
    shots = (
        replace(s, vo=(*(v for v in s.vo if v.file != name), Voice(name, round(at, 2))))
        if s.id == shot
        else s
        for s in timeline.shots
    )
    write(path, render(replace(timeline, shots=tuple(shots))).encode())


def heard_file(series: Path, voice: str, line: str) -> Path:
    """Where a voice saying a line is kept, made or not."""
    said = hashlib.sha256(line.encode()).hexdigest()[:8]
    return series / "audio" / "voices" / f"{voice}-{said}.mp3"


def read_lines(episode: str, media: Media, say: Say, root: Path = SERIES_DIR) -> None:
    """Have each line spoken in a shot read by its character's voice, for the storyboard.

    One that was heard before, in an audition too, is not made again.
    """
    plan, series = plan_episode(episode, root), episode.split("/")[0]
    cast, folder = read_cast(series, root), series_dir(series, root)
    voices, budget = read_voices(series, cast, root), Budget(plan_scope(episode, root))
    for p in plan.shots:
        try:
            lines = write_prompt(p.shot, cast.assets, cast.refs).lines
        except ParseError:  # the shot itself says what is wrong
            continue
        for tag, line in lines:
            if tag not in voices:
                raise StudioError(f"{tag} speaks in {p.shot.id} and has no voice yet")
            sound = heard_file(folder, voices[tag], line)
            if sound.is_file():
                continue
            answer = media.synthesize(budget, f"reading {p.shot.id}", line, voices[tag])
            write(sound, media.download(answer["url"]))
            say(f"{p.shot.id}  {tag} read")


def set_aside(sound: Path) -> None:
    """Move a sound that is being replaced into earlier/, beside it."""
    folder = sound.parent / "earlier"
    folder.mkdir(exist_ok=True)
    n = 1 + sum(1 for _ in folder.glob(f"{sound.stem}.*"))
    sound.rename(folder / f"{sound.stem}.{n}{sound.suffix}")
