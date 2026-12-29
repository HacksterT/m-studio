"""Render an episode's shots, and record which take of each is used.

takes/<shot>/<n>.json         what take n is, written as soon as its request is accepted
takes/<shot>/<n>.mp4          take n
takes/drafts/<shot>/          the same for drafts, which are never picked
picks.json                    which take each shot uses, and where media-services keeps it

spend.jsonl decides what has been paid for, and not these files, which git does not keep. So a
stop at any point, or a fresh checkout, finds its clips again and pays for none of them twice.
"""

import fcntl
import json
import re
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from itertools import zip_longest
from pathlib import Path

from mstudio.approvals import plan_scope, require_approval
from mstudio.files import read_picks, write, write_json, write_picks
from mstudio.media import ENDED, VIDEO_RESOLUTION, Media, MediaError, MediaOff, Prices
from mstudio.problem import ParseError, StudioError
from mstudio.prompt import ShotPrompt, write_prompt
from mstudio.refs import Gallery
from mstudio.series import (
    SERIES_DIR,
    Plan,
    ShotPlan,
    episode_dir,
    plan_episode,
    read_cast,
    read_voices,
)
from mstudio.spend import Budget, Entry, dollars
from mstudio.starts import Start, start_of

AT_ONCE = 3
EVERY = 5  # seconds between looks at the clips in flight
WAIT = 30 * 60  # and how long to go on looking. A clip takes one to three minutes
DRAFT_RESOLUTION = "480p"
DRAFT_TAKES = 1

WHAT = re.compile(r"^(clip|draft) (\S+) take (\d+)$")  # as written in spend.jsonl

Say = Callable[[str], None]


@dataclass(frozen=True)
class Take:
    number: int
    clip: Path | None  # None if there is no file: not finished, withheld or lost
    note: dict  # its .json


@dataclass(frozen=True)
class Reel:
    """One episode's takes on disk."""

    folder: Path  # the episode's own

    def path(self, shot: str, number: int, suffix: str, draft: bool = False) -> Path:
        takes = self.folder / "takes"
        return (takes / "drafts" if draft else takes) / shot / f"{number}{suffix}"

    def takes(self, shot: str, draft: bool = False) -> list[Take]:
        folder = self.path(shot, 0, "", draft).parent
        notes = sorted(folder.glob("*.json"), key=lambda p: int(p.stem))
        return [
            Take(int(p.stem), clip if (clip := p.with_suffix(".mp4")).is_file() else None, _read(p))
            for p in notes
        ]

    def note(self, shot: str, number: int, draft: bool = False) -> dict:
        return _read(self.path(shot, number, ".json", draft))

    def picks(self) -> dict[str, dict]:
        return read_picks(self.folder)


@dataclass(frozen=True)
class Ready:
    """A shot and what would be sent for it, or why it cannot be."""

    plan: ShotPlan
    prompt: ShotPrompt | None
    voices: tuple[str, ...]  # ids, in <AUDIO_n> order
    problems: tuple[str, ...]
    start: Start | None = None  # the frame it opens on

    @property
    def pictures(self) -> tuple[str, ...]:
        """The references it is sent, apart from its first frame."""
        return self.prompt.pictures if self.prompt else self.plan.pictures

    def is_old(self, note: dict) -> bool:
        """Whether a take was made from other words, pictures or first frame than it has now."""
        if not self.prompt or not note.get("prompt"):
            return False
        return (
            self.prompt.said not in note["prompt"]
            or set(note.get("pictures") or self.pictures) != set(self.pictures)
            or note.get("start") != (self.start.name if self.start else None)
        )

    @property
    def id(self) -> str:
        return self.plan.shot.id

    @property
    def seconds(self) -> int:
        return int(self.plan.shot.seconds)


@dataclass
class Job:
    """One take on its way."""

    shot: Ready
    number: int
    request_id: str | None = None  # None until it is sent
    looks: int = 0


@dataclass
class Work:
    """What a shot still needs."""

    resume: list[Job] = field(default_factory=list)  # paid for, and not here yet
    new: list[Job] = field(default_factory=list)  # to pay for
    remarks: list[str] = field(default_factory=list)  # takes that need a person


