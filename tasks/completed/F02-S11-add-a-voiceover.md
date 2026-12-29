---
type: user-story
feature: F02
status: completed
created: 2026-12-29
priority: high
---

# F02-S11: Add a voiceover in the cut

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

A line of voiceover can be added to a scene in the Cut step, where the scene is being watched. Pause it, type the line, and one press reads it and lays it there.

## Context

The cut only played lines that were already under `## VO` in the script. Adding one meant editing the script by hand, making the voiceover, putting it into the scene and then moving it to the right second.

## Scope

- "Add a voiceover" on every scene in the Cut step, and beside the list of lines above it
- One press, with its price, that reads the line, adds it to the script with the limit kept, and lays it where the scene is paused
- Each line on a scene shows its words, can be reworded and read again there, and says when it ends or how far it runs past the scene
- A line that was left out is put back by its words

## Out of Scope

- Adding a line before the first cut is made
- Deleting a line from the script. Left out of the cut, it is not heard
- Adding the line to the story. The Story step already says when the two differ

## Acceptance Criteria

- [x] The line starts where the scene was paused, and nothing else in the cut or the script changes
- [x] A line that cannot be read, for want of a voice, a limit or media-services, is added to neither
- [x] Lines a scene already has keep their files when another is added
- [x] The approved limit is kept
- [x] The cut cannot be changed from the page while a line is being added to it

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

Add one to a real scene and listen. It was driven in headless Chrome on the sample, which has a fake voice.

## Files likely touched

- `src/mstudio/script.py`, `words.py`, `vo.py`, `page.py`, `server.py`
- `ui/src/edit.tsx`, `words.tsx`, `steps.tsx`, `parts.tsx`, `api.ts`, `next.ts`, `App.tsx`

## Technical Notes

- A line's file is named by its place among its shot's lines, so a new one always goes after them.
- It is read before the script is changed. If the script were edited by hand in those seconds, the reading would be paid for and kept in `vo/`, and the line not added.

## Blockers

None.
