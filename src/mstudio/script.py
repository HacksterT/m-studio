"""Read an episode's script.md. Pure functions: callers pass the file's text.

docs/episode-format.md describes the format. Anything that cannot be read is an error, never
skipped, because a line that quietly disappears here becomes a wrong or missing render.
"""

import re
from dataclasses import dataclass, replace

from mstudio.problem import ParseError, Problem

HEAD = re.compile(r"^# Episode (\d+): (.+)$")
JOT = re.compile(r"^\*\*Jot:\*\*\s*([^·]+?)\s*(?:·|$)")
HOOK = re.compile(r"\*\*Hook:\*\*\s*(.+)$")
SPEECH = re.compile(r"^>\s*\*\*([^*]+?):?\*\*:?\s*(.+)$")
SHOT = re.compile(
    r"^\*\*(E(\d{2})-S(\d{2})([a-z]?))\*\*\s*·\s*(\d+(?:\.\d+)?)s\s*·"
    r"\s*Refs:\s*([^·]+?)\s*·\s*Audio:\s*(.+)$"
)
SHOT_LIKE = re.compile(r"^\*\*E\d")
VO = re.compile(r'^- S(\d{2}[a-z]?): "(.+)"$')
OVERLAY = re.compile(r"^- S(\d{2}[a-z]?)(?:, ([^:\n]+))?: \*([^*\n]+)\*$")
ITEM_SHOT = re.compile(r"^- S(\d{2}[a-z]?)\b")
REFERENCE = re.compile(r"^(?:[1-3] )?[A-Z][A-Za-z ]* \d+:\d+(?:[-–,]\d+)*(?: \([A-Z]+\))?$")

# What directs a voice in voiceover: [pause] at a point, <soft>words</soft> over some of them.
# media-services keeps the list of real ones, and refuses any other before it is paid for.
AT_A_POINT = re.compile(r"\s*\[[a-z][a-z-]*\]\s*")
OVER_WORDS = re.compile(r"</?[a-z][a-z-]*>")

SECTIONS = ("Script", "Shots", "VO", "Overlays", "Verse card", "Verse cards", "Series end card")


@dataclass(frozen=True)
class Shot:
    id: str
    episode: int
    number: int
    split: str  # the id's letter ("b" in E02-S02b), or ""
    seconds: float
    refs: tuple[str, ...]
    audio: str
    prompt: str
    line: int

    @property
    def has_dialogue(self) -> bool:
        audio = self.audio.lower()
        return "dialogue" in audio and "no dialogue" not in audio


@dataclass(frozen=True)
class VoiceLine:
    shot: str
    text: str
    line: int


@dataclass(frozen=True)
class Overlay:
    """Text to add to a shot. `text` is None when the script leaves it to a person."""

    shot: str | None
    style: str | None
    text: str | None
    source: str  # the item as written, with any nested list
    line: int

    @property
    def needs_person(self) -> bool:
        return self.text is None


@dataclass(frozen=True)
class Verse:
    text: str
    reference: str
    line: int


@dataclass(frozen=True)
class Episode:
    number: int
    title: str
    jot: str | None
    sections: tuple[str, ...]
    shots: tuple[Shot, ...]
    voiceover: tuple[VoiceLine, ...]
    overlays: tuple[Overlay, ...]
    verses: tuple[Verse, ...]
    end_card: str | None
    hook: str | None = None
    story: str = ""  # what is under ## Script, as written

    @property
    def seconds(self) -> float:
        return sum(s.seconds for s in self.shots)


