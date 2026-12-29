"""Write what the video model is sent for one shot. Pure functions.

The script's words name people and never pictures, so the prompt first says who is in which
picture and who has which voice. The words themselves are sent as written, apart from notes to
whoever finishes the cut.
"""

import re
from dataclasses import dataclass, replace
from itertools import zip_longest

from mstudio.assets import Assets, Refs, pictures_for
from mstudio.problem import ParseError, Problem
from mstudio.script import Shot

MAX_PROMPT = 64_000  # characters. media-services' own limit
MAX_SOURCES = 5  # pictures the image model builds another from
FIRST_FRAME = "<IMAGE_0> is the first frame, and the shot stays in its place and light."

LIPS = "The lips match the spoken words exactly, with natural blinking and micro-expressions."

NOTE = re.compile(r"\*\([^*]*\)\*")  # *(Overlay the note in the edit.)*
QUOTE = re.compile(r'["“”]')
SENTENCE = re.compile(r"(?<=[.!?])\s+")
PERSON = re.compile(r"\b(woman|man|girl|boy)\b")


@dataclass(frozen=True)
class ShotPrompt:
    text: str
    pictures: tuple[str, ...]  # in order: the first is <IMAGE_0>
    speakers: tuple[str, ...]  # characters, in order: the first is <AUDIO_0>
    lines: tuple[tuple[str, str], ...]  # each spoken line, after the character who says it
    notes: tuple[str, ...]  # what was left out
    said: str = ""  # the part that is the script's own words


def write_prompt(shot: Shot, assets: Assets, refs: Refs, framed: bool = False) -> ShotPrompt:
    """The prompt and what it cites, or ParseError saying why this shot cannot be sent.

    A shot that opens on a given frame has that as <IMAGE_0>, before `pictures`. It shows the
    place, so the place's own picture, which may disagree with it, is left out.
    """
    problems: list[str] = []
    notes = tuple(NOTE.findall(shot.prompt))
    words = _without_notes(shot.prompt)
    unquoted, lines = _spoken(shot, words, _names(assets), problems)

    pictures: list[str] = []
    speakers = tuple(tag for tag in shot.refs if tag in {tag for tag, _ in lines})
    named = any(re.search(rf"\b{name}\b", unquoted) for name in _names(assets))
    intro = [FIRST_FRAME] if framed else []
    for tag in shot.refs:
        if framed and tag in assets.places:
            continue
        own = pictures_for(refs, tag, shot.episode)
        cited = _cited(len(pictures) + framed, len(own))
        pictures += own
        if tag in assets.places:
            intro.append(f"The setting is the place in {cited}.")
            continue
        if tag not in assets.characters:
            intro.append(f"The {_thing(tag)} is the one in {cited}.")
            continue
        person = _person(own, assets)
        if named:
            who = f"The {person} from {cited} is {_name(tag)}"
        else:  # "A 20-year-old woman walks off", which a name would make a second person
            who = f"The {person} in this shot is the one from {cited}"
        if tag in speakers:
            who += f" and speaks with the voice from <AUDIO_{speakers.index(tag)}>"
        intro.append(f"{who}.")

    sound = f"Sound: {shot.audio.rstrip('.')}."
    if not shot.has_dialogue:
        sound += " No one speaks."
    look = [LIPS, assets.style] if lines else [assets.style]
    if re.match(r"Flashback\b", words):
        if assets.flashback:
            look.append(assets.flashback)
        else:
            problems.append("is a flashback, and assets.md has no flashback block")

    said = f"{words}\n\n{sound}"
    text = "\n\n".join([" ".join(intro), said, " ".join(look)])
    if "*" in text:
        problems.append("has an asterisk left in its prompt. A note is written *(like this)*")
    if len(text) > MAX_PROMPT:
        problems.append(f"has a prompt of {len(text)} characters, over {MAX_PROMPT}")
    if shot.seconds != int(shot.seconds):
        problems.append(f"runs {shot.seconds:g} seconds, and a clip is whole seconds")
    if problems:
        raise ParseError([Problem(shot.line, f"{shot.id} {p}") for p in problems])
    return ShotPrompt(text, tuple(pictures), speakers, tuple(lines), notes, said)


