---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S10: Start from the last frame of an earlier shot

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

A shot can open on the last frame of the nearest earlier shot in the same place, not only on the shot right before it. A scene that is interrupted, by a flashback for one, can then pick up exactly where it stopped.

## Context

"Last frame of" offered the shot before and nothing else. After an interruption that is the wrong place. A new still built on the right frame comes close to it, and is not it.

## Scope

- A second "Last frame of" button, when the nearest earlier shot in the same place is not the one before
- `starts.json` records which shot it is, as `of`

## Out of Scope

- Any frame but the last one
- A list of every earlier shot

## Acceptance Criteria

- [x] The shot opens on the last frame of the chosen take of the shot named
- [x] The shot right before is still offered, and an existing `starts.json` means what it did
- [x] A shot that does not come earlier is refused, and one that is gone says so
- [x] Choosing another take of the named shot marks the takes made from it as old

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

None. It was driven in headless Chrome on the sample.

## Files likely touched

- `src/mstudio/starts.py`, `page.py`, `server.py`, `tests/test_starts.py`
- `ui/src/steps.tsx`, `api.ts`

## Technical Notes

The same place is found as it is for a new still: a shared place in Refs, and both flashbacks or neither.

## Blockers

None.

---

*Created: 2026-12-28*
