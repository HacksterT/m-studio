---
type: user-story
feature: F07
status: completed
created: 2026-12-28
priority: high
---

# F07-S01: See and hear an episode before a clip is paid for

**Feature:** F07, Settle It Before Paying
**Priority:** Must-Have

## Summary

A Storyboard step between Plan and budget and Shots. It shows every shot's opening picture in order, and plays them for each shot's planned length with the lines and voiceover read aloud, so a rough episode can be judged while changing it still costs cents.

## Context

The page went from the budget to rendering shots one at a time. A shot could open on a still or on an earlier shot's last frame, but the openings were never seen together, and most rejected takes of the first real episode went wrong in ways a still would have shown.

## Scope

- A Storyboard step, with each shot's opening chosen by the same controls the Shots step has
- A player: pictures, lines, voiceover and a caption, from any point
- Reading every line in its character's voice, under a cent each, from the episode's own limit
- A warning when a shot's lines, once read, run longer than the shot

## Out of Scope

- A button that makes every still at once. A still told only the shot's own words draws any moment of it, so each needs a prompt first
- An approval of its own. Nothing depends on one until runs are unattended, and going on is Troy's choice
- Movement, which a still cannot show

## Acceptance Criteria

- [x] All of an episode's openings are seen in order, and played with its voices, before any clip is paid for
- [x] A shot that carries on from one with no take yet shows that one's opening, and says so
- [x] A line heard before, in an audition too, is not paid for again. Another voice or other words is a new line
- [x] Nothing is read without an approved budget
- [x] An episode with a clip is past this step, so one already made is not sent back to it

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

Storyboard one real episode, to see whether it cuts the number of takes. Not done yet: it spends money, so it is Troy's to do.

## Files likely touched

- `src/mstudio/page.py`, `vo.py`, `voices.py`, `server.py`, `tests/test_board.py`
- `ui/src/storyboard.tsx`, `board.ts`, `next.ts`, `steps.tsx`, `App.tsx`

## Technical Notes

Readings are kept where auditions are, by voice and words. They never reach a cut. The voiceover read here is the real one.

The step now stays in the page's address. Without that, the page left a step the moment it was done, and nobody saw the board they had finished.

## Blockers

None.

---

*Created: 2026-12-28*
