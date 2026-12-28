"""Join an episode's takes into out/cut.mp4, with its voiceover, music, words and cards.

Lengths are counted in frames, and a frame is exactly 2,000 samples of sound, so picture and
sound cannot drift apart however many clips there are. Every clip is first made into the same
kind of file, kept in out/cache/ under a name that depends on its contents and its trim, so
only what changed is converted again. Nothing this reads is ever written to.
"""

import hashlib
import json
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from mstudio.captions import find_spoken, is_current, read_captions, shown_captions
from mstudio.ffmpeg import Info, probe, run
from mstudio.files import read_picks
from mstudio.lettering import (
    FPS,
    HEIGHT,
    WIDTH,
    Design,
    Event,
    check_fonts,
    check_places,
    drawing,
    end_text,
    escape,
    note_text,
    read_design,
    verse_text,
)
from mstudio.problem import StudioError
from mstudio.series import SERIES_DIR, Plan, episode_dir, plan_episode
from mstudio.shoot import Reel
from mstudio.timeline import (
    FILE,
    EndCard,
    ShotCut,
    Timeline,
    VerseCard,
    check_verses,
    read_timeline,
    unused_verses,
)
from mstudio.vo import find_sound

RATE = 48_000
SAMPLES = RATE // FPS  # of sound to a frame

CLIP_FADE = 0.04  # each side of a cut, so it cannot click
VOICE_FADE = 0.01
MUSIC_FADE = 1.0
DUCK_DB = -9  # clips and music under voiceover
DUCK_RAMP = 0.25

LOUDNESS = -14.0  # LUFS, what phone apps play at
PEAK_DB = -1.5  # leaves room for what AAC adds
SILENT = -60.0  # quieter than this is silence, and is not turned up

CARD_BLUR = 40
CARD_LIGHT = 0.4  # darkened 60 percent
CARD_ZOOM = 0.05
LOGO_WIDTH = 240

PRESET = "medium"
REFUSED = "The cut cannot be made:"
LONGEST_ERROR = 0.1  # seconds between the finished file and its timeline

BT709 = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
SOUND = f"aformat=sample_fmts=fltp:sample_rates={RATE}:channel_layouts=stereo"

Say = Callable[[str], None]


@dataclass(frozen=True)
class Piece:
    """One shot's part of the cut."""

    shot: ShotCut
    clip: Path
    has_sound: bool
    frames: int
    begins: int  # in frames from the start of the cut

    @property
    def seconds(self) -> float:
        return self.frames / FPS

    @property
    def at(self) -> float:
        return self.begins / FPS


@dataclass(frozen=True)
class CardPiece:
    """A card's part of the cut, after the shots. Its words are drawn with all the others."""

    card: VerseCard | EndCard
    picture: Path | None  # the clip a verse's still is from, or the end card's logo
    start: float  # where in that clip
    frames: int
    begins: int


@dataclass(frozen=True)
class Sound:
    """Something laid over the clips, timed from the start of the cut."""

    path: Path
    at: float
    seconds: float
    gain_db: float
    start: float = 0  # where in its file to begin


@dataclass(frozen=True)
class Layout:
    pieces: tuple[Piece, ...]
    voices: tuple[Sound, ...]
    music: tuple[Sound, ...]
    sting: Sound | None
    cards: tuple[CardPiece, ...] = ()

    @property
    def frames(self) -> int:
        return sum(piece.frames for piece in (*self.pieces, *self.cards))

    @property
    def seconds(self) -> float:
        return self.frames / FPS


