---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S03: Hear voices and choose them

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

The Cast step shows everyone who speaks in the episode, and the voiceover. Any voice can be heard saying one of their own lines, and chosen. Until now a voice was an id typed into `voices.json`, picked by its name alone.

## Context

`voices.json` in a series gives each character a media-services voice id, and one to `voiceover`. `shoot.py` sends a character's voice with each clip they speak in, and `vo.py` reads the voiceover. media-services lists the voices at `/api/narrate/voices` and speaks a line at `/api/narrate/synthesize`, which costs well under a cent.

## Scope

- Each part in the episode, with its longest line and its voice
- Hear any voice say that line, once paid for and then kept
- Choose a voice, which writes `voices.json`
- Point out a clip or voiceover made with an earlier voice

## Out of Scope

- Making or cloning voices
- Speed, tone or accent
- Hearing a voice in a clip, which costs a render

## Acceptance Criteria

- [x] Everyone who speaks is listed, and the step is not finished until each has a voice
- [x] A line is paid for from the cast's approved limit, once for each voice
- [x] A custom voice is offered for the voiceover and refused for a character, since clips cannot use one
- [x] A voice media-services does not have is refused
- [x] A choice leaves the others as they were
- [x] Work made with an earlier voice is pointed out, and never made again by itself

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services

### Manual (Troy's Mac)

None. It was driven in headless Chrome on the sample.

## Files likely touched

- `src/mstudio/voices.py`, `ui/src/voices.tsx`: new
- `src/mstudio/media.py`, `page.py`, `server.py`, `ui/src/steps.tsx`

## Technical Notes

What is heard is the narration service reading the line. The video model uses the same voice, and its delivery in a clip can differ.

The limit on custom voices was measured in media-services on 2026-11-03: a clip that asks for one is refused.

## Blockers

None.

---

*Created: 2026-12-28*