@dataclass(frozen=True)
class Shoot:
    """One run of the command: an episode, some of its shots, finals or drafts."""

    plan: Plan
    shots: tuple[Ready, ...]
    draft: bool
    again: bool  # one more take of each, whatever is there
    reel: Reel
    gallery: Gallery
    budget: Budget

    @property
    def resolution(self) -> str:
        return DRAFT_RESOLUTION if self.draft else VIDEO_RESOLUTION

    def planned(self, shot: Ready) -> int:
        return DRAFT_TAKES if self.draft else shot.plan.takes

    def what(self, shot: str, number: int) -> str:
        return f"{'draft' if self.draft else 'clip'} {shot} take {number}"

    def missing(self, shots: list[Ready]) -> list[str]:
        """Pictures these shots need that are not chosen."""
        needed = dict.fromkeys(p for shot in shots for p in shot.pictures)
        return [name for name in needed if not self.gallery.chosen(name)]

    def price(self, shot: Ready, prices: Prices) -> float:
        pictures = len(shot.pictures) + (shot.start is not None)
        return prices.clip(shot.seconds, pictures, resolution=self.resolution)

    def work(self) -> dict[str, Work]:
        """What each shot still needs, by its id."""
        paid = self._paid()
        return {shot.id: self._work(shot, paid.get(shot.id, {})) for shot in self.shots}

    def _work(self, shot: Ready, paid: dict[int, list[Entry]]) -> Work:
        work = Work()
        more = f"mstudio shoot {self.plan.name}{' --draft' if self.draft else ''} --again {shot.id}"
        used, withheld = 0, False
        for number, entries in paid.items():
            last = entries[-1]
            note = self.reel.note(shot.id, number, self.draft)
            here = note and self.reel.path(shot.id, number, ".mp4", self.draft).is_file()
            name = f"{shot.id} take {number}"
            if last.status == "rejected":
                # Not a take to count, but the same words would only be withheld again.
                sent = note.get("prompt")
                withheld |= not shot.prompt or sent in (None, shot.prompt.text)
                continue
            used += 1
            if last.status == "failed":
                if len([e for e in entries if e.status == "failed"]) < 2:
                    work.new.append(Job(shot, number))
                else:
                    work.remarks.append(f"{name} failed twice, uncharged. Try again with: {more}")
            elif last.status == "expired" or note.get("status") == "gone":
                work.remarks.append(
                    f"{name} was paid for and its file lost. Pay again with: {more}"
                )
            elif last.request_id and not here:
                work.resume.append(Job(shot, number, last.request_id))
            elif not last.request_id:
                work.remarks.append(
                    f"{name} was sent and its answer lost, so it was not sent again. It may have"
                    f" been charged. Look in media-services, or pay for another with: {more}"
                )
        if self.again:
            work.new, work.remarks = [Job(shot, self._next(shot, paid))], []
        elif withheld:
            work.new = []
            work.remarks.append(
                f"{shot.id} was withheld by moderation, so no more of it is rendered. Change its"
                f" words, or pay for another try with: {more}"
            )
        else:
            first = self._next(shot, paid)
            short = max(0, self.planned(shot) - used)
            work.new += [Job(shot, n) for n in range(first, first + short)]
        return work

    def _next(self, shot: Ready, paid: dict[int, list[Entry]]) -> int:
        here = [t.number for t in self.reel.takes(shot.id, self.draft)]
        picked = 0 if self.draft else self.reel.picks().get(shot.id, {}).get("take", 0)
        return max([0, picked, *here, *paid]) + 1

    def _paid(self) -> dict[str, dict[int, list[Entry]]]:
        """Requests that were sent and not refused, by shot and take."""
        kind = "draft" if self.draft else "clip"
        paid: dict[str, dict[int, list[Entry]]] = {}
        for entry in self.budget.entries():
            match = WHAT.match(entry.what)
            if match and match[1] == kind and entry.status not in ("refused", "not sent"):
                paid.setdefault(match[2], {}).setdefault(int(match[3]), []).append(entry)
        return paid


def prepare(
    episode: str,
    only: tuple[str, ...] = (),
    again: tuple[str, ...] = (),
    draft: bool = False,
    root: Path = SERIES_DIR,
) -> Shoot:
    """Read everything a run needs. Sends nothing."""
    plan = plan_episode(episode, root)
    folder = episode_dir(episode, root)
    series = episode.split("/")[0]
    cast = read_cast(series, root)
    voices = read_voices(series, cast, root)
    wanted = again or only
    known = [p.shot.id for p in plan.shots]
    if unknown := [shot for shot in wanted if shot not in known]:
        raise StudioError(f"{episode} has no shot {', '.join(unknown)}. It has: {', '.join(known)}")

    script = f"{(folder / 'script.md').relative_to(root.parent)}"
    shots = []
    for p in plan.shots:
        if wanted and p.shot.id not in wanted:
            continue
        start = start_of(folder, plan, p.shot.id)
        try:
            prompt = write_prompt(p.shot, cast.assets, cast.refs, framed=start is not None)
            problems = []
        except ParseError as e:
            prompt, problems = None, [f"{script}:{x.line}: {x.message}" for x in e.problems]
        speakers = prompt.speakers if prompt else ()
        problems += [
            f"{script}:{p.shot.line}: {tag} speaks in {p.shot.id} and has no voice in voices.json"
            for tag in speakers
            if tag not in voices
        ]
        ids = tuple(voices.get(tag, "") for tag in speakers)
        shots.append(Ready(p, prompt, ids, tuple(problems), start))
    return Shoot(
        plan=plan,
        shots=tuple(shots),
        draft=draft,
        again=bool(again),
        reel=Reel(folder),
        gallery=Gallery(folder.parent.parent),
        budget=Budget(plan_scope(episode, root)),
    )