def cut(episode: str, say: Say, root: Path = SERIES_DIR) -> Path:
    """Make out/cut.mp4 from the timeline. Any earlier one is replaced only by a good one."""
    plan, folder = plan_episode(episode, root), episode_dir(episode, root)
    timeline = read_timeline(folder / FILE)
    check_verses(plan.episode, timeline)
    design = read_design(folder.parent.parent)
    picks = read_picks(folder)
    for shot in timeline.shots:
        picked = picks.get(shot.id, {}).get("take")
        if shot.take and picked and picked != shot.take:
            say(
                f"{shot.id} is cut with take {shot.take}, and take {picked} is chosen."
                f" Update it with: mstudio timeline {episode}"
            )
    layout = lay_out(timeline, folder, folder.parent.parent / "audio")
    words, waiting = _captions(plan, timeline, layout, folder, root)
    if waiting:
        say(
            f"No captions for {', '.join(waiting)}, or a new take since."
            f" Make them with: mstudio captions {episode}"
        )
    if gone := unused_verses(plan.episode, timeline):
        say(f"The script has a verse card that is not in this cut: {', '.join(gone)}")

    out = folder / "out"
    cache = out / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out, prefix="making-") as making:
        work = Path(making)
        # Before anything slow, so words that cannot be drawn are known at once.
        events = [*_words(layout, design), *words]
        _refuse(check_places(events, design, work))
        draw = f",{drawing(events, design, work)}" if events else ""

        clips = [_convert(piece, cache) for piece in layout.pieces]
        joined = [*clips, *(_card(card, cache) for card in layout.cards)]
        for old in set(cache.iterdir()) - set(joined):
            old.unlink()
        loudness = _master(_mix(layout, clips, work), layout, work / "sound.wav")
        (work / "clips.txt").write_text("".join(f"file '{clip.resolve()}'\n" for clip in joined))
        made = work / "cut.mp4"
        said = run(
            *("-f", "concat", "-safe", "0", "-i", work / "clips.txt", "-i", work / "sound.wav"),
            *(
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-vf",
                f"setpts=N/({FPS}*TB){draw}",
                "-r",
                str(FPS),
            ),
            *("-c:v", "libx264", "-preset", PRESET, "-crf", "18", "-pix_fmt", "yuv420p"),
            *("-c:a", "aac", "-b:a", "192k", "-ar", str(RATE), "-movflags", "+faststart", made),
            cwd=work,
        )
        check_fonts(said)
        check_result(probe(made), layout.seconds)
        made.replace(out / "cut.mp4")
    heard = "silent" if loudness is None else f"{loudness:.1f} LUFS"
    cards = f" and {len(layout.cards)} cards" if layout.cards else ""
    say(f"{len(clips)} shots{cards}, {layout.seconds:.1f} seconds, {heard}")
    return out / "cut.mp4"


def check_cut(timeline: Timeline, folder: Path) -> list[str]:
    """What would stop this timeline being cut, without cutting it."""
    try:
        design = read_design(folder.parent.parent)
        layout = lay_out(timeline, folder, folder.parent.parent / "audio")
        with tempfile.TemporaryDirectory(prefix="mstudio-") as work:
            return check_places(_words(layout, design), design, Path(work))
    except StudioError as e:
        return [line for line in str(e).splitlines() if line != REFUSED]


def lay_out(timeline: Timeline, folder: Path, audio: Path) -> Layout:
    """Find every file and work out when it plays, or refuse with everything that is wrong."""
    problems: list[str] = []

    def sound(place: Path, name: str, where: str) -> Path | None:
        try:
            path = find_sound(place, name)
        except StudioError as e:
            problems.append(str(e))
            return None
        if path is None:
            problems.append(f"{where}: there is no {place / name}")
        return path

    clips, voices = {}, []
    for shot in timeline.shots:
        if shot.take is None:
            problems.append(f"{shot.id}: no take is chosen")
        else:
            clips[shot.id] = Reel(folder).path(shot.id, shot.take, ".mp4")
            if not clips[shot.id].is_file():
                problems.append(
                    f"{shot.id}: there is no {clips[shot.id]}. mstudio shoot fetches it"
                )
        voices += [(shot, voice, sound(folder, voice.file, shot.id)) for voice in shot.vo]
    music = [(m, sound(audio, m.file, "music")) for m in timeline.music]
    sting = timeline.sting and sound(audio, timeline.sting.file, "sting")
    _refuse(problems)

    pieces: dict[str, Piece] = {}
    begins = 0
    for shot in timeline.shots:
        info = probe(clips[shot.id])
        end = info.seconds if shot.end is None else shot.end
        if info.video is None:
            problems.append(f"{shot.id}: {clips[shot.id]} has no picture")
        elif shot.start >= info.seconds or end > info.seconds + 1 / FPS:
            problems.append(
                f"{shot.id}: is trimmed from {shot.start:g} to {end:g}, and take {shot.take}"
                f" is {info.seconds:.2f} seconds"
            )
        frames = max(1, round((end - shot.start) * FPS))
        pieces[shot.id] = Piece(shot, clips[shot.id], info.audio is not None, frames, begins)
        begins += frames
        for overlay in shot.overlays:
            ends = overlay.at + (overlay.seconds or 0)
            if overlay.at >= frames / FPS or ends > (frames + 1) / FPS:
                problems.append(
                    f'{shot.id}: "{overlay.text}" shows from {overlay.at:g} seconds'
                    f"{f' to {ends:g}' if overlay.seconds else ''}, and the shot is"
                    f" {frames / FPS:.1f}"
                )

    cards = []
    logo = folder.parent.parent / "logo.png"
    for card in timeline.cards:
        picture, start = logo if logo.is_file() else None, 0.0
        if isinstance(card, VerseCard):
            piece = pieces[card.still.shot]
            picture, start = piece.clip, piece.shot.start + card.still.at
            if card.still.at >= piece.seconds:
                problems.append(
                    f"the {card.reference} card: its still is {card.still.at:g} seconds into"
                    f" {card.still.shot}, after its end"
                )
        frames = max(1, round(card.seconds * FPS))
        cards.append(CardPiece(card, picture, start, frames, begins))
        begins += frames

    spoken, played = [], []
    for shot, voice, path in voices:
        piece, seconds = pieces[shot.id], probe(path).seconds
        if (over := voice.at + seconds - piece.seconds) > 1 / FPS:
            problems.append(
                f"{shot.id}: {path.name} runs {over:.1f} seconds past the end of its shot. It is"
                f" {seconds:.1f} seconds from {voice.at:g}, and the shot is {piece.seconds:.1f}"
            )
        spoken.append(Sound(path, piece.at + voice.at, seconds, voice.gain_db))
    for m, path in music:
        first, last = pieces[m.first], pieces[m.to]
        seconds = last.at + last.seconds - first.at - m.at
        if m.at >= first.seconds:
            problems.append(f"music: starts {m.at:g} seconds into {m.first}, after its end")
        elif (short := m.start + seconds - probe(path).seconds) > 1 / FPS:
            problems.append(f"music: {path.name} ends {short:.1f} seconds before {m.to} does")
        played.append(Sound(path, first.at + m.at, seconds, m.gain_db, m.start))
    struck = None
    if s := timeline.sting:
        piece = pieces[s.shot]
        if s.at >= piece.seconds:
            problems.append(f"sting: starts {s.at:g} seconds into {s.shot}, after its end")
        left = begins / FPS - piece.at - s.at  # it may outlast its shot, and not the cut
        struck = Sound(sting, piece.at + s.at, min(left, probe(sting).seconds), s.gain_db)
    _refuse(problems)
    return Layout(tuple(pieces.values()), tuple(spoken), tuple(played), struck, tuple(cards))


