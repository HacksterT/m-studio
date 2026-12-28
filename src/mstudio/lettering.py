"""Everything readable, drawn with the fonts in this repo.

Text is written as an ASS subtitle file, which FFmpeg draws onto the finished picture. No
video model writes a word of it.

A series sets its look in lettering.json, all of it optional:
  {"note_font": "Caveat", "note_color": "#1F3A93", "note_opacity": 90,
   "end_card": ["A sample series.", "Read {reference}."]}
"""

import json
import re
import tempfile
from dataclasses import dataclass, fields, replace
from pathlib import Path

from mstudio.ffmpeg import has_filter, run
from mstudio.problem import StudioError

FONT_DIR = Path(__file__).resolve().parents[2] / "fonts"
# By the name used in a timeline, and the one in the font's own file, which must match exactly.
FONTS = {
    "Caveat": "Caveat",
    "Reenie Beanie": "Reenie Beanie",
    "Homemade Apple": "Homemade Apple",
    "EB Garamond": "EB Garamond",
    "IBM Plex Sans": "IBM Plex Sans SmBld",
}

WIDTH, HEIGHT = 1080, 1920
FPS = 24
# Phone apps draw their own buttons and words over the rest.
SAFE_TOP, SAFE_BOTTOM = round(HEIGHT * 0.10), round(HEIGHT * 0.80)
SIDE = 108

SERIF, SANS = FONTS["EB Garamond"], FONTS["IBM Plex Sans"]
OFF_WHITE, INK, PAPER = "#F5F0E6", "#222222", "#F2F0E8"
VERSE_LINE = 26  # characters to aim for in a line of a verse card
VERSE_LINES = 3, 5  # at least, and at most

