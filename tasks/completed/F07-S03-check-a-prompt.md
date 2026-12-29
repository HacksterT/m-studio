---
type: user-story
feature: F07
status: completed
created: 2026-12-28
priority: high
---

# F07-S03: Check a prompt before paying

**Feature:** F07, Settle It Before Paying
**Priority:** Must-Have

## Summary

A shot's words are checked for free, and what often goes wrong is said above the button that pays. It warns and never blocks.

## Context

Faults that were paid for in the first real episode: too much happening for the length, lines too long for the shot, a direction that could be read two ways, and writing the model tried to draw. Quoted words that the audio line does not allow are already refused.

## Scope

- Lines too long for the shot
- Someone who walks away or goes out with nowhere to go
- Readable writing that is not said to be blank or out of focus

## Out of Scope

- Blocking a render
- Too much movement for the length. It was planned, tried and left out (see below)
- Anything that needs a model to judge

## Acceptance Criteria

- [x] A prompt with a known fault shows a warning before the button that pays
- [x] The prompts of the takes that were kept in the first real episode raise few warnings, and the numbers are recorded
- [x] The same warnings are in `mstudio shoot --dry-run`

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

None.

## Files likely touched

- `src/mstudio/advice.py`, `page.py`, `cli.py`
- `ui/src/steps.tsx`

## Technical Notes

Each check was tried on the first real episode's 19 clips, two of which belong to a shot that was dropped, and on that season's 85 shots.

- **Nowhere to go** warned on two clips, both rejected, where someone walked through a wall. It did not warn on the wording that fixed it.
- **Writing** warned on none of the clips and on 13 of the 85 shots, nearly all of them notes, tickets, receipts or screens.
- **Too many words** warned on nothing. No shot in the season is over, so it is untested on a real fault.
- **Too much movement** did not work. Movements a second ran from 0.1 to 1.0 in the clips that were kept, and from 0.1 to 1.2 in those rejected, so a count says nothing about which will fail.

No kept clip raised a warning. The rules were adjusted on the same clips, so the second episode is the fairer test.

## Blockers

F07-S02.

---

*Created: 2026-12-28*