def write_still(
    shot: Shot, assets: Assets, refs: Refs, framed: bool, words: str | None = None
) -> tuple[str, list[str]]:
    """What the image model is sent for a shot's opening still, and the pictures it cites.

    With `framed`, <IMAGE_0> is a frame of an earlier shot in the same place, and stands for it.
    Spoken words are left out, since an image model writes them on the picture.

    `words` say what the still shows. Without them it is told the whole shot, and may draw any
    moment of it. Only the people they name are cited, since one who is cited is drawn.
    """
    flashback = re.match(r"Flashback\b", _without_notes(shot.prompt))
    if words is not None:
        shot = replace(shot, prompt=words, refs=_only_named(shot.refs, words, assets.characters))
    unquoted, _ = _spoken(shot, _without_notes(shot.prompt), _names(assets), [])
    named = any(re.search(rf"\b{name}\b", unquoted) for name in _names(assets))
    tags = [tag for tag in shot.refs if not (framed and tag in assets.places)]
    # Everyone's face, then what they wear, then their other views, while there is room.
    views = {}
    for tag in tags:
        own = list(pictures_for(refs, tag, shot.episode))
        views[tag] = [*own[:1], *own[:0:-1]]
    ranked = [(t, p) for r in zip_longest(*views.values()) for t, p in zip(tags, r, strict=True)]
    room = [(t, p) for t, p in ranked if p][: MAX_SOURCES - framed]

    intro, pictures = [], []
    if framed:
        intro.append(
            "This is the same place as <IMAGE_0>, in the same light, seen from a new angle."
            " People in it wear the same clothes."
        )
    for tag in tags:
        own = [p for t, p in room if t == tag]
        if not own:
            continue
        cited = _cited(len(pictures) + framed, len(own))
        pictures += own
        if tag in assets.places:
            intro.append(f"The setting is the place in {cited}.")
        elif tag not in assets.characters:
            intro.append(f"The {_thing(tag)} is the one in {cited}.")
        elif named:
            intro.append(f"The {_person(own, assets)} in {cited} is {_name(tag)}.")
        else:
            intro.append(f"The {_person(own, assets)} is the one in {cited}.")
    moment = "One photograph:"
    if words is None:
        moment = "One photograph, of the first moment of this shot, before anyone speaks:"
    look = [assets.style]
    if assets.flashback and flashback:
        look.append(assets.flashback)
    shown = re.sub(r"\s+", " ", unquoted).strip()
    return "\n\n".join([" ".join(intro), f"{moment} {shown}", " ".join(look)]), pictures


def _only_named(refs: tuple[str, ...], words: str, characters: frozenset[str]) -> tuple[str, ...]:
    """A shot's refs without the characters the words leave out, or all if they name no one."""
    people = [tag for tag in refs if tag in characters]
    full = {_name(tag).lower() for tag in people}
    called: dict[str, list[str]] = {}
    for tag in people:
        name = _name(tag).lower()
        short = name.split()[-1]  # OLD-JOEL is also Joel, unless JOEL is here too
        for each in {name} if short in full else {name, short}:
            called.setdefault(each, []).append(tag)
    longest_first = "|".join(sorted(map(re.escape, called), key=len, reverse=True))
    found = re.findall(rf"\b({longest_first})\b", words.lower()) if called else []
    named = {tag for name in found for tag in called[name]}
    return tuple(tag for tag in refs if not named or tag in named or tag not in people)


def _cited(first: int, count: int) -> str:
    return _listed([f"<IMAGE_{first + i}>" for i in range(count)])


def _without_notes(words: str) -> str:
    notes = rf"(?:\s*{NOTE.pattern})+"
    words = re.sub(rf"{notes}(?=[.,;:!?])", "", words)
    return re.sub(rf"{notes}\s*", " ", words).strip()


def _spoken(
    shot: Shot, words: str, names: dict[str, list[str]], problems: list[str]
) -> tuple[str, list[tuple[str, str]]]:
    """The words outside quotes, and each quoted line with who says it.

    Whoever is named first in a line's sentence says it, or in the nearest sentence before
    that names anyone. "Mara's hands" names no one.
    """
    parts = QUOTE.split(words)  # every second part was in quotes
    unquoted = " ".join(parts[::2])
    if len(parts) % 2 == 0:
        problems.append("has a quotation mark without its partner")
        return unquoted, []
    if shot.has_dialogue and len(parts) == 1:
        problems.append("has dialogue in its audio line and no quoted words")
    if not shot.has_dialogue and len(parts) > 1:
        problems.append("has quoted words, and its audio line does not say dialogue")
        return unquoted, []

    longest_first = "|".join(sorted(map(re.escape, names), key=len, reverse=True))
    named = re.compile(rf"\b({longest_first})\b(?!['’]s)")
    people = [tag for tag in shot.refs if tag in {t for tags in names.values() for t in tags}]
    lines: list[tuple[str, str]] = []
    name = None
    for i, part in enumerate(parts):
        if i % 2 == 0:
            for sentence in SENTENCE.split(part):
                if longest_first and (found := named.search(sentence)):
                    name = found[1]
            continue
        here = [tag for tag in people if name is None or tag in names[name]]
        if len(here) == 1:
            lines.append((here[0], part))
        elif name and not here:
            problems.append(f'has {name} say "{part}", and {name} is not in its Refs')
        else:
            problems.append(f'does not say who says "{part}"')
    return unquoted, lines


def _names(assets: Assets) -> dict[str, list[str]]:
    """Characters by the name scripts use. JOEL-40 and JOEL-60 are both Joel."""
    names: dict[str, list[str]] = {}
    for tag in sorted(assets.characters):
        names.setdefault(_name(tag), []).append(tag)
    return names


def _name(tag: str) -> str:
    return re.sub(r"-\d+$", "", tag).replace("-", " ").title()


def _person(pictures: tuple[str, ...], assets: Assets) -> str:
    """Woman or man, as assets.md describes them."""
    found = (PERSON.search(assets.pictures[name].prompt) for name in pictures)
    return next((match[1] for match in found if match), "person")


def _thing(tag: str) -> str:
    """A place or prop in words: CHURCH-EXT is a church exterior."""
    words = tag.lower().split("-")
    return " ".join({"ext": "exterior", "int": "interior"}.get(w, w) for w in words)


def _listed(items: list[str]) -> str:
    return " and ".join(filter(None, [", ".join(items[:-1]), items[-1]]))
