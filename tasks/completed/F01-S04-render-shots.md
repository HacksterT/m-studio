---
type: user-story
feature: F01
status: completed
created: 2026-12-28
priority: high
---

# F01-S04: Render the shots and pick takes

**Feature:** F01, Episode Pipeline
**Priority:** Must-Have

## Summary

Turn each shot in a script into clips: attach the right pictures and voices, write the full prompt, render the planned number of takes, and record which one is used. This replaces attaching files and pasting text by hand for every clip.

## Context

The repo is `m-studio`: Python 3.12 with uv, package `mstudio` under `src/mstudio/`, command `mstudio`. State is files, with no database. An episode is a folder, `series/<series>/season-NN/eNN/`, holding `script.md`. Real series are private and not in this repo; `series/sample/` is an invented one with the same layout, and tests use it. Commands name an episode as `sample/s01e01`. Tests run offline and never render.

**media-services** is a separate local service at `http://127.0.0.1:8410` (setting `MSTUDIO_MEDIA_URL`) that makes pictures, clips and narration and charges real money. This repo calls only its HTTP API. Tests use a fake. F01-S02 built the client, the approval check and the spending record; use them, and add no other way to spend.

A shot is rendered with `POST /api/imagine/video/generate`: `prompt`, `model: "video-1.5"`, `duration` (whole seconds), `resolution`, `aspect_ratio: "9:16"`, `reference_images: [{"file_id": ...}]` (up to 14) and `voices: ["<preset id>"]` (up to 3). With references the top resolution is 720p. Pictures are cited in order as `<IMAGE_0>`, `<IMAGE_1>`, and voices as `<AUDIO_0>`, `<AUDIO_1>`.

A clip takes one to three minutes. media-services finishes the download itself, but this repo must copy the file, because runs there can be deleted.

The scripts use names, "Mara", "Joel", and never tags. The prompt has to introduce each person first. This form was tested and works: `The woman from <IMAGE_0>, <IMAGE_1> and <IMAGE_2> is Mara and speaks with the voice from <AUDIO_0>.`

## Scope

- `mstudio shoot`, `mstudio takes` and `mstudio pick`
- `series/<series>/voices.json`: the preset voice of each speaking character, and the voiceover voice
- A written prompt that can be read before it is sent

## Out of Scope

- Judging takes automatically (F03)
- Starting one shot from another's last frame. Every shot here is built fresh from references
- Models other than Video 1.5

## Acceptance Criteria

- [x] `mstudio shoot sample/s01e01 --dry-run` prints every shot's full prompt, pictures, voices and price, and sends nothing
- [x] The prompt introduces each character with their tags, names each location and prop picture, then gives the script's words unchanged apart from editing notes, then the audio line, then the `[STYLE]` block, plus the flashback block for a shot marked Flashback
- [x] An editing note, written `*( ... )*` as in E01-S05's `*(Overlay the note in the edit.)*`, is left out of the prompt wherever it falls, and the script itself is not changed. An asterisk still in the prompt after that stops the shot, naming its line
- [x] `--dry-run` shows the prompt exactly as it would be sent, and lists each note it left out
- [x] A shot with dialogue gets the voices of the speaking characters in it. A missing voice stops that shot, naming the character. A shot with none asks for no speech
- [x] `mstudio shoot sample/s01e01` renders up to the planned takes for each shot, three at a time, and `--shots E01-S02,E01-S06` limits it
- [x] `--draft` renders one take per shot at 480p, kept apart from finals
- [x] A missing chosen picture stops the command before anything is sent, and lists what is missing
- [x] Stopping and running again picks up clips already submitted and never renders or pays for one twice
- [x] A clip withheld by moderation is reported with its reason and cost, and is not tried again by itself. One that failed uncharged is tried once more
- [x] `mstudio takes` writes an HTML page of every take, playable, beside the script's words
- [x] `--again E01-S02` renders one more take of a shot, and keeps the others
- [x] `mstudio pick sample/s01e01 E01-S02 2` records the choice in the episode's `picks.json`, and `status` says which shots still need one

## Test Plan

### Automated

- [x] The exact prompt for E01-S02 (two voices), E01-S05 (no person, and its editing note left out) and E01-S06 (flashback)
- [x] A note in the middle of a prompt, with the words on both sides kept and one space between them
- [x] Stopping after submit and resuming, moderation, retry once, limit reached half way. Command: `uv run pytest`

### Manual (Troy's Mac)

- [ ] Real renders happen in F01-S07.

## Tasks

### Build
- [x] Write the prompt builder as a pure function
- [x] Write `voices.json` with empty voices for the sample's characters
- [x] Write the take folder: `takes/<shot>/<n>.mp4` and `<n>.json` with request id, prompt and status, written as soon as the request is accepted, then run id and cost when it ends
- [x] Write the runner: three at once, polling every 5 seconds
- [x] Write the takes page, `pick` and the status lines

### Branch and pull request
- [x] Branch `cursor/f01-s04-render-shots` from `main`, commit there, and open one pull request titled `F01-S04: Render the shots and pick takes` with the checklist below

## PR checklist

- [x] Each acceptance criterion mapped to the test that proves it
- [x] How to verify: `uv sync && uv run pytest && uv run ruff check src tests`
- [x] Screenshot of the takes page with placeholder clips
- [x] Mac-only follow-up: None

## Files likely touched

- `src/mstudio/prompt.py`, `shoot.py`: new
- `src/mstudio/sheet.py`, `cli.py`: the takes page and commands
- `series/sample/voices.json`: new

## Technical Notes

Editing notes are for whoever finishes the cut. Sent to the video model, one that says "overlay the note" invites it to draw text, which this studio never wants.

media-services gives a clip's `run_id` with its finished status, not when it accepts the request. Write the `request_id` at once and add the `run_id` when the clip ends.

Use `Media.submit_clip` and `Media.clip_status`. The second settles the cost when a clip ends, so nothing else has to.

`spend.jsonl` decides what is paid for, since `takes/` is not in git. A take in it with no file here is asked for again by its request id, which is free.

After one take of a shot is withheld, the rest of that shot is held too, since the same words would only be billed again. New words, or `--again`, release it.

The speaker of a line is worked out from the script: whoever is named first in its sentence, or in the nearest sentence before that names anyone. The dry run shows who has each line.

Upload each picture once per run and reuse its `file_id`.

The clip's prompt limit is the service's; check the length before sending.

The `<IMAGE_n>` order must match `reference_images` exactly. Build both from one list.

A request whose answer was lost may still have started. Leave it unsettled, say so, and do not send another.

## Blockers

F01-S01 and F01-S02. F01-S03 supplies real pictures, though tests do not need them.

---

*Created: 2026-12-28*
