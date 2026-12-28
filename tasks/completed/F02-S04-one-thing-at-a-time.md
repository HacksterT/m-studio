---
type: user-story
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02-S04: One thing to do at a time

**Feature:** F02, Review Studio
**Priority:** Must-Have

## Summary

The page says what to do next, shows one choice at a time, and keeps the button that moves a step forward at its end. In its first real use, every picture was open to choose at once, the paid button came before the choices, and nothing said what followed.

## Context

`page.py` already works out each step's state. The page only listed it. The order of work was in the reader's head.

## Scope

- A bar that stays in view and names the next action, with a button that goes to it
- One picture or shot open to choose, the finished ones folded away, and the rest a click away
- A step's main button at its end, gray until the step is ready for it, with the reason
- The portrait already chosen beside the takes made from it, in the page and enlarged
- One shot named as the test before the rest are rendered, and why there are several takes
- Pictures called by readable names

## Out of Scope

- New steps, or any change to what is approved
- Choosing for the reader

## Acceptance Criteria

- [x] Following only what the bar says takes the sample from nothing to a finished file
- [x] The main button of Cast is off while a picture waits to be chosen
- [x] The rest of the shots cannot be rendered from the page before one has been tried
- [x] A shot is offered for choosing once all its takes have arrived
- [x] A shot with a take chosen is not rendered again by "Render the rest", and is not in its price
- [x] A picture chosen while others are being made does not add to what that run pays for
- [x] No button comes back on between a job ending and its result showing

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`, for the next action in every state

### Manual (Troy's Mac)

None. A script followed the bar through the sample in headless Chrome.

## Files likely touched

- `ui/src/next.ts`, `next.test.ts`: new
- `ui/src/App.tsx`, `parts.tsx`, `steps.tsx`, `voices.tsx`, `edit.tsx`, `style.css`
- `src/mstudio/page.py`, `refs.py`, `server.py`

## Technical Notes

`mstudio shoot` still renders every planned take. Only the page leaves out shots that are already chosen, so choosing early there gives up the takes not yet made. "Pay for one more take" brings one back.

The test shot is the one with the most faces, then speech, then the lowest price. Its take counts toward the plan.

The editor appears after the first cut, since there is nothing to watch or change before it.

## Blockers

None.

---

*Created: 2026-12-28*