def shoot(run: Shoot, media: Media, say: Say) -> None:
    """Render what is still needed, and copy every finished clip here.

    A refusal or a lost answer stops anything new from being sent. The clips already on their
    way are waited for first, since they are paid for.
    """
    with _alone(run.reel.folder):
        work = run.work()
        for shot in run.shots:
            if shot.problems:
                work[shot.id].new = []
            elif shot.start and shot.start.waits and work[shot.id].new:
                if run.again:
                    raise StudioError(f"{shot.id} cannot start: {shot.start.waits}")
                say(f"{shot.id} is left for later: {shot.start.waits}")
                work[shot.id].new = []
        needing = [shot for shot in run.shots if work[shot.id].new]
        if missing := run.missing(needing):
            series = run.gallery.folder.name
            raise StudioError(
                f"not chosen yet, so nothing was sent: {', '.join(missing)}\n"
                f"Make or fetch them with: mstudio refs make {series}"
                f" --episode {run.plan.episode.number}"
            )
        # One take of every shot before a second of any, so a limit reached half way leaves
        # something of each.
        rounds = zip_longest(*(w.new for w in work.values()))
        new = [job for jobs in rounds for job in jobs if job]
        crew = _Crew(run, media, say)
        try:
            crew.render(new, [job for w in work.values() for job in w.resume])
        finally:
            _sum_up(run, say)
    if problems := [p for shot in run.shots for p in shot.problems]:
        raise StudioError("\n".join(["Not rendered:", *problems]))


@dataclass
class _Crew:
    run: Shoot
    media: Media
    say: Say
    uploads: dict[Path, str] = field(default_factory=dict)  # file ids expire: one run only

    def render(self, queue: list[Job], active: list[Job]) -> None:
        stopped: StudioError | None = None
        while queue or active:
            while queue and len(active) < AT_ONCE:
                job = queue.pop(0)
                try:
                    if self._submit(job):
                        active.append(job)
                    else:
                        queue = [j for j in queue if j.shot is not job.shot]
                except StudioError as e:
                    stopped, queue = e, []
            if not active:
                break
            time.sleep(EVERY)
            for job in list(active):
                ending = self._look(job)
                if ending is None:
                    continue
                active.remove(job)
                if ending == "failed" and not stopped and self._failures(job) < 2:
                    self.say(f"{_name(job)}  failed, uncharged. Trying once more")
                    queue.insert(0, Job(job.shot, job.number))
                elif ending == "rejected":
                    queue = [j for j in queue if j.shot is not job.shot]
        if stopped:
            raise stopped

    def _submit(self, job: Job) -> bool:
        """Send one take. False if it was refused, which costs nothing."""
        run, shot = self.run, job.shot
        require_approval(run.budget.scope)  # before the uploads, though those are free
        pictures = [self._upload(run.gallery.chosen(name)) for name in shot.prompt.pictures]
        first = self._upload(shot.start.picture) if shot.start else None
        try:
            answer = self.media.submit_clip(
                run.budget,
                run.what(shot.id, job.number),
                shot.prompt.text,
                shot.seconds,
                pictures=pictures,
                voices=list(shot.voices),
                resolution=run.resolution,
                first_frame=first,
            )
        except MediaError as e:
            if e.status is None or e.status >= 500:
                raise
            self.say(f"{_name(job)}  refused, uncharged: {e.detail}")
            return False
        job.request_id = answer["request_id"]
        self._write_note(
            job,
            request_id=job.request_id,
            status="pending",
            prompt=shot.prompt.text,
            pictures=list(shot.prompt.pictures),
            start=shot.start.name if shot.start else None,
            voices=dict(zip(shot.prompt.speakers, shot.voices, strict=True)),
            seconds=shot.seconds,
            resolution=run.resolution,
        )
        self.say(f"{_name(job)}  sent")
        return True

    def _look(self, job: Job) -> str | None:
        """Ask after a clip and copy it if it is done. Returns how it ended, or None if it has not.

        An answer that cannot be had is asked for again, since the clip may be fine.
        """
        job.looks += 1
        why = "media-services still says it is rendering"
        try:
            answer = self.media.clip_status(self.run.budget, job.request_id)
            status = answer.get("status")
            if status in ENDED:
                return self._finish(job, status, answer)
        except MediaOff:
            raise
        except MediaError as e:
            why = e.detail
        if job.looks * EVERY < WAIT:
            return None
        self.say(
            f"{_name(job)}  not finished after {WAIT // 60} minutes: {why}. It counts at its"
            " estimate. Run this again to look for it"
        )
        return "late"

    def _finish(self, job: Job, status: str, answer: dict) -> str:
        url, cost, error = answer.get("url"), answer.get("cost_usd"), answer.get("error")
        clip = None
        if status == "done":
            clip = self._download(url)
            if clip is None:
                status, error = "gone", "its file is no longer in media-services"
        # The clip goes first: a take whose note says done has its file.
        if clip is not None:
            write(self._path(job, ".mp4"), clip)
        note = {"prompt": answer.get("prompt")} | self.run.reel.note(
            job.shot.id, job.number, self.run.draft
        )
        note |= {
            "request_id": job.request_id,
            "status": status,
            "run_id": answer.get("run_id"),
            "url": url,
            "cost_usd": 0.0 if status == "failed" else cost,
            "error": error,
        }
        self._write_note(job, **note)
        price = "cost not known" if cost is None else dollars(cost)
        if status == "done":
            self.say(f"{_name(job)}  done, {price}")
        elif status == "rejected":
            self.say(f"{_name(job)}  withheld by moderation, {price}: {error or 'no reason given'}")
        elif status == "failed":
            self.say(f"{_name(job)}  failed: {error or 'no reason given'}")
        else:
            self.say(f"{_name(job)}  paid for, {price}, and lost: {error or 'no reason given'}")
        return status

    def _download(self, url: str | None) -> bytes | None:
        """The clip, or None if media-services no longer has it."""
        if not url or not url.startswith("/"):
            return None
        try:
            return self.media.download(url)
        except MediaError as e:
            if e.status == 404:
                return None
            raise

    def _failures(self, job: Job) -> int:
        what = self.run.what(job.shot.id, job.number)
        return sum(e.what == what and e.status == "failed" for e in self.run.budget.entries())

    def _upload(self, picture: Path) -> str:
        if picture not in self.uploads:
            self.uploads[picture] = self.media.upload_clip_picture(picture)
        return self.uploads[picture]

    def _path(self, job: Job, suffix: str) -> Path:
        return self.run.reel.path(job.shot.id, job.number, suffix, self.run.draft)

    def _write_note(self, job: Job, **note: object) -> None:
        write_json(self._path(job, ".json"), note)


