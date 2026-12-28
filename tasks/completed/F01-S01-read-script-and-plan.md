---
type: user-story
feature: F01
status: completed
created: 2026-12-28
completed: 2026-12-28
priority: high
---

# F01-S01: Read a script and plan an episode

**Feature:** F01, Episode Pipeline
**Priority:** Must-Have

## Summary

Create the Python package and the command that reads an episode's script into structured data, checks it, and prints what making it involves. Everything after this works from that data, so a typo in a script has to be caught here rather than after money is spent on the wrong shot.

## Context

The repo is `m-studio`: Python 3.12 with uv, package `mstudio` under `src/mstudio/`, command `mstudio`. State is files, with no database. An episode is a folder, `series/<series>/season-NN/eNN/`, holding `script.md`. Real series are private and not in this repo; `series/sample/` is an invented one with the same layout, and tests use it. Commands name an episode as `sample/s01e01`. Tests run offline and never render.

There is no Python in the repo yet. `tools/episodes.mjs` parses the shots already, with tests in `tools/episodes.test.mjs`; this story ports both and removes them.

`docs/episode-format.md` describes a script. In short:

- Line 1 is `# Episode N: Title`. `**Jot:** <verse>` follows.
- A shot is `**E01-S02** · 6s · Refs: MARA, JOEL-40, KITCHEN · Audio: rain, dialogue`, then a prompt paragraph up to the next blank line. An id may end in a letter for a split shot, as in `E02-S02b`.
- `## VO` lines look like `- S05: "I should have mailed it."`.
- `## Overlays` lines look like `- S05, handwritten in blue: *I should have mailed it. (J.)*`. Some are instructions to a person instead, such as Episode 2's S04. A private series may also have a nested list under one.
- `## Verse card` holds a quoted verse and its reference. A final episode, like the sample's second, has `## Verse cards (two)` and `## Series end card`.

`series/<series>/assets.md` defines what `Refs` can name: characters as `### MARA`, and locations and props as `**PORCH**` alone on a line. Under each character are pictures, `**MARA-front**` followed by a `>` prompt. Which pictures of Mara a shot uses depends on the episode, because the clothes change.

## Scope

- Python package, `mstudio` command, pytest and ruff
- Parser for scripts and for `assets.md`
- `series/sample/refs.json`: for each tag, which pictures to attach, by episode range
- `mstudio check <series>` and `mstudio plan <episode>`

## Out of Scope

- Prices and budgets (F01-S02)
- Any call to media-services
- Changing a script's words

## Acceptance Criteria

- [x] `mstudio check sample` passes on both scripts: 12 shots, 60 seconds
- [x] It fails, naming the file and line, on a shot line that does not parse, a tag `assets.md` does not define, a tag missing from `refs.json`, shots out of order, or a length outside 3 to 15 seconds
- [x] `mstudio plan sample/s01e01` lists 6 shots and 30 seconds, with each shot's pictures and number of takes: 3 if it has dialogue, otherwise 2
- [x] Episode 1's Mara shots get `MARA-front`, `MARA-34` and `MARA-full-coat`; Episode 2's get `MARA-full-dress` in place of the coat
- [x] A shot has dialogue when its audio line says `dialogue` and not `no dialogue`. E01-S06 has none
- [x] Voiceover and simple overlays are read. An overlay that is not in the simple form is listed as needing a person, never dropped
- [x] New dependencies are pinned in `uv.lock` and audited with `uvx pip-audit`

## Test Plan

### Automated

- [x] Every assertion in `tools/episodes.test.mjs`, ported
- [x] One test for each way `check` can fail
- [x] Plan output for both sample episodes, and `check` on a clone with only the sample. Command: `uv run pytest`

### Manual (Troy's Mac)

- [x] Write the private series' `refs.json`, then run `mstudio check` on it. The expected counts are in that series' own `prd/` folder

## Tasks

### Build
- [x] Create `pyproject.toml`, `src/mstudio/` and `tests/`, with exact pins
- [x] Write the script parser as pure functions returning dataclasses
- [x] Write the `assets.md` parser: tags, pictures, prompts and the `[STYLE]` and flashback blocks
- [x] Write `refs.json` for the sample
- [x] Write `check` and `plan`
- [x] Remove `tools/`, and update `README.md`, `CLAUDE.md` and `docs/episode-format.md` where they name it

### Branch and pull request
- [x] Branch `cursor/f01-s01-read-script-and-plan` from `main`, commit there, and open one pull request titled `F01-S01: Read a script and plan an episode` with the checklist below

## PR checklist

- [x] Each acceptance criterion mapped to the test that proves it
- [x] How to verify: `uv sync && uv run pytest && uv run ruff check src tests`
- [x] Screenshots: none, no visible page
- [x] Mac-only follow-up: the private series' `refs.json` and check

## Files likely touched

- `pyproject.toml`, `uv.lock`: new
- `src/mstudio/script.py`, `assets.py`, `cli.py`: new
- `series/sample/refs.json`: new
- `tools/`: removed

## Technical Notes

`refs.json` is written by hand rather than worked out from picture names. Some names and their notes need judgement, and a wrong guess costs a render. Its shape: `{"MARA": [{"episodes": [1, 1], "pictures": ["MARA-front", "MARA-34", "MARA-full-coat"]}]}`, with ranges inclusive.

Never attach more than three pictures of one character. More blurs the likeness.

The existing shot pattern is `^\*\*(E(\d{2})-S(\d{2})([a-z]?))\*\*\s*·\s*(\d+(?:\.\d+)?)s\s*·\s*Refs:\s*([^·]+?)\s*·\s*Audio:\s*(.+)$`.

The standard library's `argparse` is enough for the command.

## Blockers

None.

---

*Created: 2026-12-28*
