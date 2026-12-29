"""What often goes wrong with a shot's words, said before it is paid for. Pure functions.

These warn and never block. Each was tried on the takes and scripts of a real season first. A
count of movements was too, and is not here: it was no higher in takes that were rejected.
"""

import re

from mstudio.prompt import NOTE
from mstudio.script import Shot

PACE = 3  # words a second, as acted lines ran in real clips
PAUSE = 0.4  # seconds between two lines

SAID = re.compile(r'["“]([^"“”]*)["”]')
LEAVES = re.compile(
    r"\b(?:walk|go|head|leave|run|hurry|hurrie|step|storm)(?:s|es)?"
    r" (?:away|off|out|back|inside|outside)\b(?P<rest>[^.!?]*)",
    re.IGNORECASE,
)
WHERE = re.compile(
    r"\b(?:to|towards?|through|into|from|past|down|onto|across|up|along|out of|by|off \w+)\b",
    re.IGNORECASE,
)
WRITING = re.compile(
    r"\b(?:handwrit\w+|writing|written|notes?|letters?|receipts?|tickets?|labels?|headlines?"
    r"|text messages?|screens?)\b",
    re.IGNORECASE,
)
UNREAD = re.compile(r"\b(?:blank|blur\w*|(?:out of|soft) focus|unreadable|illegible)\b", re.I)


def cautions(shot: Shot) -> list[str]:
    """What is worth a look in a shot's words, each said with what to do about it."""
    words = NOTE.sub(" ", shot.prompt)
    lines, unsaid = SAID.findall(words), SAID.sub(" ", words)
    if re.search(r"\bscreen door", unsaid, re.IGNORECASE):  # its mesh shows no writing
        unsaid = re.sub(r"\bscreens?\b", " ", unsaid, flags=re.IGNORECASE)
    found = []
    count = sum(len(line.split()) for line in lines)
    needs = count / PACE + PAUSE * max(0, len(lines) - 1)
    if needs > shot.seconds:
        found.append(
            f"Its {count} spoken words need about {needs:.0f} seconds, and the shot is"
            f" {shot.seconds:g}. Cut words, or make it longer"
        )
    for match in LEAVES.finditer(unsaid):
        if not WHERE.search(match[0]):
            said = " ".join(match[0].split()[:2]).strip(",;:")
            found.append(f"“{said}” does not say where to. Name the way: a door, a path, a side")
    if (match := WRITING.search(unsaid)) and not UNREAD.search(unsaid):
        found.append(
            f"“{match[0]}” may be drawn with made-up writing. Say it is blank or out of focus,"
            " and add the words in the cut"
        )
    return list(dict.fromkeys(found))