HEAD = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, BorderStyle, Outline, \
Shadow, Alignment, MarginL, MarginR, MarginV
"""
EVENTS = """
[Events]
Format: Layer, Start, End, Style, Text
"""


@dataclass(frozen=True)
class Design:
    note_font: str = "Caveat"
    note_color: str = "#1F3A93"
    note_opacity: float = 90
    end_card: tuple[str, ...] = ("{reference}",)


@dataclass(frozen=True)
class Event:
    """Some text and when it shows, in frames from the start of the cut."""

    where: str  # said to a person: "E01-S05's note"
    begins: int
    ends: int
    style: str
    text: str  # in ASS, already escaped
    fades: bool = False


def read_design(series: Path) -> Design:
    path = series / "lettering.json"
    if not path.is_file():
        return Design()
    try:
        data = json.loads(path.read_text("utf-8"))
    except json.JSONDecodeError as e:
        raise StudioError(f"{path}:{e.lineno}: is not JSON: {e.msg}") from None
    problems = []
    known = [f.name for f in fields(Design)]
    if not isinstance(data, dict):
        raise StudioError(f"{path}: is not an object")
    problems += [f"has {name}, which is not used here" for name in data if name not in known]
    if str(data.get("note_font", "Caveat")) not in FONTS:
        problems.append(f"note_font is not one of {', '.join(FONTS)}")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(data.get("note_color", "#000000"))):
        problems.append("note_color is not a colour like #1F3A93")
    opacity = data.get("note_opacity", 90)
    if type(opacity) not in (int, float) or not 0 < opacity <= 100:
        problems.append("note_opacity is not a percentage")
    lines = data.get("end_card", ["-"])
    if not isinstance(lines, list) or not lines or not all(isinstance(x, str) for x in lines):
        problems.append("end_card is not a list of lines")
    if problems:
        raise StudioError("\n".join(f"{path}: {p}" for p in problems))
    return Design(**data | ({"end_card": tuple(lines)} if "end_card" in data else {}))


def note_text(text: str, x: float, y: float, turn: float, size: float, font: str | None) -> str:
    """A note or printed card, centred at a place given in percent of the frame."""
    look = f"\\pos({WIDTH * x / 100:.0f},{HEIGHT * y / 100:.0f})\\frz{turn:g}\\fs{size:g}"
    if font:
        look += f"\\fn{FONTS[font]}"
    return f"{{{look}}}{escape(text)}"


def verse_text(verse: str, reference: str) -> str:
    """A verse in balanced lines, with its reference beneath in small capitals."""
    fewest, most = VERSE_LINES
    lines = balance(verse, min(most, max(fewest, round(len(verse) / VERSE_LINE))))
    longest = max(map(len, lines))
    size = min(108, round((WIDTH - 2 * SIDE) / (longest * 0.28)))
    shown = "\\N".join(map(escape, lines))
    return (
        f"{{\\pos({WIDTH // 2},{round(HEIGHT * 0.42)})\\q2\\fs{size}}}{shown}"
        f"\\N{{\\fs40}}\\N{{\\fs50\\fsp6}}{escape(reference.upper())}"
    )


def end_text(line: str, y: float, size: int) -> str:
    return f"{{\\pos({WIDTH // 2},{round(HEIGHT * y / 100)})\\fs{size}}}{escape(line)}"


def balance(text: str, count: int) -> list[str]:
    """Break text into this many lines, or fewer, as even as they can be."""
    words = text.split()
    count = min(count, len(words))
    # The best way to set the first n words in k lines, by the sum of the squares of their lengths.
    best: list[dict[int, tuple[int, list[str]]]] = [{0: (0, [])}]
    for _ in range(count):
        row: dict[int, tuple[int, list[str]]] = {}
        for start, (cost, lines) in best[-1].items():
            for end in range(start + 1, len(words) + 1):
                line = " ".join(words[start:end])
                total = cost + len(line) ** 2
                if end not in row or total < row[end][0]:
                    row[end] = (total, [*lines, line])
        best.append(row)
    return best[-1][len(words)][1]


def escape(text: str) -> str:
    """Text as ASS shows it. Braces and backslashes would otherwise be read as commands."""
    text = text.replace("\\", "\\\u200b").replace("{", "\\{").replace("}", "\\}")
    return " ".join(text.split())


def write_ass(events: list[Event], design: Design) -> str:
    note = _colour(design.note_color, design.note_opacity)
    paper, ink, light = _colour(PAPER), _colour(INK), _colour(OFF_WHITE)
    white, black, shade = _colour("#FFFFFF"), _colour("#000000"), _colour("#000000", 50)
    styles = (
        f"Style: note,{FONTS[design.note_font]},84,{note},{black},{black},1,0,0,5,{SIDE},{SIDE},0",
        # One box behind all of its lines. Shadow is how far the box reaches past the words.
        f"Style: printed,{SANS},52,{ink},{paper},{paper},4,0,28,5,{SIDE + 28},{SIDE + 28},0",
        f"Style: caption,{SANS},60,{white},{black},{shade},1,4,1,2,{SIDE},{SIDE},"
        f"{HEIGHT - SAFE_BOTTOM + 8}",
        f"Style: card,{SERIF},64,{light},{black},{black},1,0,0,5,{SIDE},{SIDE},0",
    )
    lines = []
    for event in events:
        fade = "{\\fad(300,200)}" if event.fades else ""
        begins, ends = _clock(event.begins), _clock(event.ends)
        lines.append(f"Dialogue: 0,{begins},{ends},{event.style},{fade}{event.text}")
    return HEAD + "\n".join(styles) + "\n" + EVENTS + "\n".join(lines) + "\n"


def drawing(events: list[Event], design: Design, work: Path, name: str = "text.ass") -> str:
    """Write the text into a folder. Returns the filter that draws it, for FFmpeg run there."""
    if not has_filter("ass"):
        raise StudioError(
            "this FFmpeg cannot draw text, and the words would be missing. Get the full one"
            " with: brew install ffmpeg-full"
        )
    # Run in its folder, so no path has to be escaped inside a filter.
    fonts = work / "fonts"
    if not fonts.exists():
        fonts.symlink_to(FONT_DIR, target_is_directory=True)
    (work / name).write_text(write_ass(events, design), "utf-8")
    return f"ass={name}:fontsdir=fonts"


def check_fonts(said: str) -> None:
    """Refuse if FFmpeg used a font that is not one of ours, or left a letter out. It does both
    quietly."""
    others = re.findall(r"fontselect: \(([^,]+),[^)]*\) -> /", said)
    others += re.findall(r"find any fallback with glyph \w+ for font: \(([^,]+),", said)
    if others:
        lacks = [chr(int(code, 16)) for code in re.findall(r"Glyph 0x([0-9A-Fa-f]+) not", said)]
        what = f" It has no {' '.join(dict.fromkeys(lacks))}" if lacks else ""
        names = {ours: name for name, ours in FONTS.items()}
        font = others[0]
        raise StudioError(f"{names.get(font, font)} could not draw all of its text.{what}")


def check_places(events: list[Event], design: Design, work: Path) -> list[str]:
    """Draw each text alone and say which reach where a phone app would cover them."""
    if not events:
        return []
    alone = [Event(e.where, i * FPS, (i + 1) * FPS, e.style, e.text) for i, e in enumerate(events)]
    draw = drawing(alone, design, work, "places.ass")
    size = f"{WIDTH}x{HEIGHT}"
    blank = f"color=black@0:s={size}:r=1:d={len(events)},format=rgba"
    mark = "format=gray,lut=y='255*gt(val,8)'"
    said = run(
        *("-f", "lavfi", "-i", blank, "-vf", f"{draw}:alpha=1,alphaextract,{mark}"),
        *("-f", "rawvideo", "places.raw"),
        cwd=work,
    )
    check_fonts(said)
    problems = []
    drawn = (work / "places.raw").read_bytes()
    for i, event in enumerate(events):
        frame = drawn[i * WIDTH * HEIGHT : (i + 1) * WIDTH * HEIGHT]
        if not any(frame):
            problems.append(f"{event.where} is outside the frame, or empty")
            continue
        first = (len(frame) - len(frame.lstrip(b"\0"))) // WIDTH
        last = (len(frame.rstrip(b"\0")) - 1) // WIDTH
        over, under = SAFE_TOP - first, last + 1 - SAFE_BOTTOM
        if over > 0:
            problems.append(f"{event.where} is {_part(over)} percent of the frame too high")
        if under > 0:
            problems.append(f"{event.where} is {_part(under)} percent of the frame too low")
        if any(frame[::WIDTH]) or any(frame[WIDTH - 1 :: WIDTH]):
            problems.append(f"{event.where} runs off the side")
    return problems


def draw_note(
    text: str, style: str, turn: float, size: float, font: str | None, design: Design
) -> bytes:
    """One note alone in the middle of a clear frame, as a PNG, exactly as a cut draws it.

    Moving a note does not change how it looks, so the page can slide this picture about.
    """
    event = Event("the note", 0, FPS, style, note_text(text, 50, 50, turn, size, font))
    # Edges are mixed with what is under them, so what is clear has the colour of the note.
    under = PAPER if style == "printed" else design.note_color
    blank = (
        f"color=0x{under[1:]}:s={WIDTH}x{HEIGHT}:r={FPS}:d=1,scale=out_color_matrix=bt709,"
        "format=yuva444p,lut=a=0"
    )
    # FFmpeg would apply an opacity twice on a clear frame, so the note is drawn solid first.
    solid = replace(design, note_opacity=100)
    clear = 1 if style == "printed" else design.note_opacity / 100
    with tempfile.TemporaryDirectory(prefix="mstudio-") as made:
        work = Path(made)
        draw = drawing([event], solid, work)
        look = (
            f"{draw}:alpha=1,scale=in_color_matrix=bt709,format=rgba,colorchannelmixer=aa={clear}"
        )
        check_fonts(
            run(
                *("-f", "lavfi", "-i", blank, "-vf", look, "-frames:v", "1"),
                "note.png",
                cwd=work,
            )
        )
        return (work / "note.png").read_bytes()


def _part(pixels: int) -> str:
    return f"{max(1, round(100 * pixels / HEIGHT))}"


def _colour(rgb: str, opacity: float = 100) -> str:
    """#RRGGBB as ASS writes it: how clear it is, then blue, green, red."""
    clear = round(255 * (1 - opacity / 100))
    return f"&H{clear:02X}{rgb[5:7]}{rgb[3:5]}{rgb[1:3]}".upper()


def _clock(frame: int) -> str:
    """ASS counts hundredths. Rounding down keeps each frame on its own side of the time."""
    hundredths = frame * 100 // FPS
    minutes, rest = divmod(hundredths, 6000)
    return f"{minutes // 60}:{minutes % 60:02d}:{rest // 100:02d}.{rest % 100:02d}"