def parse_episode(text: str) -> Episode:
    """Read a script, or raise ParseError with every line that does not parse."""
    lines = text.split("\n")
    head = HEAD.match(lines[0].strip())
    if not head:
        raise ParseError([Problem(1, 'an episode file starts with "# Episode N: Title"')])
    number = int(head[1])

    problems: list[Problem] = []
    jot = hook = None
    sections: list[tuple[str, int]] = []
    bodies: dict[str, list[tuple[int, str]]] = {}
    shots: list[tuple[re.Match, int, list[str]]] = []
    prompt: list[str] | None = None  # the open shot's prompt, until a blank line

    for n, raw in enumerate(lines[1:], start=2):
        line = raw.strip()
        section = sections[-1][0] if sections else None
        if line.startswith("## "):
            sections.append((line[3:].strip(), n))
            prompt = None
        elif SHOT_LIKE.match(line) or (section == "Shots" and line.startswith("**")):
            prompt = []
            match = SHOT.match(line)
            if match:
                shots.append((match, n, prompt))
            else:
                problems.append(Problem(n, f"looks like a shot but does not parse: {line[:80]}"))
        elif not line:
            prompt = None
            bodies.setdefault(_kind(section), []).append((n, ""))
        elif prompt is not None:
            prompt.append(line)
        elif section == "Shots":
            problems.append(Problem(n, f"text under ## Shots belongs to no shot: {line[:80]}"))
        else:
            if section is None and jot is None and (match := JOT.match(line)):
                jot = match[1]
                hook = found[1].strip() if (found := HOOK.search(line)) else None
            bodies.setdefault(_kind(section), []).append((n, raw.rstrip()))

    for name, n in sections:
        if _kind(name) not in SECTIONS:
            problems.append(Problem(n, f"unknown section: ## {name}"))

    voiceover = _voiceover(number, bodies.get("VO", []), problems)
    verses = _verses(
        bodies.get("Verse card", []) + [(0, "")] + bodies.get("Verse cards", []), problems
    )
    end_card = "\n".join(t for _, t in bodies.get("Series end card", [])).strip()
    if problems:
        raise ParseError(sorted(problems, key=lambda p: p.line))

    return Episode(
        number=number,
        title=head[2].strip(),
        jot=jot,
        sections=tuple(name for name, _ in sections),
        shots=tuple(_shot(match, n, words) for match, n, words in shots),
        voiceover=voiceover,
        overlays=_overlays(number, bodies.get("Overlays", [])),
        verses=verses,
        end_card=end_card or None,
        hook=hook,
        story="\n".join(t for _, t in bodies.get("Script", [])).strip(),
    )


def with_words(text: str, shot: str, words: str) -> str:
    """The script with one shot's words replaced, and nothing else in it touched."""
    was = parse_episode(text)
    at = next(s.line for s in was.shots if s.id == shot)  # from 1, so also the line after it
    words = " ".join(words.split())
    lines = text.split("\n")
    end = at
    while end < len(lines) and lines[end].strip():
        end += 1
    changed = "\n".join([*lines[:at], *([words] if words else []), *lines[end:]])
    now = parse_episode(changed)

    def rest(episode: Episode) -> list[Shot]:
        return [replace(s, line=0, prompt="" if s.id == shot else s.prompt) for s in episode.shots]

    if rest(now) != rest(was) or next(s for s in now.shots if s.id == shot).prompt != words:
        raise ParseError([Problem(at, f"those words would not read as {shot}'s")])
    if problems := [p for p in check_episode(now) if p.line == at]:
        raise ParseError(problems)
    return changed


def with_line(text: str, shot: str, line: str, words: str) -> str:
    """The script with one voiceover line's words replaced, and nothing else in it touched."""
    was = parse_episode(text)
    old = next(v for v in was.voiceover if (v.shot, v.text) == (shot, line))
    words = " ".join(words.split())
    lines = text.split("\n")
    start, _, _ = lines[old.line - 1].partition('"')
    lines[old.line - 1] = f'{start}"{words}"'
    changed = "\n".join(lines)
    wanted = tuple(replace(v, text=words) if v == old else v for v in was.voiceover)
    if not without_tags(words) or parse_episode(changed) != replace(was, voiceover=wanted):
        raise ParseError([Problem(old.line, f"those words would not read as {shot}'s voiceover")])
    return changed


