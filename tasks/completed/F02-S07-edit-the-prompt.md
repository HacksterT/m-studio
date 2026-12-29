---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S07: Edit a shot's prompt on the page

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

A shot's words can be changed in its own card, saved to the script, and rendered again. Until now a fault seen in a take meant leaving the page to edit `script.md`, then approving the budget again.

## Context

`script.md` is the only copy of a shot's words. Changing it withdraws the episode's approval, which records the hash of the file.

## Scope

- Edit the words of one shot, and write only those into `script.md`
- Approve the same limit again in the same press, when it was in force
- Refuse words that would break the script, and an edit made over one from elsewhere

## Out of Scope

- A shot's length, pictures and audio line, and every other part of the script
- Rewriting or suggesting words

## Acceptance Criteria

- [x] Nothing else in the script changes
- [x] The button says that it keeps the limit, and by how much
- [x] An approval that was absent or already withdrawn is not brought back
- [x] Refused words leave the script and the approval as they were
- [x] Takes made from the earlier words say so, and the shot asks for a new one

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

None. It was driven in headless Chrome on the sample.

## Files likely touched

- `src/mstudio/words.py`, `tests/test_words.py`: new
- `src/mstudio/script.py`, `server.py`, `ui/src/steps.tsx`, `style.css`

## Technical Notes

Saving with the limit kept is an approval, so it is Troy's to press, like the Approve buttons.

## Blockers

None.

---

*Created: 2026-12-28*
