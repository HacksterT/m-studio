"""Make an episode's voiceover, a file to each line under ## VO.

vo/<shot>.mp3     the line, made here or put there by hand. Any sound file with that name is used
vo/earlier/       readings that --again replaced
picks.json        "vo/<shot>": what was made here, and where media-services keeps it

A file that is there always wins, so a line recorded or made elsewhere only has to be put in
place. vo/ is not in git, and a fresh checkout fetches what was made here back for free.
"""

from collections.abc import Callable
from pathlib import Path

from mstudio.approvals import plan_scope
from mstudio.files import read_picks, write, write_picks
from mstudio.media import Media, MediaError
from mstudio.problem import StudioError
from mstudio.series import (
    SERIES_DIR,
    VOICEOVER,
    episode_dir,
    plan_episode,
    read_cast,
    read_voices,
)
from mstudio.spend import Budget, dollars
from mstudio.timeline import voice_files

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
    """Make each line that has no file, and new readings of the shots in `again`."""
    plan = plan_episode(episode, root)
    folder = episode_dir(episode, root)
    series = episode.split("/")[0]
    lines = voice_files(plan)
    if unknown := [shot for shot in again if shot not in {shot for _, shot, _ in lines}]:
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
        if here and not made and shot in again:
            raise StudioError(f"{here} was put there by hand. Move it away to have one made")
        if here and shot not in again:
            if made and (made["text"], made["voice"]) != (words, voice):
                say(f"{shot}  its words or voice have changed. Make it again with: {more}")
            else:
                say(f"{shot}  {here.name} is here")
            continue
        if made and shot not in again and (made["text"], made["voice"]) == (words, voice):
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
        if what in lost and shot not in again:
            say(f"{shot}  was asked for and its answer lost, so it was not asked for again: {more}")
            continue
        if not voice:
            raise StudioError(
                f'{shot} has voiceover, and voices.json has no "{VOICEOVER}" voice. Name one, or'
                f" put the sound at {folder / name}.wav or .mp3"
            )
        answer = media.synthesize(budget, what, words, voice)
        # Recorded before it is copied, so a stop between the two costs nothing.
        entry = {"run_id": answer.get("run_id"), "url": answer["url"]}
        write_picks(folder, picks | {name: entry | {"voice": voice, "text": words}})
        if here:
            set_aside(here)
        write(folder / f"{name}.mp3", media.download(answer["url"]))
        cost = answer.get("cost_usd")
        say(f"{shot}  made, {'cost not known' if cost is None else dollars(cost)}")


def set_aside(sound: Path) -> None:
    """Move a sound that is being replaced into earlier/, beside it."""
    folder = sound.parent / "earlier"
    folder.mkdir(exist_ok=True)
    n = 1 + sum(1 for _ in folder.glob(f"{sound.stem}.*"))
    sound.rename(folder / f"{sound.stem}.{n}{sound.suffix}")
