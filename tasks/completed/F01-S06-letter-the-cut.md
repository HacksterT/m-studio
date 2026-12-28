---
type: user-story
feature: F01
status: completed
created: 2026-12-28
priority: high
---

# F01-S06: Letter the cut: notes, captions and cards

**Feature:** F01, Episode Pipeline
**Priority:** Must-Have

## Summary

Add everything readable: handwritten notes, captions for spoken lines, the verse card and the end card, then export the approved file. No video model can write these reliably.

## Context

The repo is `m-studio`: Python 3.12 with uv, package `mstudio` under `src/mstudio/`, command `mstudio`. State is files, with no database. An episode is a folder, `series/<series>/season-NN/eNN/`, holding `script.md`. Real series are private and not in this repo; `series/sample/` is an invented one with the same layout, and tests use it. Commands name an episode as `sample/s01e01`. Tests run offline and never render.

F01-S05 makes the joined video from `timeline.json`, which has empty `overlays` and `cards` lists for this story to use.

Each series sets its design in its `assets.md`. The sample's, under `## Lettering`:

- **Notes:** handwriting in Caveat, Reenie Beanie or Homemade Apple, colour `#1F3A93` at 90 percent, turned 1 to 3 degrees. One note may use a different hand from the rest.
- **Verse card:** 5 seconds. A still from that episode, heavily blurred and darkened 60 percent, a slow 5 percent zoom, off-white serif text in 3 to 5 lines, and the reference beneath in small capitals.
- **End card:** 3 seconds on black. The series' line, an optional logo, then a line naming the reference.
- **Captions:** spoken lines only. A note on screen is its own caption and is never captioned twice.

The words are known from the script, but not when they are said. The words' timing comes from a local speech model, `faster-whisper small`, which media-services already keeps on this Mac.

Text is drawn through an ASS subtitle file, which needs Homebrew's `ffmpeg-full`. The plain build has no `ass` filter.

## Scope

- Overlay, caption and card support in the timeline and the cut
- `mstudio captions` to time spoken lines
- `mstudio export`, behind the final approval

## Out of Scope

- Animated handwriting
- Phone and receipt screens drawn as designed graphics. They are plain text cards for now
- Captions in other languages

## Acceptance Criteria

- [x] `mstudio timeline` fills in each simple overlay from the script, on its shot, with the note style and a default place, and lists the ones a person must write
- [x] Each overlay's text, place, turn, size, start and length can be edited in the timeline, and the cut follows
- [x] `mstudio captions sample/s01e01` writes captions with the script's exact words and the clip's timing, and flags a line whose spoken words differ
- [x] Voiceover on a shot that shows the same note is not captioned
- [x] The verse card's text matches the script exactly, and the end card names that episode's reference. Sample Episode 2 gets two verse cards and its own end card
- [x] Apostrophes, quotation marks, colons and the arrow in sample Episode 2's ticket all draw correctly
- [x] Without the `ass` filter the command refuses and names `ffmpeg-full`. It never makes a video with the text missing
- [x] No caption or note falls in the top 10 or bottom 20 percent, where phone apps draw over the picture
- [x] `mstudio export` refuses until `mstudio approve sample/s01e01 cut` has approved that exact file, then writes `out/sample-s01e01.mp4`. A new cut needs a new approval
- [x] Fonts are in the repo with their licences

## Test Plan

### Automated

- [x] The ASS text for each style, and awkward characters
- [x] Captions from a saved list of timed words, including one wrong word. The speech model is never run in tests
- [x] Frames taken from a short cut differ where text should be, and nowhere else
- [x] Export refusals. Command: `uv run pytest`

### Manual (Troy's Mac)

- [ ] Judge the notes on a phone, in F01-S07.

## Tasks

### Build
- [x] Add the three open fonts and their licences
- [x] Write the ASS builder: styles, places, turn and escaping
- [x] Fill overlays and cards from the script
- [x] Write captions: spoken lines from quoted text in the prompt, matched in order to the timed words
- [x] Make the verse and end cards as clips and join them
- [x] Burn the text as the last picture step
- [x] Write `export` and the approval of a cut by the file's contents

### Branch and pull request
- [x] Branch `cursor/f01-s06-letter-the-cut` from `main`, commit there, and open one pull request titled `F01-S06: Letter the cut: notes, captions and cards` with the checklist below

## PR checklist

- [x] Each acceptance criterion mapped to the test that proves it
- [x] How to verify: `uv sync && uv run pytest && uv run ruff check src tests`
- [ ] A frame each of a note, a caption, a verse card and an end card. Looked at, but not attached: generated pictures are kept out of git
- [x] Mac-only follow-up: set `MSTUDIO_WHISPER_DIR` to media-services' model folder

## Files likely touched

- `src/mstudio/lettering.py`, `captions.py`, `export.py`: new
- `src/mstudio/timeline.py`, `cut.py`, `cli.py`, `approvals.py`
- `fonts/`: new

## Technical Notes

Load the speech model from a folder setting, `MSTUDIO_WHISPER_DIR`, with downloads off. A missing model is a message, not a 460 MB download. Import it inside the function so tests and other commands do not need it.

A series may put a `logo.png` in its folder. The sample has none, so the end card must work without one.

Match words loosely when timing (case, punctuation, contractions) and write captions exactly as scripted.

The design ended up in a small `lettering.json` beside `assets.md`, because a change to `assets.md` withdraws the approval to spend and a new font should not.

## Blockers

F01-S05.

---

*Created: 2026-12-28*
