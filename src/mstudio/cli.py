"""The mstudio command."""

import argparse
import sys
from pathlib import Path

from mstudio.series import SERIES_DIR, Plan, StudioError, check_series, plan_episode


def main(argv: list[str] | None = None, root: Path = SERIES_DIR) -> int:
    parser = argparse.ArgumentParser(prog="mstudio", description="The microdrama studio.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check every script in a series")
    check.add_argument("series", help="such as sample")
    plan = commands.add_parser("plan", help="show what making an episode involves")
    plan.add_argument("episode", help="such as sample/s01e01")
    args = parser.parse_args(argv)

    try:
        if args.command == "check":
            print(show_check(args.series, root))
        else:
            print(show_plan(plan_episode(args.episode, root)))
    except StudioError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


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


def show_plan(plan: Plan) -> str:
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
        out.append(f"  {p.shot.id:<8}  {p.shot.seconds:g}s  {p.takes} takes{spoken}")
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
    return "\n".join(out)


if __name__ == "__main__":
    sys.exit(main())