def _words(layout: Layout, design: Design) -> list[Event]:
    """The notes and the cards' text."""
    events = []
    for piece in layout.pieces:
        for o in piece.shot.overlays:
            text = note_text(o.text, o.x, o.y, o.turn, o.size, o.font)
            begins = piece.begins + round(o.at * FPS)
            ends = piece.begins + piece.frames
            if o.seconds:
                ends = min(ends, begins + max(1, round(o.seconds * FPS)))
            where = f'{piece.shot.id}: "{o.text}"'
            events.append(Event(where, begins, ends, o.style, text, fades=True))
    for piece in layout.cards:
        card, ends = piece.card, piece.begins + piece.frames
        if isinstance(card, VerseCard):
            text = verse_text(card.text, card.reference)
            events.append(
                Event(f"the {card.reference} card", piece.begins, ends, "card", text, True)
            )
            continue
        first, below = (34, 60) if piece.picture else (42, 52)
        for i, line in enumerate(card.lines):
            y, size = (first, 92) if i == 0 else (below + 7 * (i - 1), 64)
            where = f'the end card: "{line}"'
            text = end_text(line, y, size)
            events.append(Event(where, piece.begins, ends, "card", text, True))
    return events


def _captions(
    plan: Plan, timeline: Timeline, layout: Layout, folder: Path, root: Path
) -> tuple[list[Event], list[str]]:
    """The captions to draw, and what is spoken without any."""
    kept, pieces = read_captions(folder), {piece.shot.id: piece for piece in layout.pieces}
    events, waiting = [], []
    for spoken in find_spoken(plan, timeline, folder, root):
        entry, piece = kept.get(spoken.key), pieces[spoken.shot.id]
        if not is_current(entry, spoken):
            waiting.append(spoken.key)
            continue
        for c in shown_captions(entry, spoken, piece.seconds):
            begins, ends = (piece.begins + round(t * FPS) for t in (c.at, c.end))
            where = f'{spoken.key}\'s caption "{c.text}"'
            events.append(Event(where, begins, max(ends, begins + 1), "caption", escape(c.text)))
    return events, waiting


