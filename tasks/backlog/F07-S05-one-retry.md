---
type: user-story
feature: F07
status: draft
created: 2026-12-28
priority: medium
---

# F07-S05: One more take by itself

**Feature:** F07, Settle It Before Paying
**Priority:** Nice-to-Have

## Summary

A shot whose only take failed its checks gets one more, inside the approved limit. Troy sees only the shots that still fail.

## Context

Every other take is asked for by Troy. This would spend without a press, so it waits until the checks have earned it.

## Scope

- One more take, once, for a shot that failed the checks of F07-S04

## Out of Scope

- Going over the approved limit
- Rewriting a prompt before trying again

## Acceptance Criteria

- [ ] It never goes over the approved limit, and happens at most once for a shot
- [ ] It is off until the checks have agreed with Troy's choices for two episodes, and that is recorded

## Test Plan

### Automated

- [ ] `uv run pytest`, against the fake media-services
- [ ] `npm test` in `ui/`

### Manual (Troy's Mac)

None.

## Files likely touched

- `src/mstudio/shoot.py`, `server.py`

## Technical Notes

In the first real episode most rejected takes said their words correctly and were rejected for movement or framing. A retry on words alone would have helped little.

## Blockers

Two finished episodes with F07-S04's checks. Better: a check of the picture, which media-services would have to offer.

---

*Created: 2026-12-28*
