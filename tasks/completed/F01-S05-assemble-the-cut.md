---
type: user-story
feature: F01
status: completed
created: 2026-12-28
priority: high
---

# F01-S05: Assemble the cut

**Feature:** F01, Episode Pipeline
**Priority:** Must-Have

## Summary

Join the chosen takes into one vertical video with voiceover, music and even sound, from a small timeline file that a person or an agent can edit. This and F01-S06 are what replace Clipchamp.

## Context

The repo is `m-studio`: Python 3.12 with uv, package `mstudio` under `src/mstudio/`, command `mstudio`. State is files, with no database. An episode is a folder, `series/<series>/season-NN/eNN/`, holding `script.md`. Real series are private and not in this repo; `series/sample/` is an invented one with the same layout, and tests use it. Commands name an episode as `sample/s01e01`. Tests run offline and never render.

F01-S01 reads the script. An episode's `picks.json` names the take used for each shot, and `takes/<shot>/<n>.mp4` holds it. This story can be built without F01-S03 or F01-S04 by making test clips with FFmpeg.

What is known about the clips:

- They come from different models at different sizes and audio rates: 480x848 with 48 kHz sound, 864x496 with 32 kHz sound. Some have no sound at all.
- xAI's files carry a cover picture as a second video stream. Use the first video stream only.
- The generated room sound changes at every cut. A music bed across the join hides it.

Voiceover lines come from the script's `## VO` section. They are made by media-services (`POST /api/narrate/synthesize` with `text` and `voice_id`, through F01-S02's client), or put into `vo/<shot>.wav` or `.mp3` by hand if the voice was made elsewhere. A file already there always wins.

Music is made in Suno by Troy and put in `series/<series>/audio/`: such as `theme` and `sting`.

## Scope

- `timeline.json`, and `mstudio timeline` to create and refresh it
- `mstudio vo` for voiceover
- `mstudio cut`: clips, sound and music joined into `out/cut.mp4`

## Out of Scope

- Text on screen, captions and cards (F01-S06). Leave room for them in the timeline
- Transitions, colour, speed changes
- A page for editing

## Acceptance Criteria

- [x] `mstudio timeline sample/s01e01` writes a timeline with the shots in script order, each with its chosen take, its voiceover, and default music: the theme under voiceover and the last 15 seconds, and the sting on the final cut
- [x] Every time inside a shot counts from that shot's start. Reordering two shots needs no other edit
- [x] Running `timeline` again after a new pick changes only that take and keeps every hand edit
- [x] `mstudio cut` makes a 1080x1920, 24 frames a second, H.264 file with 48 kHz stereo AAC
- [x] Clips with mixed sizes, rates and no sound join with picture and sound in step to the end
- [x] Voiceover lowers the clip and music beneath it, and there is no click at any cut
- [x] Final loudness is about -14 LUFS with no clipping
- [x] The finished length matches the timeline to within a tenth of a second, or the command fails and says so
- [x] A missing pick, clip or music file is named before FFmpeg starts
- [x] Every file it reads stays unchanged

## Test Plan

### Automated

- [x] Clips made by FFmpeg in the three known shapes, joined, then probed for size, rate, streams and length
- [x] Tones used to check that voiceover lowers the music and that sound stays in step at the last shot
- [x] Reorder, trim and re-pick on the timeline alone. Command: `uv run pytest`. Tests needing FFmpeg skip without it

### Manual (Troy's Mac)

- [ ] Listen to a real episode through a phone speaker, in F01-S07.

## Tasks

### Build
- [x] Define the timeline as dataclasses, with a check that explains what is wrong
- [x] Write `timeline`: create, and merge picks into an edited one
- [x] Write `vo`
- [x] Convert each clip to one format in a cache keyed by its contents and trim, adding silence where there is no sound
- [x] Join pictures, then mix sound: clips with 40 ms fades at each cut, voiceover, music, sting, loudness
- [x] Check the result's length and streams
- [x] Add `timeline`, `vo` and `cut` to the command

### Branch and pull request
- [x] Branch `cursor/f01-s05-assemble-the-cut` from `main`, commit there, and open one pull request titled `F01-S05: Assemble the cut` with the checklist below

## PR checklist

- [x] Each acceptance criterion mapped to the test that proves it
- [x] How to verify: `uv sync && uv run pytest && uv run ruff check src tests`
- [x] Screenshots: none, no visible page
- [x] Mac-only follow-up: None

## Files likely touched

- `src/mstudio/timeline.py`, `vo.py`, `cut.py`, `ffmpeg.py`: new
- `src/mstudio/cli.py`: the commands
- `series/sample/season-01/e01/timeline.json`: new

## Technical Notes

Shape of the timeline:

```json
{
  "version": 1,
  "shots": [
    {"id": "E01-S05", "take": 2, "start": 0.0, "end": null, "gain_db": 0,
     "vo": [{"file": "vo/E01-S05.wav", "at": 0.8}], "overlays": []}
  ],
  "music": [{"file": "theme", "from": "E01-S05", "to": "E01-S06", "gain_db": -18}],
  "sting": {"file": "sting", "shot": "E01-S06", "at": 5.0},
  "cards": []
}
```

`start` and `end` trim the take. `null` means its end.

Sound files are named without an extension (`theme`, `vo/E01-S05`), so a WAV can replace an MP3 with no edit. Music may also have `at`, seconds into its first shot, since the last 15 seconds rarely start on a cut.

Running `timeline` again never puts back a shot or line that is missing from it, because it may have been taken out by hand. It says so instead.

Lengths are counted in frames, and a frame is 2,000 samples, so sound cannot drift from the picture.

Voiceover longer than its shot is an error that says by how much, not something to cut off.

media-services' `songs/render.py` and `ffmpeg.py` solved similar problems and are worth reading. Copy what helps; do not import across repos.

## Blockers

F01-S01. F01-S02 for `vo` only.

---

*Created: 2026-12-28*
