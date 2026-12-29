---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S09: Say what a still shows

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

A new still gets a prompt of its own in the shot's card. Until now it was told the whole shot and asked for its first moment, and it drew a later one, with people who had not come in yet.

## Context

An image model draws everyone it is given a portrait of, and any moment it is told about. A shot that opens on one person alone could not have a still of that.

## Scope

- A box for what the still shows, filled at first with the shot's own words
- Only the characters named in it have their portraits sent
- The words last used are kept with the still, and offered again for the next ones

## Out of Scope

- Changing a still that is already made
- The script, and what the video model is sent

## Acceptance Criteria

- [x] What happens later in the shot is not sent when the still has its own words
- [x] A character who is not named is not cited, and no portrait of them is sent
- [x] Words that name no one send everyone in the shot, as before
- [x] OLD-JOEL can be called Joel when JOEL is not in the shot
- [x] The script and the budget's approval stay as they were

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

None. It was driven in headless Chrome on the sample.

## Files likely touched

- `src/mstudio/prompt.py`, `starts.py`, `page.py`, `server.py`, `tests/test_starts.py`
- `ui/src/steps.tsx`, `api.ts`

## Technical Notes

The price on the button is for every picture the shot could cite, so naming fewer people costs a little less than it says.

## Blockers

None.

---

*Created: 2026-12-28*
