---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S06: Start a shot from a still, or from the last frame

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

Each shot can open on a frame that is seen before it is paid for: a new still, or the last frame of the shot before. Until now every shot was built fresh from portraits and a place, so the setting could change between two shots of one scene.

## Context

F01-S04 left out starting a shot from another's last frame. media-services takes a first frame together with reference pictures and voices on the 1.5 model, where it is `<IMAGE_0>` and the references follow it.

## Scope

- A choice in each shot: portraits and place, a new still, or the last frame of the shot before
- Two stills at a time, made from the people in the shot and a frame of the nearest earlier shot in the same place
- The frame shown before the shot is rendered, with the price
- A place is described as the setting, not as an object
- A take made from another start says so

## Out of Scope

- Choosing the start for the reader
- A frame other than the last one, a pinned last frame, or keyframes
- Commands for this. `mstudio shoot` follows what was chosen on the page

## Acceptance Criteria

- [x] A shot that starts from a frame is sent it, its portraits and its voices, with the pictures numbered to match
- [x] The place's own picture is left out when a frame shows the place
- [x] Stills are paid for from the episode's approved limit, and spoken words are not in their prompt
- [x] A still paid for and not copied here is fetched without paying again
- [x] A shot that waits for the one before it is not rendered or priced, and the others go on
- [x] Choosing another take of the shot before marks the takes that continued it
- [x] Takes made before this are not marked as changed

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

- [ ] Whether a real shot holds its place from a first frame. Only a paid render shows it

## Files likely touched

- `src/mstudio/starts.py`, `tests/test_starts.py`: new
- `src/mstudio/prompt.py`, `shoot.py`, `media.py`, `page.py`, `server.py`, `assets.py`, `cli.py`
- `ui/src/steps.tsx`, `next.ts`, `api.ts`, `style.css`

## Technical Notes

The choice is kept in the episode's `starts.json`. It is not one of the files an approval covers, since it adds a cent and the limit still holds.

The image model takes 5 pictures, so a still has each person's face first, then what they wear.

A shot opened on a last frame repeats that frame once at the join. Faces can drift when several are chained, so a new still is better for a new angle.

## Blockers

None.

---

*Created: 2026-12-28*