def check_result(info: Info, seconds: float) -> None:
    """Refuse a finished file that is not what was asked for."""
    video, audio = info.video or {}, info.audio or {}
    want = {
        "size": (f"{WIDTH}x{HEIGHT}", f"{video.get('width')}x{video.get('height')}"),
        "frames a second": (f"{FPS}/1", video.get("r_frame_rate")),
        "video": ("h264", video.get("codec_name")),
        "sound": ("aac", audio.get("codec_name")),
        "sound rate": (str(RATE), audio.get("sample_rate")),
        "channels": (2, audio.get("channels")),
    }
    problems = [f"its {what} is {is_}, not {be}" for what, (be, is_) in want.items() if is_ != be]
    for what, stream in (("picture", video), ("sound", audio)):
        length = float(stream.get("duration", 0))
        if abs(length - seconds) > LONGEST_ERROR:
            problems.append(f"its {what} is {length:.2f} seconds, not {seconds:.2f}")
    if problems:
        raise StudioError("\n".join(["The cut came out wrong and was not kept:", *problems]))


def _convert(piece: Piece, cache: Path) -> Path:
    """The clip in the one form everything is joined in, exactly as long as its piece."""
    shot = piece.shot
    recipe = f"1 {shot.start} {piece.frames} {WIDTH}x{HEIGHT} {FPS} {RATE}"
    key = hashlib.sha256(piece.clip.read_bytes() + recipe.encode()).hexdigest()[:24]
    made = cache / f"{key}.mkv"
    if made.is_file():
        return made
    # Filled and cropped to the frame. The last picture is held if a clip is a hair short.
    picture = (
        f"[0:V:0]trim=start={shot.start},setpts=PTS-STARTPTS,fps={FPS},"
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={WIDTH}:{HEIGHT},setsar=1,format=yuv420p,{BT709},"
        f"tpad=stop_mode=clone:stop_duration=1,trim=end_frame={piece.frames}[v]"
    )
    source = "[0:a:0]aresample=async=1:first_pts=0," if piece.has_sound else "[1:a:0]"
    sound = (
        f"{source}{SOUND},atrim=start={shot.start},asetpts=PTS-STARTPTS,"
        f"apad,atrim=end_sample={piece.frames * SAMPLES}[a]"
    )
    draft = cache / f"{key}.part.mkv"
    run(
        *("-i", piece.clip, "-f", "lavfi", "-i", f"anullsrc=r={RATE}:cl=stereo"),
        *("-filter_complex", f"{picture};{sound}", "-map", "[v]", "-map", "[a]"),
        *("-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-c:a", "pcm_s16le", draft),
    )
    draft.replace(made)
    return made


def _card(piece: CardPiece, cache: Path) -> Path:
    """A card without its words, in the form everything is joined in."""
    card, seconds = piece.card, piece.frames / FPS
    recipe = f"card 1 {card.kind} {piece.start} {piece.frames} {CARD_BLUR} {CARD_LIGHT}"
    recipe += f" {CARD_ZOOM} {LOGO_WIDTH} {WIDTH}x{HEIGHT} {FPS} {RATE}"
    contents = piece.picture.read_bytes() if piece.picture else b""
    key = hashlib.sha256(contents + recipe.encode()).hexdigest()[:24]
    made = cache / f"{key}.mkv"
    if made.is_file():
        return made
    black = f"color=black:s={WIDTH}x{HEIGHT}:r={FPS}:d={seconds}"
    end = f"trim=end_frame={piece.frames},setsar=1,format=yuv420p,{BT709}[v]"
    if isinstance(card, VerseCard):
        dark = f"(val-128)*{CARD_LIGHT}+128"
        picture = (
            f"[0:V:0]fps={FPS},tpad=stop_mode=clone:stop_duration=1,trim=start={piece.start},"
            f"trim=end_frame=1,scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},format=yuv420p,gblur=sigma={CARD_BLUR},"
            f"lutyuv=y='(val-16)*{CARD_LIGHT}+16':u='{dark}':v='{dark}',"
            f"zoompan=z='1+{CARD_ZOOM}*on/{piece.frames}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2'"
            f":d={piece.frames}:s={WIDTH}x{HEIGHT}:fps={FPS},{end}"
        )
    elif piece.picture:
        picture = (
            f"[0:v]scale={LOGO_WIDTH}:-1[logo];"
            f"{black}[b];[b][logo]overlay=x=(W-w)/2:y=H*0.47-h/2:format=auto,{end}"
        )
    else:
        picture = f"{black},{end}"
    draft = cache / f"{key}.part.mkv"
    run(
        *(("-i", piece.picture) if piece.picture else ()),
        "-filter_complex",
        f"{picture};anullsrc=r={RATE}:cl=stereo,{SOUND},"
        f"atrim=end_sample={piece.frames * SAMPLES}[a]",
        *("-map", "[v]", "-map", "[a]"),
        *("-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-c:a", "pcm_s16le", draft),
    )
    draft.replace(made)
    return made


