"""Pages for looking at takes. Plain files, opened from disk: no scripts, no outside links."""

from html import escape
from pathlib import Path
from urllib.parse import quote

from mstudio.refs import Gallery
from mstudio.series import SERIES_DIR, episode_dir, plan_episode, read_cast, series_dir
from mstudio.shoot import Reel, Take

STYLE = """
:root { color-scheme: light dark; --line: light-dark(#d5d3cd, #3d3c39);
  --soft: light-dark(#6a675f, #a3a097); --chosen: light-dark(#1f6f43, #6fcf97); }
body { font: 16px/1.5 system-ui, sans-serif; margin: 0 auto; padding: 2rem 1.25rem;
  max-width: 80rem; background: light-dark(#fbfaf8, #1b1a18); color: light-dark(#22211e, #eceae4); }
h1 { font-size: 1.5rem; margin: 0; }
section { border-top: 1px solid var(--line); margin-top: 2rem; padding-top: 1.25rem; }
h2 { font-size: 1.125rem; margin: 0; }
p { margin: .25rem 0 0; max-width: 70ch; }
.soft { color: var(--soft); }
code { font: .875rem ui-monospace, monospace; }
ol { list-style: none; margin: 1rem 0 0; padding: 0; display: grid; gap: 1rem;
  grid-template-columns: repeat(auto-fill, minmax(min(13rem, 45%), 1fr)); }
img, video, .none { display: block; box-sizing: border-box; width: 100%; aspect-ratio: 9 / 16;
  object-fit: contain; background: light-dark(#eceae5, #262522); outline: 1px solid var(--line); }
.none { padding: 1rem; color: var(--soft); }
.chosen img, .chosen video { outline: 4px solid var(--chosen); }
.chosen .number { color: var(--chosen); font-weight: 600; }
""".strip()


def write_refs_sheet(series: str, root: Path = SERIES_DIR) -> Path:
    """Every take of every cast picture, numbered, beside its prompt. Returns the page."""
    cast = read_cast(series, root)
    gallery = Gallery(series_dir(series, root))
    picks = gallery.picks()
    parts, empty = [], []
    for name in cast.pictures:
        takes = [t for t in gallery.takes(name) if t.picture]
        if not takes:
            empty.append(name)
            continue
        picture = cast.assets.pictures[name]
        chosen = picks.get(name, {}).get("take") if gallery.chosen(name) else None
        source = cast.refs.sources.get(name)
        parts.append(f"<section>\n<h2>{escape(name)}</h2>")
        if source:
            parts.append(f'<p class="soft">Made from {escape(source)}</p>')
        parts.append(f"<p>{escape(picture.prompt)}</p>")
        parts.append(f'<p class="soft"><code>mstudio refs pick {series} {name} </code>number</p>')
        parts.append("<ol>")
        for take in takes:
            src = quote(take.picture.relative_to(gallery.refs).as_posix())
            mark, label = (' class="chosen"', ", chosen") if take.number == chosen else ("", "")
            parts.append(
                f'<li{mark}><a href="{src}"><img src="{src}" loading="lazy"'
                f' alt="{escape(name)}, take {take.number}"></a>'
                f'<span class="number">{take.number}{label}</span></li>'
            )
        parts.append("</ol>\n</section>")
    if empty:
        parts.append(f"<section><h2>No takes yet</h2>\n<p>{escape(', '.join(empty))}</p></section>")

    return _write_page(gallery.refs / "sheet.html", f"{series}: cast pictures", parts)


def write_takes_page(episode: str, root: Path = SERIES_DIR) -> Path:
    """Every take of every shot, playable, beside the script's words. Returns the page."""
    plan = plan_episode(episode, root)
    reel = Reel(episode_dir(episode, root))
    picks = reel.picks()
    page = reel.folder / "takes" / "takes.html"
    parts, empty = [], []
    for shot in (p.shot for p in plan.shots):
        chosen = picks.get(shot.id, {}).get("take")
        takes = [
            _take(shot.id, take, page.parent, draft, chosen=not draft and take.number == chosen)
            for draft in (False, True)
            for take in reel.takes(shot.id, draft)
        ]
        if not takes:
            empty.append(shot.id)
            continue
        parts.append(f"<section>\n<h2>{shot.id}</h2>")
        parts.append(f'<p class="soft">{shot.seconds:g} seconds. {escape(shot.audio)}</p>')
        parts.append(f"<p>{escape(shot.prompt)}</p>")
        parts.append(f'<p class="soft"><code>mstudio pick {episode} {shot.id} </code>number</p>')
        parts += ["<ol>", *takes, "</ol>\n</section>"]
    if empty:
        parts.append(f"<section><h2>No takes yet</h2>\n<p>{', '.join(empty)}</p></section>")
    title = f"{episode}: {plan.episode.title}"
    return _write_page(page, title, parts)


def _take(shot: str, take: Take, folder: Path, draft: bool, chosen: bool) -> str:
    label = f"{'draft ' if draft else ''}{take.number}{', chosen' if chosen else ''}"
    if take.clip:
        src = quote(take.clip.relative_to(folder).as_posix())
        shown = (
            f'<video src="{src}" controls playsinline preload="metadata"'
            f' aria-label="{shot}, {label}"></video>'
        )
    else:
        why = {"rejected": "Withheld by moderation", "failed": "Failed", "pending": "Not finished"}
        words = why.get(take.note.get("status"), "Lost")
        if error := take.note.get("error"):
            words += f": {error}"
        shown = f'<div class="none">{escape(words)}</div>'
    mark = ' class="chosen"' if chosen else ""
    return f'<li{mark}>{shown}<span class="number">{label}</span></li>'


def _write_page(page: Path, title: str, parts: list[str]) -> Path:
    page.parent.mkdir(exist_ok=True)
    page.write_text(
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(title)}</title>\n<style>\n{STYLE}\n</style>\n</head>\n"
        f"<body>\n<h1>{escape(title)}</h1>\n" + "\n".join(parts) + "\n</body>\n</html>\n",
        "utf-8",
    )
    return page
