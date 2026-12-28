"""Make a series' cast pictures, and record which take of each was chosen.

refs/takes/<NAME>/<n>.json   what take n was made from, written as soon as it is paid for
refs/takes/<NAME>/<n>.png    take n
refs/<NAME>.png              the chosen one, which shots and other pictures use
picks.json                   which take that is, and where media-services keeps it

A picture made from another waits until that one is chosen, so a cast is made in rounds:
`refs make`, look, `refs pick`, `refs make` again.
"""

import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from mstudio.approvals import refs_scope, require_approval
from mstudio.assets import Assets, with_sources
from mstudio.media import Media, MediaError, picture_suffix
from mstudio.problem import StudioError
from mstudio.series import SERIES_DIR, Cast, plan_episode, read_cast, series_dir
from mstudio.spend import Budget, dollars

TAKES = 4
SUFFIXES = (".png", ".jpg", ".webp")

Say = Callable[[str], None]


@dataclass(frozen=True)
class Take:
    number: int
    note: Path  # its .json
    picture: Path | None  # None if it is paid for and not copied here yet


@dataclass(frozen=True)
class Gallery:
    """The pictures of one series on disk."""

    folder: Path  # the series' own

    @property
    def refs(self) -> Path:
        return self.folder / "refs"

    def chosen(self, name: str) -> Path | None:
        return _picture(self.refs, name)

    def takes(self, name: str) -> list[Take]:
        folder = self.refs / "takes" / name
        notes = sorted(folder.glob("*.json"), key=lambda p: int(p.stem))
        return [Take(int(p.stem), p, _picture(folder, p.stem)) for p in notes]

    def has_picture(self, name: str) -> bool:
        return any(t.picture for t in self.takes(name))

    def picks(self) -> dict[str, dict]:
        path = self.folder / "picks.json"
        try:
            return json.loads(path.read_text("utf-8")) if path.is_file() else {}
        except ValueError:
            raise StudioError(f"{path} is damaged. Restore it from the series' own repo") from None

    def choose(self, name: str, data: bytes) -> None:
        """Put a picture in place as the chosen one, in place of any other."""
        old = self.chosen(name)
        new = self.refs / f"{name}{picture_suffix(data)}"
        _write(new, data)
        if old and old != new:
            old.unlink()


def needed(series: str, episode: int, cast: Cast, root: Path = SERIES_DIR) -> tuple[str, ...]:
    """The pictures an episode's shots use and those they are made from, sources first."""
    plan = plan_episode(f"{series}/s01e{episode:02d}", root)
    return with_sources(cast.refs, (p for shot in plan.shots for p in shot.pictures))


def prompt_for(name: str, assets: Assets, source: str | None) -> str:
    """What is sent: who it is, the words in assets.md, then the [STYLE] block."""
    who = ["The person is the one in <IMAGE_0>."] if source else []
    return " ".join([*who, assets.pictures[name].prompt, assets.style])


def make(
    series: str,
    media: Media,
    say: Say,
    episode: int | None = None,
    again: tuple[str, ...] = (),
    root: Path = SERIES_DIR,
) -> None:
    """Make what an episode still needs, or four more takes of the pictures in `again`.

    Stops at the first refusal or failure. Everything made before it is kept, and running this
    again carries on from there.
    """
    cast = read_cast(series, root)
    gallery = Gallery(series_dir(series, root))
    maker = _Maker(cast, gallery, Budget(refs_scope(series, root)), media, say)
    if again:
        for name in again:
            _known(name, cast)
            source = cast.refs.sources.get(name)
            if source and not gallery.chosen(source):
                raise StudioError(f"{name} is made from {source}, which is not chosen yet")
        for name in again:
            maker.make(name)
        say(f"\nCompare them with: mstudio refs sheet {series}")
        return

    names = needed(series, episode, cast, root)
    to_choose, waiting, unsure, gone = [], {}, [], []
    for name in names:
        source = cast.refs.sources.get(name)
        if gallery.chosen(name):
            continue
        if gallery.takes(name):
            maker.collect(name)
            (to_choose if gallery.has_picture(name) else gone).append(name)
        elif name in gallery.picks():
            maker.restore(name)
        elif maker.may_exist(name):
            unsure.append(name)
        elif source and not gallery.chosen(source):
            waiting.setdefault(source, []).append(name)
        else:
            maker.make(name)
            to_choose.append(name)

    chosen = sum(1 for name in names if gallery.chosen(name))
    say(f"\nEpisode {episode}: {chosen} of {len(names)} pictures chosen")
    if to_choose:
        say(f"Ready to choose: {', '.join(to_choose)}")
    for source, held in waiting.items():
        say(f"Waiting for {source} to be chosen: {', '.join(held)}")
    for name in unsure:
        say(
            f"{name} was asked for and its answer was lost, so it was not asked for again. Look in"
            f" media-services, or pay for more with: mstudio refs make {series} --again {name}"
        )
    for name in gone:
        say(
            f"No take of {name} is left. Pay for more with:"
            f" mstudio refs make {series} --again {name}"
        )
    if to_choose:
        say(f"Look with: mstudio refs sheet {series}")
        say(f"Choose with: mstudio refs pick {series} {to_choose[0]} <number>")