def _mix(layout: Layout, clips: list[Path], work: Path) -> Path:
    """Every sound together at its own level. Floating point, so nothing can clip here."""
    inputs: list[Path] = list(clips)
    graph: list[str] = []

    def lay(sound: Sound, fade: float) -> str:
        """Place one sound in the cut. Returns the label of its stream."""
        inputs.append(sound.path)
        n = len(inputs) - 1
        fade = min(fade, sound.seconds / 2)
        graph.append(
            f"[{n}:a:0]{SOUND},atrim=start={sound.start}:duration={sound.seconds},"
            f"asetpts=PTS-STARTPTS,volume={sound.gain_db}dB,"
            f"{_fades(sound.seconds, fade)},adelay={round(sound.at * RATE)}S:all=1[s{n}]"
        )
        return f"[s{n}]"

    for i, piece in enumerate(layout.pieces):
        fade = min(CLIP_FADE, piece.seconds / 2)
        graph.append(
            f"[{i}:a:0]{SOUND},volume={piece.shot.gain_db}dB,{_fades(piece.seconds, fade)}[c{i}]"
        )
    joined = "".join(f"[c{i}]" for i in range(len(clips)))
    graph.append(f"{joined}concat=n={len(clips)}:v=0:a=1[clips]")
    under = ["[clips]", *(lay(sound, MUSIC_FADE) for sound in layout.music)]
    # In small steps, so the change in level is smooth.
    graph.append(
        f"{_together(under)},asetnsamples=n=64:p=0,volume='{_duck(layout.voices)}':eval=frame[bed]"
    )
    over = ["[bed]", *(lay(sound, VOICE_FADE) for sound in layout.voices)]
    if layout.sting:
        over.append(lay(layout.sting, VOICE_FADE))
    graph.append(f"{_together(over)},apad,atrim=end_sample={layout.frames * SAMPLES}[mix]")

    mixed = work / "mix.wav"
    named = [arg for path in inputs for arg in ("-i", path)]
    run(*named, "-filter_complex", ";".join(graph), "-map", "[mix]", "-c:a", "pcm_f32le", mixed)
    return mixed


def _together(labels: list[str]) -> str:
    return f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest"


def _fades(seconds: float, fade: float) -> str:
    return f"afade=t=in:d={fade},afade=t=out:st={seconds - fade}:d={fade}"


def _duck(voices: tuple[Sound, ...]) -> str:
    """The level of everything under the voiceover, as FFmpeg works it out over time."""
    depth = 1 - 10 ** (DUCK_DB / 20)
    each = (
        f"(1-{depth:.4f}*clip(min((t-{v.at - DUCK_RAMP:.4f})/{DUCK_RAMP},"
        f"({v.at + v.seconds + DUCK_RAMP:.4f}-t)/{DUCK_RAMP}),0,1))"
        for v in voices
    )
    return "*".join(["1", *each])


def _master(mixed: Path, layout: Layout, made: Path) -> float | None:
    """Bring the mix to its loudness without clipping. Returns what it came to."""
    heard = _loudness(mixed)
    if heard < SILENT:
        run("-i", mixed, "-c:a", "pcm_f32le", made)
        return None
    gain = 0.0
    for _ in range(4):  # holding down the peaks takes some loudness away, so look again
        gain += LOUDNESS - heard
        # Four times the rate, to hold down the peaks that fall between samples too.
        run(
            *("-i", mixed, "-af"),
            f"volume={gain:.3f}dB,aresample={RATE * 4},"
            f"alimiter=limit={10 ** (PEAK_DB / 20):.4f}:level=false:latency=true,"
            f"aresample={RATE},apad,atrim=end_sample={layout.frames * SAMPLES}",
            *("-c:a", "pcm_f32le", made),
        )
        heard = _loudness(made)
        if abs(heard - LOUDNESS) < 0.3:
            break
    return heard


def _loudness(sound: Path) -> float:
    said = run("-i", sound, "-af", "loudnorm=print_format=json", "-f", "null", "-")
    return float(json.loads(said[said.rindex("{") : said.rindex("}") + 1])["input_i"])


def _refuse(problems: list[str]) -> None:
    if problems:
        raise StudioError("\n".join([REFUSED, *dict.fromkeys(problems)]))
