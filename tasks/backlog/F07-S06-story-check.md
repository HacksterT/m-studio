---
type: user-story
feature: F07
status: draft
created: 2026-12-28
priority: medium
---

# F07-S06: Read a season for what does not hold

**Feature:** F07, Settle It Before Paying
**Priority:** Should-Have

## Summary

A guide for reading a whole season against its own Scripture and against itself before any picture is made. It lists problems and never rewrites.

## Context

A flaw in the first real episode's story was found at its last shot, after most of the money was spent. `mstudio check` finds what is wrong with a script's format, and cannot tell whether its story holds.

## Scope

- `docs/story-check.md`: what to read, in what order, what to ask of it, and how to report it

## Out of Scope

- A command. Reading a story needs a reader, and an agent already is one
- Rewriting scripts, dialogue or Scripture

## Acceptance Criteria

- [ ] An agent given only the guide and a series can produce the list
- [ ] Each problem names the episodes and lines, says why it does not hold, and offers no rewrite unasked
- [ ] It was tried on a real season, whose list stays in that series' own repo

## Test Plan

### Automated

- [ ] None. It is a document

### Manual (Troy's Mac)

None.

## Files likely touched

- `docs/story-check.md`, `README.md`

## Technical Notes

None.

## Blockers

None.

---

*Created: 2026-12-28*
