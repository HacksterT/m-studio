---
type: user-story
feature: F07
status: draft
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
- Too much movement for the length
- "Back" or "away" with nowhere to go
- Readable writing that is not said to be blank or out of focus

## Out of Scope

- Blocking a render
- Anything that needs a model to judge

## Acceptance Criteria

- [ ] A prompt with a known fault shows a warning before the button that pays
- [ ] The prompts of the takes that were kept in the first real episode raise few warnings, and the numbers are recorded
- [ ] The same warnings are in `mstudio shoot --dry-run`

## Test Plan

### Automated

- [ ] `uv run pytest`, against the fake media-services
- [ ] `npm test` in `ui/`

### Manual (Troy's Mac)

None.

## Files likely touched

- `src/mstudio/advice.py`, `page.py`, `cli.py`
- `ui/src/steps.tsx`

## Technical Notes

None.

## Blockers

F07-S02.

---

*Created: 2026-12-28*
