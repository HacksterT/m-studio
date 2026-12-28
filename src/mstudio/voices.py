"""Hear voices say an episode's own lines, and choose one for each character.

voices.json                       the choice, by character, and "voiceover"
audio/voices/<voice>-<line>.mp3   what has been heard. Not in git, and never made twice

An audition is paid for from the cast's approved limit, like the pictures.
"""

import hashlib
from pathlib import Path

from mstudio.approvals import refs_scope
from mstudio.files import write, write_json
from mstudio.media import Media, MediaError
from mstudio.page import file_url
from mstudio.problem import ParseError, StudioError
from mstudio.prompt import write_prompt
from mstudio.series import (
    SERIES_DIR,
    VOICEOVER,
    plan_episode,
    read_cast,
    read_voices,
    series_dir,
)
from mstudio.spend import Budget


def parts(episode: str, root: Path = SERIES_DIR) -> dict[str, str]:
    """Who speaks in an episode, each with the longest line they have, which says the most."""
    plan, cast = plan_episode(episode, root), read_cast(episode.split("/")[0], root)
    lines = [(VOICEOVER, v.text) for v in plan.episode.voiceover]
    for p in plan.shots:
        try:
            lines += write_prompt(p.shot, cast.assets, cast.refs).lines
        except ParseError:  # the shot itself says what is wrong
            continue
    found: dict[str, str] = {}
    for tag, line in lines:
        found[tag] = max(found.get(tag, ""), line, key=len)
    return dict(sorted(found.items(), key=lambda part: part[0] == VOICEOVER))


def open_voices(episode: str, media: Media, root: Path = SERIES_DIR) -> dict:
    """Each part with its voice and what has been heard, and the voices there are."""
    series = episode.split("/")[0]
    chosen = read_voices(series, read_cast(series, root), root)
    try:
        known, prices = media.voices(), media.prices()
    except MediaError:  # what was heard and chosen still shows
        known, prices = [], None
    voices = [{"id": v["voice_id"], **{k: v.get(k) for k in ("name", "gender")}} for v in known]
    own = {v["voice_id"] for v in known if v.get("custom")}
    shown = []
    for tag, line in parts(episode, root).items():
        heard = {}
        for voice in {v["id"] for v in voices} | {chosen.get(tag, "")} - {""}:
            sound = _heard(series, voice, line, root)
            if sound.is_file():
                heard[voice] = file_url(sound, root)
        shown.append(
            {
                "name": tag,
                "line": line,
                "voice": chosen.get(tag),
                "heard": heard,
                "price": prices.narration(line) if prices else 0,
                "voices": [v["id"] for v in voices if tag == VOICEOVER or v["id"] not in own],
            }
        )
    return {"parts": shown, "voices": voices}


def audition(episode: str, tag: str, voice: str, media: Media, root: Path = SERIES_DIR) -> Path:
    """This voice saying this part's line. One that was made before is only found again."""
    line = _part(episode, tag, root)
    series = episode.split("/")[0]
    sound = _heard(series, voice, line, root)
    if not sound.is_file():
        _check(voice, tag, media)
        budget = Budget(refs_scope(series, root))
        answer = media.synthesize(budget, f"voice {voice} for {tag}", line, voice)
        write(sound, media.download(answer["url"]))
    return sound


def choose_voice(episode: str, tag: str, voice: str, media: Media, root: Path = SERIES_DIR) -> None:
    """Give a part its voice, in voices.json."""
    _part(episode, tag, root)
    _check(voice, tag, media)
    series = episode.split("/")[0]
    chosen = read_voices(series, read_cast(series, root), root)
    write_json(series_dir(series, root) / "voices.json", chosen | {tag: voice})


def _part(episode: str, tag: str, root: Path) -> str:
    found = parts(episode, root)
    if tag not in found:
        raise StudioError(f"{tag} does not speak in {episode}")
    return found[tag]


def _check(voice: str, tag: str, media: Media) -> None:
    found = next((v for v in media.voices() if v["voice_id"] == voice), None)
    if not found:
        raise StudioError(f"media-services has no voice called {voice}")
    if found.get("custom") and tag != VOICEOVER:
        raise StudioError(
            f"{found['name']} is a custom voice, and clips can only be made with the built-in"
            " ones. It can read the voiceover"
        )


def _heard(series: str, voice: str, line: str, root: Path) -> Path:
    said = hashlib.sha256(line.encode()).hexdigest()[:8]
    return series_dir(series, root) / "audio" / "voices" / f"{voice}-{said}.mp3"
