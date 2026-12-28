---
type: user-story
feature: F01
status: completed
created: 2026-12-28
priority: high
---

# F01-S03: Make and choose the cast pictures

**Feature:** F01, Episode Pipeline
**Priority:** Must-Have

## Summary

Generate the reference pictures every shot depends on, several takes of each, and record which one Troy chose. Consistency across a season comes from reusing the same files, so this is the step that decides whether the lead is one person or ten.

## Context

The repo is `m-studio`: Python 3.12 with uv, package `mstudio` under `src/mstudio/`, command `mstudio`. State is files, with no database. An episode is a folder, `series/<series>/season-NN/eNN/`, holding `script.md`. Real series are private and not in this repo; `series/sample/` is an invented one with the same layout, and tests use it. Commands name an episode as `sample/s01e01`. Tests run offline and never render.

**media-services** is a separate local service at `http://127.0.0.1:8410` (setting `MSTUDIO_MEDIA_URL`) that makes pictures, clips and narration and charges real money. This repo calls only its HTTP API. Tests use a fake. F01-S02 built the client, the approval check and the spending record; use them, and add no other way to spend.

`series/sample/assets.md` has a prompt for each picture. `refs.json` (F01-S01) says which.

Pictures are made with `POST /api/imagine/generate`: `prompt`, `aspect_ratio: "9:16"`, `resolution: "2k"`, `quality: "medium"`, `n` for the number of takes, and `references: [{"file_id": ...}]` for a picture to build from, cited in the prompt as `<IMAGE_0>`. It costs $0.08 a picture, plus $0.01 for each reference on each.

Several prompts begin "Same woman". Those only work with the chosen front picture attached.

## Scope

- `mstudio refs make`, `mstudio refs sheet` and `mstudio refs pick`
- Chosen pictures saved as `refs/<NAME>.png` or `.jpg`, takes under `refs/takes/<NAME>/`

## Out of Scope

- Rendering clips
- Judging likeness automatically
- Editing the prompts in `assets.md`

## Acceptance Criteria

- [x] `mstudio refs make sample --episode 1` makes four takes of each picture Episode 1 needs and has no chosen file for, inside the series' approved limit
- [x] A picture that depends on another waits for that one to be chosen, and the command says which choices are holding it up
- [x] Dependent pictures are sent with the chosen front picture, and the prompt cites it
- [x] `mstudio refs sheet sample` writes one local HTML page with every take, numbered, beside its prompt
- [x] `mstudio refs pick sample MARA-front 3` records the choice in `picks.json` and copies the file into place
- [x] Running `make` again makes only what is missing. `--again MARA-front` makes four more and keeps the old ones
- [x] The picture's extension follows its real contents, not its name
- [x] `mstudio status sample` says how many pictures are chosen for an episode

## Test Plan

### Automated

- [x] The full order for Episode 1 against the fake service: fronts, picks, then dependents
- [x] Resuming after a stop, limits respected, extensions. Command: `uv run pytest`

### Manual (Troy's Mac)

- [ ] Look at the sheet once in a browser with real takes. This happens in F01-S07.

## Tasks

### Build
- [x] Work out dependencies: `-34`, `-full` and wardrobe pictures build from `-front` of the same character, and `YOUNG-MARA-front` builds from `MARA-front`
- [x] Write `refs make`, uploading each reference once per run
- [x] Save takes with their run id, prompt and cost
- [x] Write the sheet as a static page with no scripts or outside links
- [x] Write `refs pick`

### Branch and pull request
- [x] Branch `cursor/f01-s03-cast-pictures` from `main`, commit there, and open one pull request titled `F01-S03: Make and choose the cast pictures` with the checklist below

## PR checklist

- [x] Each acceptance criterion mapped to the test that proves it
- [x] How to verify: `uv sync && uv run pytest && uv run ruff check src tests`
- [x] Screenshot of the sheet with placeholder pictures
- [x] Mac-only follow-up: None

## Files likely touched

- `src/mstudio/refs.py`, `sheet.py`: new
- `src/mstudio/cli.py`: the `refs` commands
- `series/sample/refs.json`: a `from` entry per dependent picture
- `series/sample/picks.json`: written by the command, not committed for the sample

## Technical Notes

Put the dependencies in `refs.json` rather than in code, since the next series will differ.

`refs/` is not in git. A real series commits `picks.json` in its own repo. It holds the run id of each choice, so a lost file can be found again in media-services while its run still exists.

`file_id` values expire. Upload again each run rather than storing them.

## Blockers

F01-S01 and F01-S02.

---

*Created: 2026-12-28*
