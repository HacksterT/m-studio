"""The characters as a series' bible.md describes them, for choosing faces and voices by.

Only read, and never sent anywhere. The bible is Troy's writing, so nothing in it is an error:
one without a Characters section only has nothing to show.

## Characters
### Mara Lane (lead), 35        the name first, so it can be matched to MARA
Who she is.
**Look:** how she looks.
"""

import re
from pathlib import Path


def read_characters(series: Path) -> list[dict]:
    """Each character's heading, and their paragraphs with the bold label some begin with."""
    path = series / "bible.md"
    if not path.is_file():
        return []
    section = re.search(
        r"^## Characters[ \t]*\n(.*?)(?=^#{1,2} |\Z)", path.read_text("utf-8"), re.M | re.S
    )
    if not section:
        return []
    found = []
    for part in re.split(r"^### ", section[1], flags=re.M)[1:]:
        name, _, text = part.partition("\n")
        about = []
        for paragraph in re.split(r"\n\s*\n", text.strip()):
            label, words = re.match(r"(?:\*\*(.+?):?\*\*:?)?\s*(.*)", paragraph, re.S).groups()
            if words := " ".join(words.replace("*", "").split()):
                about.append({"label": label, "words": words})
        found.append({"name": name.strip(), "about": about})
    return found


def is_described(tag: str, name: str) -> bool:
    """Whether a heading is about a tag: JOEL-40 is Joel Reyes, and not Young Joel."""
    words = re.sub(r"-\d+$", "", tag).lower().split("-")
    return re.findall(r"[^\W_]+", name.lower())[: len(words)] == words
