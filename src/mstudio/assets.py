"""Read a series' assets.md and refs.json. Pure functions: callers pass the files' text."""

import json
import re
from dataclasses import dataclass

from mstudio.problem import ParseError, Problem

CHARACTER = re.compile(r"^### ([A-Z][A-Z0-9-]*)\b")
PLATE = re.compile(r"^\*\*([A-Z][A-Z0-9-]*)\*\*$")
PICTURE = re.compile(r"^\*\*([A-Z][A-Z0-9]*(?:-[A-Za-z0-9]+)*)\*\*(?:\s+\((.+)\))?$")

MAX_PICTURES = 3  # of one character. More blurs the likeness.


@dataclass(frozen=True)
class Picture:
    name: str
    note: str | None
    prompt: str
    line: int


@dataclass(frozen=True)
class Assets:
    tags: frozenset[str]  # what a shot's Refs can name
    pictures: dict[str, Picture]
    style: str
    flashback: str | None


@dataclass(frozen=True)
class PictureRange:
    first: int
    last: int
    pictures: tuple[str, ...]


Refs = dict[str, tuple[PictureRange, ...]]


def parse_assets(text: str) -> Assets:
    """Tags, pictures with their prompts, and the blocks added to every prompt.

    A character is `### MARA`, with its pictures beneath. A location or prop is `**PORCH**`
    alone on a line outside any character, and is a tag and a picture at once.
    """
    lines = [line.strip() for line in text.split("\n")]
    tags: set[str] = set()
    pictures: dict[str, Picture] = {}
    problems: list[Problem] = []
    style = flashback = None
    character = in_style = False

    for i, line in enumerate(lines):
        if line.startswith("## "):
            character = False
            in_style = line.startswith("## [STYLE]")
        elif match := CHARACTER.match(line):
            character = True
            tags.add(match[1])
        elif match := PICTURE.match(line):
            name = match[1]
            if not character and PLATE.match(line):
                tags.add(name)
            prompt = _quote(lines, i + 1)
            if not prompt:
                problems.append(Problem(i + 1, f"{name} has no > prompt beneath it"))
            if name in pictures:
                problems.append(Problem(i + 1, f"{name} is defined twice"))
            pictures[name] = Picture(name, match[2], prompt, i + 1)
        elif in_style and line and not line.startswith(">"):
            block = _quote(lines, i + 1)
            if block and "flashback" in line.lower():
                flashback = block
            elif block:
                style = block

    if not style:
        problems.append(Problem(1, "no ## [STYLE] block"))
    if problems:
        raise ParseError(sorted(problems, key=lambda p: p.line))
    return Assets(frozenset(tags), pictures, style, flashback)


def parse_refs(text: str) -> Refs:
    """Which pictures each tag attaches, by inclusive episode range."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ParseError([Problem(e.lineno, f"is not JSON: {e.msg}")]) from None
    if not isinstance(data, dict):
        raise ParseError([Problem(1, "is not an object of tags")])

    refs: Refs = {}
    problems = []
    for tag, entries in data.items():
        try:
            refs[tag] = tuple(_range(entry) for entry in entries)
        except (KeyError, TypeError, ValueError):
            problems.append(
                Problem(
                    line_of(text, tag),
                    f'{tag} is not a list of {{"episodes": [1, 1], "pictures": ["{tag}-front"]}}',
                )
            )
    if problems:
        raise ParseError(problems)
    return refs


def check_refs(refs: Refs, assets: Assets, text: str) -> list[Problem]:
    """Every picture exists, no character has too many, and no episode has two answers."""
    problems = []
    for tag, ranges in refs.items():
        line = line_of(text, tag)
        if tag not in assets.tags:
            problems.append(Problem(line, f"{tag} is not defined in assets.md"))
        for r in ranges:
            for name in r.pictures:
                if name not in assets.pictures:
                    problems.append(
                        Problem(line_of(text, name), f"picture {name} is not defined in assets.md")
                    )
            if len(r.pictures) > MAX_PICTURES:
                problems.append(
                    Problem(line, f"{tag} has {len(r.pictures)} pictures, over {MAX_PICTURES}")
                )
        ordered = sorted(ranges, key=lambda r: r.first)
        for a, b in zip(ordered, ordered[1:], strict=False):
            if b.first <= a.last:
                problems.append(Problem(line, f"{tag} has two entries for episode {b.first}"))
    return problems


def pictures_for(refs: Refs, tag: str, episode: int) -> tuple[str, ...]:
    """The pictures a tag attaches in an episode, or none if refs.json does not say."""
    for r in refs.get(tag, ()):
        if r.first <= episode <= r.last:
            return r.pictures
    return ()


def line_of(text: str, name: str) -> int:
    """The first line of refs.json that holds a name, since JSON does not keep lines."""
    before, found, _ = text.partition(json.dumps(name, ensure_ascii=False))
    return before.count("\n") + 1 if found else 1


def _range(entry: dict) -> PictureRange:
    first, last = entry["episodes"]
    pictures = entry["pictures"]
    if type(first) is not int or type(last) is not int or not 1 <= first <= last:
        raise ValueError("episodes")
    if not isinstance(pictures, list) or not pictures:
        raise ValueError("pictures")
    if not all(isinstance(name, str) for name in pictures):
        raise ValueError("pictures")
    return PictureRange(first, last, tuple(pictures))


def _quote(lines: list[str], start: int) -> str:
    """The > block that follows, past any blank lines."""
    while start < len(lines) and not lines[start]:
        start += 1
    words = []
    while start < len(lines) and lines[start].startswith(">"):
        words.append(lines[start].removeprefix(">").strip())
        start += 1
    return " ".join(words)
