"""Run FFmpeg, and ask what is in a file."""

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from mstudio.problem import StudioError

# Homebrew's plain build cannot draw text, so its full one is looked for first.
FULL = Path("/opt/homebrew/opt/ffmpeg-full/bin")


@dataclass(frozen=True)
class Info:
    """What a file holds. A cover picture is not its video."""

    seconds: float  # of the video if there is one, and of the sound if not
    video: dict | None  # ffprobe's own words
    audio: dict | None


@cache
def binary(name: str) -> str:
    """ffmpeg or ffprobe: from MSTUDIO_FFMPEG_DIR, then ffmpeg-full, then PATH."""
    chosen = os.environ.get("MSTUDIO_FFMPEG_DIR")
    for folder in [Path(chosen)] if chosen else [FULL]:
        if (folder / name).is_file():
            return str(folder / name)
    found = None if chosen else shutil.which(name)
    if not found:
        raise StudioError(f"{name} is not installed. Get it with: brew install ffmpeg-full")
    return found


@cache
def has_filter(name: str) -> bool:
    """Whether this FFmpeg was built with a filter. Homebrew's plain one has no `ass`."""
    command = [binary("ffmpeg"), "-hide_banner", "-filters"]
    said = subprocess.run(command, capture_output=True, text=True, errors="replace").stdout
    return any(line.split()[1:2] == [name] for line in said.splitlines())


def run(*args: str | Path, cwd: Path | None = None) -> str:
    """Run ffmpeg, writing over its output. Returns what it said."""
    command = [binary("ffmpeg"), "-hide_banner", "-nostdin", "-nostats", "-y", *map(str, args)]
    done = subprocess.run(command, capture_output=True, text=True, cwd=cwd, errors="replace")
    if done.returncode:
        raise StudioError("ffmpeg failed:\n" + "\n".join(done.stderr.strip().split("\n")[-6:]))
    return done.stderr


def probe(path: Path) -> Info:
    command = [binary("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json"]
    done = subprocess.run([*command, str(path)], capture_output=True, text=True, errors="replace")
    try:
        found = json.loads(done.stdout)
        streams = found["streams"]
        video = next(
            (
                s
                for s in streams
                if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]
            ),
            None,
        )
        audio = next((s for s in streams if s["codec_type"] == "audio"), None)
        # A format's length is its longest stream's, so it is only a fallback.
        length = (video or audio)["duration"] if "duration" in (video or audio) else None
        return Info(float(length or found["format"]["duration"]), video, audio)
    except (KeyError, TypeError, ValueError):
        raise StudioError(f"{path} is not a video or sound file FFmpeg can read") from None
