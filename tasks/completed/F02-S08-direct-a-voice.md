---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S08: Direct how a line is spoken

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

A voiceover line can carry Grok's speech tags, such as `[sigh]` or `<soft>words</soft>`, and can be edited in the Cut step. The tags direct the voice and never reach a caption. Shots with dialogue ask the video model for matched lips and natural faces, in the words xAI's own example uses.

## Context

Voiceover is made by text to speech, which documents these tags. Clips are made by the video model, which documents none, so their delivery stays described in plain words.

## Scope

- Send a voiceover line's tags, and leave them out of captions and of the match between a line and its note
- Edit a voiceover line on the page, with the limit kept as for a shot's words
- One sentence about lips and faces in the prompt of every shot with dialogue

## Out of Scope

- A list of tags here. media-services keeps it, and refuses an unknown tag before it is paid for
- Tags in a shot's spoken words

## Acceptance Criteria

- [x] The line is sent as written, tags included
- [x] Captions show only what is heard
- [x] A line of tags alone, or one changed elsewhere, is refused, and the script and approval stay as they were
- [x] Takes already chosen are not marked old by the new sentence

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

- [ ] Make a tagged line and listen to it

## Files likely touched

- `src/mstudio/script.py`, `words.py`, `captions.py`, `prompt.py`, `server.py`, `ui/src/steps.tsx`

## Technical Notes

The sentence sits outside the part of a prompt that decides whether a take is old.

## Blockers

None.

---

*Created: 2026-12-28*
