"""The mstudio command."""

import argparse
import sys
from pathlib import Path

from mstudio.approvals import (
    Scope,
    check_limit,
    hashes,
    plan_scope,
    read_approval,
    refs_scope,
    write_approval,
)
from mstudio.media import VIDEO_RESOLUTION, Media, MediaOff, Prices, estimate_plan
from mstudio.problem import StudioError
from mstudio.series import SERIES_DIR, Plan, check_series, plan_episode, series_pictures
from mstudio.spend import Budget, dollars

PICTURE_TAKES = 4


def main(argv: list[str] | None = None, root: Path = SERIES_DIR, media: Media | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mstudio", description="The microdrama studio.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check every script in a series")
    check.add_argument("series", help="such as sample")
    plan = commands.add_parser("plan", help="show what making an episode involves and costs")
    plan.add_argument("episode", help="such as sample/s01e01")
    approve = commands.add_parser("approve", help="Troy only: approve spending, up to a limit")
    approve.add_argument("name", help="an episode for plan, or a series for refs")
    approve.add_argument("gate", choices=["plan", "refs"])
    approve.add_argument("--budget", type=float, required=True, help="the limit in dollars")
    status = commands.add_parser("status", help="show approvals, what is spent and what is left")
    status.add_argument("name", help="such as sample/s01e01, or sample for its cast pictures")
    args = parser.parse_args(argv)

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
            return run_approve(args.name, args.gate, args.budget, root, media)
        else:
            scope = plan_scope(args.name, root) if "/" in args.name else refs_scope(args.name, root)
            print(show_status(scope))
    except StudioError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


def run_approve(name: str, gate: str, limit: float, root: Path, media: Media) -> int:
    """Gate 1. Show what is being approved, and take the typed name as the signature."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise StudioError("approve is Troy's command and runs only in a terminal")
    check_limit(limit)
    scope = plan_scope(name, root) if gate == "plan" else refs_scope(name, root)
    # Taken before the plan is read, so an edit made while it is on screen withdraws it.
    files = hashes(scope)
    if gate == "plan":
        plan = plan_episode(name, root)
        estimate = estimate_plan(plan, media.prices()).total
        print(show_plan(plan, media.prices()))
    else:
        pictures = series_pictures(name, root)
        estimate = len(pictures) * media.prices().images(PICTURE_TAKES)
        print(f"{name}  {len(pictures)} cast pictures, {PICTURE_TAKES} takes of each")
        print(f"About {dollars(estimate)}, and a little more for pictures built from another.")

    spent = Budget(scope).spent()
    print(f"\nLimit {dollars(limit)}, of which {dollars(spent)} is already spent.")
    if spent + estimate > limit:
        print("The estimate does not fit, so rendering will stop at the limit.")
    try:
        typed = input(f"Type {name} to approve: ").strip()
    except EOFError:
        typed = ""
    if typed != name:
        print("Not approved.", file=sys.stderr)
        return 1
    write_approval(scope, limit, files)
    print(f"Approved up to {dollars(limit)}.")
    return 0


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
