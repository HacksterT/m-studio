"""The mstudio command."""

import argparse
import sys
from datetime import datetime
from functools import partial
from pathlib import Path

from mstudio.advice import cautions
from mstudio.approvals import (
    Scope,
    check_limit,
    cut_scope,
    hashes,
    plan_scope,
    read_approval,
    refs_scope,
    write_approval,
)
from mstudio.captions import make_captions, without_captions
from mstudio.cut import cut
from mstudio.export import export
from mstudio.ffmpeg import probe
from mstudio.heard import agreement, hear_new, hear_takes
from mstudio.media import VIDEO_RESOLUTION, Media, MediaOff, Prices, estimate_plan
from mstudio.problem import StudioError
from mstudio.refs import TAKES, Gallery, make, needed, pick
from mstudio.series import (
    SERIES_DIR,
    Plan,
    check_series,
    episode_dir,
    plan_episode,
    read_cast,
)
from mstudio.server import PORT, serve
from mstudio.sheet import write_refs_sheet, write_takes_page
from mstudio.shoot import Reel, Shoot, prepare, shoot
from mstudio.shoot import pick as pick_take
from mstudio.spend import Budget, dollars
from mstudio.suggest import suggest
from mstudio.timeline import update_timeline
from mstudio.vo import make_voiceover


