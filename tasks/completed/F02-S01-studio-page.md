---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S01: Follow an episode on one page, from cast to release

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

A page on this Mac that shows an episode as five steps and does the work of each: cast, plan and budget, shots, cut, release. It shows whether media-services is connected, and it has start and stop scripts of its own.

## Context

The repo is `m-studio`: Python 3.12 with uv, package `mstudio` under `src/mstudio/`. State is files, with no database. Every step already exists as a function behind a command, and each reports its progress through a `say` callback. `docs/decisions/ADR-01` chose FastAPI with React and Vite for this page.

## Scope

- `mstudio serve`, on 127.0.0.1 only
- The five steps, with both approvals, choosing takes and adding music
- A media-services button at the top: connected or not, and press to check again
- `scripts/m-studio-start.sh` and `m-studio-stop.sh`, for the page only

## Out of Scope

- Editing `timeline.json`, scripts or prompts on the page
- Starting or stopping media-services
- Stopping a job half way

## Acceptance Criteria

- [x] The page opens at the first step that is not finished
- [x] Pictures are made in rounds, compared at full size and chosen
- [x] A budget is approved on the page, for exactly the files that were on screen, and a later change withdraws it
- [x] Every button that spends shows its price, and is off without an approval or enough of the limit
- [x] One take of one shot can be rendered, as well as all that are planned
- [x] The cut is made with one button, played on the page, approved and copied out
- [x] Work goes on if the page is closed, one job at a time, with its progress shown
- [x] Without media-services everything opens, and the page says what cannot be done
- [x] Requests from another site or another address are refused
- [x] Start and stop leave media-services alone, and do not interrupt a job

## Test Plan

### Automated

- [x] The server against the fake media-services, from the cast to every take chosen, and the refusals. Command: `uv run pytest`
- [x] The scripts, with stand-ins for every tool

### Manual (Troy's Mac)

- [ ] Make Episode 1 with it, in F01-S07

## Files likely touched

- `src/mstudio/page.py`, `server.py`, `ui/`: new
- `scripts/`, `src/mstudio/cli.py`, `media.py`, `vo.py`

## Technical Notes

The page keeps no state of its own. It reads the episode's files again after every action, so the commands can be used beside it.

An approval sends back the hashes that were shown. If a file changed since, it is refused.

## Blockers

None.

---

*Created: 2026-12-28*
