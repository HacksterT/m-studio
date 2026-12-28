---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S05: Work through the shots in order

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

The Shots step lists every shot in script order and is worked one at a time: render a take, watch it, use it or pay for another. F02-S04 moved shots into groups and put a suggested test shot first, which made the earlier ones look missing.

## Context

`next.ts` names the next action. `steps.tsx` draws the Shots step. A take's note keeps the prompt it was made from.

## Scope

- Every shot in order, whatever its state, with that state on its row
- The shot to work on is open, the others are closed, and any can be opened
- Using a take opens the next shot
- "Render all the rest" stays, beside the way on to the cut
- A take made before its script changed says so, and is not offered as the one to choose

## Out of Scope

- What is rendered or what it costs
- Rendering more than one job at a time

## Acceptance Criteria

- [x] The shots are listed in script order at every point
- [x] Following the bar renders, watches and uses one take of each shot in turn
- [x] "Render all the rest" renders only shots with no take chosen
- [x] A shot whose only takes are of earlier words asks for a new one

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

None. A script followed the bar through the sample in headless Chrome, three shots one at a time and the rest together.

## Files likely touched

- `ui/src/next.ts`, `next.test.ts`, `steps.tsx`, `api.ts`, `style.css`
- `src/mstudio/page.py`, `tests/test_server.py`

## Technical Notes

This replaces the suggested test shot of F02-S04. A take of earlier words still counts toward the number planned, since it was paid for.

## Blockers

None.

---

*Created: 2026-12-28*
