---
type: user-story
feature: F01
status: completed
created: 2026-12-28
completed: 2026-12-28
priority: high
---

# F01-S02: Approvals, budgets and the media-services client

**Feature:** F01, Episode Pipeline
**Priority:** Must-Have

## Summary

Add the only door through which this repo can spend money. Troy approves a plan with a limit, and every paid request is checked against it before it is sent and recorded after. This is the first of the studio's two review gates, and the thing that makes it safe to let agents run the rest.

## Context

The repo is `m-studio`: Python 3.12 with uv, package `mstudio` under `src/mstudio/`, command `mstudio`. State is files, with no database. An episode is a folder, `series/<series>/season-NN/eNN/`, holding `script.md`. Real series are private and not in this repo; `series/sample/` is an invented one with the same layout, and tests use it. Commands name an episode as `sample/s01e01`. Tests run offline and never render.

**media-services** is a separate local service at `http://127.0.0.1:8410` (setting `MSTUDIO_MEDIA_URL`) that makes pictures, clips and narration and charges real money. This repo calls only its HTTP API. Tests use a fake. The parts needed here:

- `GET /api/imagine/models` gives `default` and `models[]` with `key`, `rates_per_image[quality][resolution]` and `image_input_usd`.
- `GET /api/imagine/video/models` gives `default` and `models[]` with `key`, `rates_per_second[resolution]`, `image_input_usd`, `max_reference_images`, `max_voices`, `reference_max_resolution` and `reference_max_seconds`.
- `GET /api/narrate/options` gives `usd_per_million_chars`.
- `POST /api/imagine/upload` and `POST /api/imagine/video/upload` take multipart `file` and return `file_id`. Free.
- `POST /api/imagine/generate` answers when finished, with `run_id`, `images[].url` and `cost_usd`.
- `POST /api/imagine/video/generate` returns `request_id`. `GET /api/imagine/video/status/{request_id}` returns `status`, `error` and, once ended, `run_id`, `url` and `cost_usd`, which can be null on a `rejected` clip. It ends as `done`, `failed` (not charged), `rejected` (charged, no file), `expired` (charged, no file) or `stale`.
- `POST /api/narrate/synthesize` answers when finished, with `url` and `cost_usd`.
- Errors are JSON with `detail`, written to be shown as they are. `url` values are relative to the service.

## Scope

- HTTP client for the calls above, and a fake service for tests
- `mstudio approve`, `mstudio status` and the cost column in `mstudio plan`
- Budget check before each paid call, and a spending record

## Out of Scope

- Making pictures or clips (F01-S03, F01-S04)
- Exporting the approved cut (F01-S06)

## Acceptance Criteria

- [x] `mstudio approve sample/s01e01 plan --budget 30` shows the plan and its estimate, asks for the episode's name to be typed, and records the approval and limit in the episode's `approvals.json`
- [x] `approve` refuses when it is not run from a terminal, so a script or agent cannot approve by accident
- [x] A paid call with no approval is refused before anything is sent, and says which command approves it
- [x] A paid call that would pass the limit is refused, with the amount spent, the call's estimate and the limit
- [x] Changing `script.md`, `assets.md` or `refs.json` after approval withdraws it, and the message says which file changed
- [x] Cast pictures have their own approval and limit for the series: `mstudio approve sample refs --budget 6`
- [x] Each paid call is written to `spend.jsonl` before it is sent with its estimate, and settled after with the real cost. One that never settles still counts against the limit
- [x] A `rejected` or `expired` clip counts its cost; a `failed` one does not
- [x] With Video 1.5 at 720p, `plan` prices Episode 1's shots at $9.80 before pictures, and shows the picture charge separately
- [x] With media-services off, the message says so and how to start it

## Test Plan

### Automated

- [x] Each refusal above, asserting the fake service received nothing
- [x] A crash between send and settle
- [x] The estimate for Episode 1. Command: `uv run pytest`

### Manual (Troy's Mac)

None.

## Tasks

### Build
- [x] Write the client with `httpx`, one method per call, raising an error that carries `detail`
- [x] Write the fake service as an `httpx` mock transport, usable by later stories
- [x] Write approvals: hashes of the three files, limit, time
- [x] Write the spending record with a file lock, since later stories render several shots at once
- [x] Put the check and the record in one function that every paid client method goes through
- [x] Add prices to `plan`, and write `status`: approvals, spent, left

### Branch and pull request
- [x] Branch `cursor/f01-s02-approvals-and-client` from `main`, commit there, and open one pull request titled `F01-S02: Approvals, budgets and the media-services client` with the checklist below

## PR checklist

- [x] Each acceptance criterion mapped to the test that proves it
- [x] How to verify: `uv sync && uv run pytest && uv run ruff check src tests`
- [x] Screenshots: none, no visible page
- [x] Mac-only follow-up: None

## Files likely touched

- `src/mstudio/media.py`, `approvals.py`, `spend.py`: new
- `src/mstudio/cli.py`: `approve`, `status`, prices in `plan`
- `tests/fake_media.py`: new

## Technical Notes

`approvals.json` and `spend.jsonl` are kept in the series' own git repo, so the history of an episode's cost survives. They are a guard against mistakes, not against someone editing them.

Never retry a paid request whose answer was lost. The render may have started. Leave the entry unsettled and say so.

Prices come from the service every time. None are written into this repo.

## Blockers

F01-S01.

---

*Created: 2026-12-28*