def with_new_line(text: str, shot: str, words: str) -> str:
    """The script with one more line of voiceover, and nothing else in it touched.

    It goes after the shot's other lines, since a line's file is named by its place among them.
    """
    was, words = parse_episode(text), " ".join(words.split())
    if not without_tags(words):
        raise ParseError([Problem(1, "there are no words to read in it")])
    order = [s.id for s in was.shots]
    lines, spoken = text.split("\n"), list(was.voiceover)
    first = max((i + 1 for i, v in enumerate(spoken) if v.shot == shot), default=0)
    later = order[order.index(shot) + 1 :]
    place = next((i for i in range(first, len(spoken)) if spoken[i].shot in later), len(spoken))
    item = f'- {shot.split("-")[1]}: "{words}"'
    heads = [n for n, line in enumerate(lines) if line.strip().startswith("## ")]
    kinds = {_kind(lines[n].strip()[3:].strip()): n for n in reversed(heads)}
    if place < len(spoken):
        at, new = spoken[place].line - 1, [item]
    else:
        head = kinds.get("VO", kinds["Shots"])
        at = next((n for n in heads if n > head), len(lines))
        while not lines[at - 1].strip():
            at -= 1
        new = [item] if spoken else ["", item] if "VO" in kinds else ["", "## VO", "", item]
    changed = "\n".join([*lines[:at], *new, *lines[at:]])
    now = parse_episode(changed)
    spoken.insert(place, VoiceLine(shot, words, 0))
    wanted = replace(was, voiceover=tuple(spoken), sections=now.sections)
    if _unplaced(now) != _unplaced(wanted):
        raise ParseError([Problem(at + 1, f"those words would not read as {shot}'s voiceover")])
    return changed


def with_story(text: str, words: str) -> str:
    """The script with what is under ## Script replaced, and nothing else in it touched."""
    was = parse_episode(text)
    lines = text.split("\n")
    heads = [n for n, line in enumerate(lines) if line.strip().startswith("## ")]
    at = next((n for n in heads if _kind(lines[n].strip()[3:].strip()) == "Script"), None)
    words = "\n".join(line.rstrip() for line in words.splitlines()).strip()
    if at is None or not words:
        raise ParseError([Problem((at or 0) + 1, "the story would be empty")])
    end = next((n for n in heads if n > at), len(lines))
    changed = "\n".join([*lines[: at + 1], "", words, "", *lines[end:]])
    if _unplaced(parse_episode(changed)) != replace(_unplaced(was), story=words):
        raise ParseError([Problem(at + 1, "a line there would read as another part of the script")])
    return changed


def _unplaced(episode: Episode) -> Episode:
    """The same episode without its line numbers, to tell whether only those moved."""
    parts = {
        name: tuple(replace(item, line=0) for item in getattr(episode, name))
        for name in ("shots", "voiceover", "overlays", "verses")
    }
    return replace(episode, **parts)


def spoken(story: str) -> list[tuple[str, str]]:
    """Who says what in a story, from its lines like `> **MARA:** Couldn't sleep.`"""
    found = (SPEECH.match(line.strip()) for line in story.splitlines())
    return [(m[1].strip(), m[2].strip()) for m in found if m]


def without_tags(words: str) -> str:
    """Voiceover as it is heard, without what directs the voice."""
    heard = OVER_WORDS.sub("", AT_A_POINT.sub(" ", words))
    if heard == words:
        return words
    return re.sub(r"\s+([,.;:!?])", r"\1", " ".join(heard.split()))


