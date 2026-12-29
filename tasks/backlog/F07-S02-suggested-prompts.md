---
type: user-story
feature: F07
status: draft
created: 2026-12-28
priority: high
---

# F07-S02: Suggest a prompt on the page

**Feature:** F07, Settle It Before Paying
**Priority:** Must-Have

## Summary

An agent leaves a suggested wording in a shot's card, with its reason. Troy uses it, edits it or dismisses it there, so nothing is copied out of a chat.

## Context

Prompts were worked out in a chat and pasted into the page. One take was paid for with the old wording because the paste never happened. `script.md` is the only copy of a shot's words, and only Troy saves a change to it, since saving also approves the limit again.

## Scope

- `mstudio suggest`, which leaves a wording for a shot or for its still, and why
- The suggestion in the shot's card, in Shots and in Storyboard

## Out of Scope

- Voiceover lines
- Any change to the script that Troy did not press for

## Acceptance Criteria

- [ ] Leaving a suggestion changes neither the script nor its approval
- [ ] Troy can use it as it is, edit it first, or dismiss it
- [ ] One made for words that have changed since is not shown
- [ ] A shot that is not there, or a suggestion that is what it says already, is refused

## Test Plan

### Automated

- [ ] `uv run pytest`, against the fake media-services
- [ ] `npm test` in `ui/`

### Manual (Troy's Mac)

None.

## Files likely touched

- `src/mstudio/suggest.py`, `cli.py`, `page.py`, `server.py`
- `ui/src/steps.tsx`

## Technical Notes

None.

## Blockers

F07-S01.

---

*Created: 2026-12-28*
