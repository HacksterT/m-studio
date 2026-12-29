---
type: user-story
feature: F07
status: completed
created: 2026-12-28
priority: high
---

# F07-S04: Check what is said in a take

**Feature:** F07, Settle It Before Paying
**Priority:** Must-Have

## Summary

Each finished take is heard by the speech model on this Mac and compared with its words. The result is shown beside the take, and how often it agrees with Troy's choices is counted.

## Context

Takes were checked by hand. Comparing the words is reliable, since captions already do it with the same model. Checking faces, movement, eyelines and stray text needs a model that looks at frames, which media-services does not offer.

## Scope

- Every new take is heard after it renders, for free
- The result beside each take: the words are right, or what was heard instead, and when the speech starts and stops
- `mstudio heard`, which hears the takes not heard yet and counts agreement with the choices made

## Out of Scope

- Who is in the picture, how they move, where they look, stray text. That is a story for media-services first
- Choosing or rejecting a take

## Acceptance Criteria

- [x] Each take shows whether its words match, and what was heard if not
- [x] Speech in a shot where no one speaks is said
- [x] A missing speech model never stops or fails a render
- [x] How often it agrees with the takes chosen is recorded with the episode

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

None.

## Files likely touched

- `src/mstudio/heard.py`, `page.py`, `server.py`, `cli.py`
- `ui/src/steps.tsx`

## Technical Notes

`heard.json` and `picks.json` are both kept with the episode, and the agreement is counted from them, so it is never out of step with a choice that changes.

A take is compared with the words it was sent, which may not be the script's any more.

On the 19 clips of the first real episode it was right about all seven that were kept. Of the 12 passed over it faulted four: a line repeated, a word added, sobbing heard as words, and one "You" that is probably not there, which this model tends to hear in near silence. The other eight say their words and were rejected for what they show. **So a pass here means very little, and a fault is worth a look.**

Suggesting where to trim was in the plan. The times of the speech are shown instead, since the trims in that episode were decided by movement.

## Blockers

F07-S03.

---

*Created: 2026-12-28*