def main(argv: list[str] | None = None, root: Path = SERIES_DIR, media: Media | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mstudio", description="The microdrama studio.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check every script in a series")
    check.add_argument("series", help="such as sample")
    plan = commands.add_parser("plan", help="show what making an episode involves and costs")
    plan.add_argument("episode", help="such as sample/s01e01")
    approve = commands.add_parser("approve", help="Troy only: approve spending, or a finished cut")
    approve.add_argument("name", help="an episode for plan and cut, or a series for refs")
    approve.add_argument("gate", choices=["plan", "refs", "cut"])
    approve.add_argument("--budget", type=float, help="the limit in dollars, for plan and refs")
    status = commands.add_parser("status", help="show approvals, what is spent and what is left")
    status.add_argument("name", help="such as sample/s01e01, or sample for its cast pictures")
    _refs_commands(commands.add_parser("refs", help="make and choose a series' cast pictures"))
    _shoot_commands(commands)
    suggest_ = commands.add_parser("suggest", help="leave Troy a wording to look at on the page")
    suggest_.add_argument("episode")
    suggest_.add_argument("shot", help="such as E01-S02")
    suggest_.add_argument("words", help="all of the shot's words, as they would be")
    suggest_.add_argument("--why", required=True, help="one sentence")
    suggest_.add_argument("--still", action="store_true", help="for its opening still instead")
    timeline = commands.add_parser("timeline", help="write an episode's timeline, or update it")
    timeline.add_argument("episode", help="such as sample/s01e01")
    vo = commands.add_parser("vo", help="pay for the voiceover lines that have no file")
    vo.add_argument("episode")
    vo.add_argument("--again", action="append", metavar="SHOT", help="a new reading of this one")
    heard = commands.add_parser("heard", help="check what is said in each take, on this Mac")
    heard.add_argument("episode")
    captions = commands.add_parser("captions", help="time the spoken lines of the chosen takes")
    captions.add_argument("episode")
    cut_ = commands.add_parser("cut", help="join the takes, sound, words and cards into one video")
    cut_.add_argument("episode")
    export_ = commands.add_parser("export", help="copy out the cut Troy approved")
    export_.add_argument("episode")
    serve_ = commands.add_parser("serve", help="run the studio page, for this Mac only")
    serve_.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args(argv)
    if args.command == "approve" and (args.budget is None) != (args.gate == "cut"):
        parser.error("plan and refs need --budget, and cut has none")

    media = media or Media()
    try:
        if args.command == "check":
            print(show_check(args.series, root))
        elif args.command == "plan":
            made = plan_episode(args.episode, root)
            try:
                print(show_plan(made, media.prices()))
            except MediaOff as e:  # a plan is still worth reading without its prices
                print(show_plan(made))
                print(f"\nNo prices: {e}", file=sys.stderr)
        elif args.command == "approve":
            if args.gate == "cut":
                return approve_cut(args.name, root)
            return run_approve(args.name, args.gate, args.budget, root, media)
        elif args.command == "refs":
            run_refs(args, root, media)
        elif args.command == "shoot":
            run_shoot(args, root, media)
        elif args.command == "takes":
            print(write_takes_page(args.episode, root))
        elif args.command == "pick":
            pick_take(args.episode, args.shot, args.take, print, root)
        elif args.command == "suggest":
            kind = "still" if args.still else "shot"
            suggest(args.episode, args.shot, kind, args.words, args.why, root)
            print(f"Left for {args.shot}. Nothing changes until Troy uses it on the page")
        elif args.command == "timeline":
            update_timeline(args.episode, print, root)
        elif args.command == "vo":
            make_voiceover(args.episode, media, print, tuple(args.again or ()), root)
        elif args.command == "cut":
            print(cut(args.episode, print, root))
        elif args.command == "heard":
            hear_takes(args.episode, print, root)
            print(agreement(args.episode, root))
        elif args.command == "captions":
            make_captions(args.episode, print, root)
        elif args.command == "serve":
            serve(args.port)
        elif args.command == "export":
            print(export(args.episode, root))
        elif "/" in args.name:
            print(show_status(plan_scope(args.name, root)))
            print(show_shots(args.name, root))
            print(show_cut(args.name, root))
        else:
            print(show_status(refs_scope(args.name, root)))
            print(show_cast(args.name, root))
    except StudioError as e:
        print(e, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped. Run it again to carry on. What was sent is found again.", file=sys.stderr)
        return 130
    return 0


def _shoot_commands(commands: argparse._SubParsersAction) -> None:
    shoot_ = commands.add_parser("shoot", help="pay for the takes an episode still needs")
    shoot_.add_argument("episode", help="such as sample/s01e01")
    which = shoot_.add_mutually_exclusive_group()
    which.add_argument("--shots", default="", help="only these, such as E01-S02,E01-S06")
    which.add_argument("--again", action="append", metavar="SHOT", help="one more take of this one")
    shoot_.add_argument("--draft", action="store_true", help="one take of each shot at 480p")
    shoot_.add_argument("--dry-run", action="store_true", help="show what would be sent, for free")
    takes = commands.add_parser("takes", help="write a page showing every take")
    takes.add_argument("episode")
    pick_ = commands.add_parser("pick", help="choose the take a shot uses")
    pick_.add_argument("episode")
    pick_.add_argument("shot", help="such as E01-S02")
    pick_.add_argument("take", type=int, help="its number on the page")


def run_shoot(args: argparse.Namespace, root: Path, media: Media) -> None:
    only = tuple(dict.fromkeys(filter(None, (s.strip() for s in args.shots.split(",")))))
    again = tuple(dict.fromkeys(args.again or ()))
    run = prepare(args.episode, only=only, again=again, draft=args.draft, root=root)
    if not args.dry_run:
        say = partial(print, flush=True)  # it is watched for minutes, or logged
        try:
            shoot(run, media, say)
        finally:
            if not args.draft:
                hear_new(args.episode, say, root)
        return
    try:
        print(show_shoot(run, media.prices()))
    except MediaOff as e:
        print(show_shoot(run))
        print(f"\nNo prices: {e}", file=sys.stderr)


def show_shoot(run: Shoot, prices: Prices | None = None) -> str:
    """Every shot as it would be sent. The prompt is not indented, so it is exact."""
    out, total, takes = [], 0.0, 0
    works = run.work()
    for shot in run.shots:
        work = works[shot.id]
        head = f"{shot.id}  {shot.plan.shot.seconds:g}s  {len(work.new)} to render"
        takes += len(work.new)
        if prices:
            each = run.price(shot, prices)
            total += each * len(work.new)
            head += f" at {dollars(each)} each"
        out.append(head)
        out += [f"  Cannot be sent yet  {problem}" for problem in shot.problems]
        out += [f"  {remark}" for remark in work.remarks]
        out += [f"  Worth a look  {caution}" for caution in cautions(shot.plan.shot)]
        if prompt := shot.prompt:
            waiting = run.missing([shot])
            if shot.start:
                out.append(f"  <IMAGE_0>  first frame: {shot.start.waits or shot.start.name}")
            out += [
                f"  <IMAGE_{i}>  {name}{', not chosen yet' if name in waiting else ''}"
                for i, name in enumerate(prompt.pictures, start=1 if shot.start else 0)
            ]
            out += [
                f"  <AUDIO_{i}>  {tag}, {voice or 'no voice yet'}"
                for i, (tag, voice) in enumerate(zip(prompt.speakers, shot.voices, strict=True))
            ]
            out += [f'  {tag} says  "{words}"' for tag, words in prompt.lines]
            out += [f"  Left out  {note}" for note in prompt.notes]
            out += ["", prompt.text]
        out.append("")
    out.append(f"{takes} to render at {run.resolution}. Nothing was sent.")
    if prices:
        out[-1] = f"{takes} to render at {run.resolution}, {dollars(total)}. Nothing was sent."
    return "\n".join(out)


def show_shots(episode: str, root: Path) -> str:
    """Which shots have a take chosen."""
    plan, reel = plan_episode(episode, root), Reel(episode_dir(episode, root))
    picks = reel.picks()
    waiting = [p.shot.id for p in plan.shots if p.shot.id not in picks]
    out = ["", f"Takes chosen  {len(plan.shots) - len(waiting)} of {len(plan.shots)} shots"]
    for shot in waiting:
        here = sum(1 for t in reel.takes(shot) if t.clip)
        out.append(f"  {shot:<8}  {f'{here} to choose from' if here else 'no takes yet'}")
    return "\n".join(out)


def _refs_commands(refs: argparse.ArgumentParser) -> None:
    commands = refs.add_subparsers(dest="refs_command", required=True)
    make_ = commands.add_parser("make", help=f"pay for {TAKES} takes of each picture still needed")
    make_.add_argument("series", help="such as sample")
    which = make_.add_mutually_exclusive_group(required=True)
    which.add_argument("--episode", type=int, help="make what this episode needs, such as 1")
    which.add_argument("--again", action="append", metavar="PICTURE", help="more takes of this one")
    sheet = commands.add_parser("sheet", help="write a page showing every take")
    sheet.add_argument("series")
    pick_ = commands.add_parser("pick", help="choose a take")
    pick_.add_argument("series")
    pick_.add_argument("picture", help="such as MARA-front")
    pick_.add_argument("take", type=int, help="its number on the sheet")


def run_refs(args: argparse.Namespace, root: Path, media: Media) -> None:
    if args.refs_command == "make":
        again = tuple(dict.fromkeys(args.again or ()))
        make(args.series, media, print, episode=args.episode, again=again, root=root)
    elif args.refs_command == "sheet":
        print(write_refs_sheet(args.series, root))
    else:
        pick(args.series, args.picture, args.take, print, root)


def show_cast(series: str, root: Path) -> str:
    """How many of the pictures each episode needs are chosen."""
    cast, gallery = read_cast(series, root), Gallery(root / series)
    out = ["", "Pictures chosen"]
    for folder in check_series(series, root):
        names = needed(series, int(folder.name[1:]), cast, root)
        chosen = sum(1 for name in names if gallery.chosen(name))
        out.append(f"  Episode {int(folder.name[1:]):<3} {chosen} of {len(names)}")
    return "\n".join(out)


def run_approve(name: str, gate: str, limit: float, root: Path, media: Media) -> int:
    """Gate 1. Show what is being approved, and take the typed name as the signature."""
    _at_terminal()
    check_limit(limit)
    scope = plan_scope(name, root) if gate == "plan" else refs_scope(name, root)
    # Taken before the plan is read, so an edit made while it is on screen withdraws it.
    files = hashes(scope)
    if gate == "plan":
        plan = plan_episode(name, root)
        estimate = estimate_plan(plan, media.prices()).total
        print(show_plan(plan, media.prices()))
    else:
        cast, prices = read_cast(name, root), media.prices()
        pictures = cast.pictures
        estimate = sum(prices.images(TAKES, p in cast.refs.sources) for p in pictures)
        print(f"{name}  {len(pictures)} cast pictures, {TAKES} takes of each")
        print(f"About {dollars(estimate)} for the whole cast. One episode needs only some of it.")

    spent = Budget(scope).spent()
    print(f"\nLimit {dollars(limit)}, of which {dollars(spent)} is already spent.")
    if spent + estimate > limit:
        print("The estimate does not fit, so rendering will stop at the limit.")
    if not _signed(name):
        return 1
    write_approval(scope, limit, files)
    print(f"Approved up to {dollars(limit)}.")
    return 0


def approve_cut(episode: str, root: Path) -> int:
    """Gate 2. The file itself is what is approved, so any new cut needs approving again."""
    _at_terminal()
    scope = cut_scope(episode, root)
    path = scope.files[0]
    if not path.is_file():
        raise StudioError(f"there is no cut of {episode}. Make it with: mstudio cut {episode}")
    files = hashes(scope)
    made = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    print(f"{path}\n{probe(path).seconds:.1f} seconds, made {made}")
    if waiting := without_captions(episode, root):
        print(f"Spoken without captions: {', '.join(waiting)}")
    if not _signed(episode):
        return 1
    write_approval(scope, None, files)
    print(f"Approved. Copy it out with: mstudio export {episode}")
    return 0


def _at_terminal() -> None:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise StudioError("approve is Troy's command and runs only in a terminal")


def _signed(name: str) -> bool:
    try:
        typed = input(f"Type {name} to approve: ").strip()
    except EOFError:
        typed = ""
    if typed != name:
        print("Not approved.", file=sys.stderr)
    return typed == name


def show_cut(episode: str, root: Path) -> str:
    """Whether the finished video is made, and may leave."""
    scope = cut_scope(episode, root)
    if not scope.files[0].is_file():
        return "Cut           not made"
    approval = read_approval(scope)
    if approval is None:
        return f"Cut           made, not approved. Troy approves it with: {scope.command}"
    if not approval.holds:
        return f"Cut           made again since the one approved {approval.approved_at}"
    return f"Cut           approved {approval.approved_at}"


def show_status(scope: Scope) -> str:
    approval = read_approval(scope)
    budget = Budget(scope)
    entries = budget.entries()
    spent = sum(e.counts_usd for e in entries)
    if approval is None:
        state = f"not approved. Troy approves it with: {scope.command}"
    elif not approval.holds:
        state = f"withdrawn: {' and '.join(approval.changed)} changed since {approval.approved_at}"
    else:
        state = f"approved {approval.approved_at}, up to {dollars(approval.limit_usd)}"
    out = [f"{scope.name}  {scope.gate} {state}", f"  Spent  {dollars(spent)}"]
    if approval and approval.holds:
        out.append(f"  Left   {dollars(max(0.0, approval.limit_usd - spent))}")
    guessed = [e for e in entries if e.cost_usd is None]
    if guessed:
        out += ["", "Real cost not known, counted at the estimate"]
        out += [f"  {dollars(e.estimate_usd):<8} {e.what}  [{e.status}]" for e in guessed]
    return "\n".join(out)


def show_check(series: str, root: Path) -> str:
    episodes = check_series(series, root)
    out = []
    for folder, e in episodes.items():
        name = f"s{folder.parent.name.removeprefix('season-')}{folder.name}"
        out.append(f"{name}  {len(e.shots):>3} shots  {e.seconds:>4g} seconds  {e.title}")
    shots = sum(len(e.shots) for e in episodes.values())
    seconds = sum(e.seconds for e in episodes.values())
    out.append(f"{series} is good: {len(episodes)} scripts, {shots} shots, {seconds:g} seconds")
    return "\n".join(out)


def show_plan(plan: Plan, prices: Prices | None = None) -> str:
    episode = plan.episode
    takes = sum(p.takes for p in plan.shots)
    rendered = sum(p.takes * p.shot.seconds for p in plan.shots)
    out = [
        f"{plan.name}  Episode {episode.number}: {episode.title}",
        f"{len(plan.shots)} shots, {episode.seconds:g} seconds."
        f" {takes} takes, {rendered:g} seconds to render.",
        "",
        "Shots",
    ]
    for p in plan.shots:
        spoken = "  dialogue" if p.shot.has_dialogue else ""
        cost = f"  {dollars(p.takes * prices.clip(p.shot.seconds)):>6}" if prices else ""
        out.append(f"  {p.shot.id:<8}  {p.shot.seconds:g}s  {p.takes} takes{cost}{spoken}")
        out.append(f"            {', '.join(p.pictures)}")

    if episode.voiceover:
        out += ["", "Voiceover"]
        out += [f'  {v.shot:<8}  "{v.text}"' for v in episode.voiceover]
    simple = [o for o in episode.overlays if not o.needs_person]
    if simple:
        out += ["", "Overlays"]
        out += [f"  {o.shot:<8}  {o.text}" + (f"  [{o.style}]" if o.style else "") for o in simple]
    by_hand = [o for o in episode.overlays if o.needs_person]
    if by_hand:
        out += ["", "Overlays that need a person"]
        for o in by_hand:
            first, *nested = o.source.split("\n")
            out.append(f"  line {o.line}: {first}")
            out += [f"    {line}" for line in nested]
    if prices:
        cost = estimate_plan(plan, prices)
        out += ["", f"Cost of every planned take at {VIDEO_RESOLUTION}"]
        out.append(f"  Shots      {dollars(cost.clips)}")
        out.append(f"  Pictures   {dollars(cost.pictures)}")
        if plan.episode.voiceover:
            out.append(f"  Voiceover  {dollars(cost.voiceover)}")
        out.append(f"  Total      {dollars(cost.total)}")
    return "\n".join(out)


if __name__ == "__main__":
    sys.exit(main())