def pick(series: str, name: str, number: int, say: Say, root: Path = SERIES_DIR) -> None:
    """Choose a take: copy it into place and record it in picks.json."""
    cast = read_cast(series, root)
    _known(name, cast)
    gallery = Gallery(series_dir(series, root))
    takes = {t.number: t for t in gallery.takes(name)}
    take = takes.get(number)
    if take is None or take.picture is None:
        have = ", ".join(str(n) for n, t in takes.items() if t.picture) or "none yet"
        raise StudioError(f"{name} has no take {number}. It has: {have}")

    picks = gallery.picks()
    old = gallery.chosen(name)
    data = take.picture.read_bytes()
    before = old.read_bytes() if old else None
    if before is not None:
        here = {n: t.picture.read_bytes() for n, t in takes.items() if t.picture}
        recorded = picks.get(name, {}).get("take")
        # One fetched back into a fresh checkout matches no take here, and is still ours.
        ours = before in here.values() or (recorded is not None and recorded not in here)
        if not ours:
            raise StudioError(f"{old} was put there by hand. Move it away before choosing a take")

    note = json.loads(take.note.read_text("utf-8"))
    picks[name] = {"take": number, "run_id": note["run_id"], "url": note["url"]}
    gallery.choose(name, data)
    _write_json(gallery.folder / "picks.json", dict(sorted(picks.items())))
    say(f"{name} is take {number}")
    if before is not None and before != data:
        made = [n for n, s in cast.refs.sources.items() if s == name and gallery.takes(n)]
        if made:
            say(f"Made from the earlier choice, so look at them again: {', '.join(made)}")


@dataclass
class _Maker:
    cast: Cast
    gallery: Gallery
    budget: Budget
    media: Media
    say: Say
    uploads: dict[Path, str] = field(default_factory=dict)  # file ids expire: one run only

    def make(self, name: str) -> None:
        """Pay for four takes and copy them here."""
        require_approval(self.budget.scope)  # before the upload, though that is free
        source = self.cast.refs.sources.get(name)
        prompt = prompt_for(name, self.cast.assets, source)
        references = [self._upload(self.gallery.chosen(source))] if source else []
        answer = self.media.generate_images(
            self.budget, _what(name), prompt, TAKES, references=references
        )
        images, cost = answer["images"], answer.get("cost_usd")
        # Past the recorded choice too: in a fresh checkout its takes are not here to count.
        used = [t.number for t in self.gallery.takes(name)]
        used.append(self.gallery.picks().get(name, {}).get("take", 0))
        first = max(used) + 1
        for n, image in enumerate(images, start=first):
            note = {
                "run_id": answer.get("run_id"),
                "url": image["url"],
                "prompt": prompt,
                "from": source,
                "cost_usd": None if cost is None else round(cost / len(images), 6),
            }
            _write_json(self.gallery.refs / "takes" / name / f"{n}.json", note)
        self.collect(name)
        price = "cost not known" if cost is None else dollars(cost)
        self.say(f"{name}  {len(images)} takes, {price}")

    def collect(self, name: str) -> None:
        """Copy any take that is paid for and not here yet."""
        for take in self.gallery.takes(name):
            if take.picture is not None:
                continue
            url = json.loads(take.note.read_text("utf-8"))["url"]
            try:
                data = self.media.download(url)
            except MediaError as e:
                if e.status != 404:
                    raise
                self.say(f"{name}  take {take.number} is gone in media-services")
                continue
            _write(take.note.with_suffix(picture_suffix(data)), data)

    def restore(self, name: str) -> None:
        """Fetch back a choice whose file is gone, as in a fresh checkout. Never pays for it."""
        try:
            self.gallery.choose(name, self.media.download(self.gallery.picks()[name]["url"]))
        except MediaError as e:
            if e.status != 404:
                raise
            raise StudioError(
                f"{name} was chosen, but its file is gone here and in media-services. Make more"
                f" with: mstudio refs make {self.budget.scope.name} --again {name}"
            ) from None
        self.say(f"{name}  fetched back, no charge")

    def may_exist(self, name: str) -> bool:
        """Whether a request for it went out and never came to a known end."""
        return any(e.what == _what(name) and not e.settled for e in self.budget.entries())

    def _upload(self, picture: Path) -> str:
        if picture not in self.uploads:
            self.uploads[picture] = self.media.upload_picture(picture)
        return self.uploads[picture]


def _what(name: str) -> str:
    return f"picture {name}"


def _known(name: str, cast: Cast) -> None:
    if name not in cast.assets.pictures:
        raise StudioError(f"assets.md has no picture called {name}")


def _picture(folder: Path, stem: str) -> Path | None:
    return next((p for s in SUFFIXES if (p := folder / f"{stem}{s}").is_file()), None)


def _write(path: Path, data: bytes) -> None:
    """Whole or not at all, so a stop half way cannot leave half a picture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(f"{path.name}.part")
    draft.write_bytes(data)
    shutil.move(draft, path)


def _write_json(path: Path, data: dict) -> None:
    _write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode())