def check_episode(episode: Episode) -> list[Problem]:
    """What a script that parses can still get wrong on its own, without assets.md."""
    problems = []

    def bad(line: int, message: str) -> None:
        problems.append(Problem(line, message))

    if not episode.jot:
        bad(1, "no **Jot:** line names the verse")
    for name in ("Script", "Shots"):
        if name not in episode.sections:
            bad(1, f"no ## {name} section")
    if not episode.verses:
        bad(1, "no verse card")
    if len(episode.shots) < 5:
        bad(1, f"{len(episode.shots)} shots, and an episode has at least five")

    number, split = 0, ""
    for shot in episode.shots:
        if shot.episode != episode.number:
            bad(shot.line, f"{shot.id} is in episode {episode.number}'s script")
        if shot.split:  # S05b shares its number with the shot before it
            in_order = shot.number == number and shot.split > split
        else:
            in_order = shot.number == number + 1
        if not in_order:
            after = f"S{number:02d}{split}" if number else "the start"
            bad(shot.line, f"{shot.id} is out of order: it follows {after}")
        number, split = shot.number, shot.split
        if not 3 <= shot.seconds <= 15:
            bad(shot.line, f"{shot.id} runs {shot.seconds:g} seconds, outside 3 to 15")
        if len(shot.prompt) <= 40:
            bad(shot.line, f"{shot.id} has no prompt, or a very short one")

    ids = {shot.id for shot in episode.shots}
    for kind, items in (("voiceover", episode.voiceover), ("overlay", episode.overlays)):
        for item in items:
            if item.shot and item.shot not in ids:
                bad(item.line, f"{kind} is for {item.shot}, which is not a shot here")
    return problems


def _kind(section: str | None) -> str:
    """A section's name without its count: "Verse cards (two)" is "Verse cards"."""
    return re.sub(r"\s*\(.*\)$", "", section or "")


def _shot(match: re.Match, line: int, prompt: list[str]) -> Shot:
    return Shot(
        id=match[1],
        episode=int(match[2]),
        number=int(match[3]),
        split=match[4],
        seconds=float(match[5]),
        refs=tuple(r.strip() for r in match[6].split(",") if r.strip()),
        audio=match[7].strip(),
        prompt=" ".join(prompt),
        line=line,
    )


def _items(body: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """List items with whatever is nested under them. Loose text is an item of its own."""
    items: list[tuple[int, str]] = []
    open_item = False
    for n, line in body:
        if not line:
            open_item = False
        elif open_item and not line.startswith("- "):
            items[-1] = (items[-1][0], f"{items[-1][1]}\n{line}")
        elif line.startswith(" ") and items:  # nested, after a blank line
            items[-1] = (items[-1][0], f"{items[-1][1]}\n{line}")
            open_item = True
        else:
            items.append((n, line))
            open_item = True
    return items


def _voiceover(
    episode: int, body: list[tuple[int, str]], problems: list[Problem]
) -> tuple[VoiceLine, ...]:
    spoken = []
    for n, item in _items(body):
        if match := VO.match(item):
            spoken.append(VoiceLine(f"E{episode:02d}-S{match[1]}", match[2], n))
        else:
            problems.append(Problem(n, f'voiceover is not `- S05: "words"`: {item[:80]}'))
    return tuple(spoken)


def _overlays(episode: int, body: list[tuple[int, str]]) -> tuple[Overlay, ...]:
    overlays = []
    for n, item in _items(body):
        simple = OVERLAY.match(item)
        shot = ITEM_SHOT.match(item)
        overlays.append(
            Overlay(
                shot=f"E{episode:02d}-S{shot[1]}" if shot else None,
                style=simple[2] if simple else None,
                text=simple[3] if simple else None,
                source=item.removeprefix("- "),
                line=n,
            )
        )
    return tuple(overlays)


def _verses(body: list[tuple[int, str]], problems: list[Problem]) -> tuple[Verse, ...]:
    verses = []
    card: list[tuple[int, str]] = []
    for n, line in [*body, (0, "")]:
        if line:
            card.append((n, line.removeprefix(">").strip()))
        elif card:
            words, reference = " ".join(t for _, t in card[:-1]), card[-1][1]
            if words and REFERENCE.match(reference):
                verses.append(Verse(words, reference, card[0][0]))
            else:
                problems.append(
                    Problem(card[0][0], "a verse card is the quoted verse, then its reference")
                )
            card = []
    return tuple(verses)