def pick(episode: str, shot: str, number: int, say: Say, root: Path = SERIES_DIR) -> None:
    """Choose the take a shot uses."""
    plan = plan_episode(episode, root)
    known = [p.shot.id for p in plan.shots]
    if shot not in known:
        raise StudioError(f"{episode} has no shot {shot}. It has: {', '.join(known)}")
    reel = Reel(episode_dir(episode, root))
    takes = {t.number: t for t in reel.takes(shot) if t.clip}
    if number not in takes:
        have = ", ".join(map(str, takes)) or "none yet"
        raise StudioError(f"{shot} has no take {number} to use. It has: {have}")
    note = takes[number].note
    entry = {"take": number, "run_id": note.get("run_id"), "url": note.get("url")}
    write_picks(reel.folder, reel.picks() | {shot: entry})
    say(f"{shot} is take {number}")


def _sum_up(run: Shoot, say: Say) -> None:
    """What is here, and what needs a person."""
    run = replace(run, again=False)
    remarks = [r for w in run.work().values() for r in w.remarks]
    here = sum(1 for s in run.shots for t in run.reel.takes(s.id, run.draft) if t.clip)
    kind = ("draft" if run.draft else "take") + ("" if here == 1 else "s")
    say(f"\n{run.plan.name}: {here} {kind} here, {sum(map(run.planned, run.shots))} planned")
    for remark in remarks:
        say(remark)
    if here:
        say(f"Look with: mstudio takes {run.plan.name}")
        if not run.draft:
            say(f"Choose with: mstudio pick {run.plan.name} {run.shots[0].id} <number>")


@contextmanager
def _alone(folder: Path) -> Iterator[None]:
    """One run at a time for an episode, since two would both pay for the same take."""
    path = folder / "takes" / ".lock"
    path.parent.mkdir(exist_ok=True)
    with path.open("w") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise StudioError("this episode is already being rendered by another command") from None
        yield


def _name(job: Job) -> str:
    return f"{job.shot.id} take {job.number}"


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text("utf-8")) if path.is_file() else {}
    except ValueError:
        raise StudioError(f"{path} is damaged. Delete it, and shoot will write it again") from None
