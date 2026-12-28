---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S02: Edit the cut on the page

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

The Cut step gets an editor, so a cut is trimmed, reordered, lettered and mixed in the browser. Until now that meant editing `timeline.json` by hand and making the cut again to see the result.

## Context

`timeline.json` says how the chosen takes become one video: the shots with their trims, the words on them, the voiceover, the music, the sting and the cards. `src/mstudio/timeline.py` reads it strictly, `cut.py` makes the video, and `lettering.py` draws the words with FFmpeg. The page is `ui/`, served by `src/mstudio/server.py`.

## Scope

- Shots: trim, reorder, leave out, put back, loudness
- Words: write, place by dragging or arrow keys, look, lettering, size, tilt, when they show
- Voiceover, music, sting and cards: when and how loud, and leaving them out or putting them back
- From the finished cut, open the shot that is on screen
- Say what would stop the cut before it is made

## Out of Scope

- Effects, transitions, keyframes and colour
- Changing a verse. Scripture comes from the script, where it is checked
- Moving captions

## Acceptance Criteria

- [x] A change saves itself, and can be undone. A whole drag is one change
- [x] Words on the page look as they will in the cut, and sit in the same place
- [x] A shot can be left out without leaving music, the sting or a card pointing at it
- [x] A file changed elsewhere is never written over
- [x] A change that could not be read back is refused, and the page says it is not saved
- [x] What would stop the cut is listed while editing
- [x] Opening the editor writes nothing

## Test Plan

### Automated

- [x] Saving, refusals and the look of a note: `uv run pytest`
- [x] Moving, leaving out and putting back shots: `cd ui && npm test`

### Manual (Troy's Mac)

None. It was driven in headless Chrome on the sample, with real mouse drags.

## Files likely touched

- `src/mstudio/edit.py`, `ui/src/edit.tsx`, `ui/src/timeline.ts`: new
- `src/mstudio/server.py`, `lettering.py`, `cut.py`, `timeline.py`, `ui/src/steps.tsx`

## Technical Notes

FFmpeg draws each note alone on a clear frame and the page slides that picture about. A browser would set the same font at another size and break its lines elsewhere.

A letter that no font on the Mac has, such as an emoji, used to be left out of a cut without a word. It is now refused.

## Blockers

None.

---

*Created: 2026-12-28*
