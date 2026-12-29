---
type: prd
feature: F07
status: active
created: 2026-12-28
priority: high
---

# F07: Settle It Before Paying

## Overview

**Feature:** Decide an episode where deciding is cheap, and check by machine what was checked by hand
**Problem:** The first real episode took 17 finished clips and $20.74 to get seven shots. By our own count, none of the ten rejected takes failed on acting or voice. They failed on things that could have been settled before any video was paid for.
**Goal:** Fewer takes for each shot kept, with Troy deciding on the story, the storyboard and the final cut.

## Context

This was parked as F06-S01 after the first real episode, and is too big for one story. It is F07 because the roadmap gives F03, F04 and F05 to other work, and it does the first part of F03.

## Stories

| ID | Title | Priority | Status |
|----|-------|----------|--------|
| F07-S01 | See and hear an episode before a clip is paid for | Must-Have | Done |
| F07-S02 | Suggest a prompt on the page | Must-Have | Done |
| F07-S03 | Check a prompt before paying | Must-Have | Done |
| F07-S04 | Check what is said in a take | Must-Have | Done |
| F07-S05 | One more take by itself | Nice-to-Have | Waits for two episodes |
| F07-S06 | Read a season for what does not hold | Should-Have | Done |
| F07-S07 | Read the story first, then make it scene by scene | Must-Have | Done |

A story's file is in `backlog/` until it is started and `completed/` once it is done.

## Non-Goals

- Rewriting scripts, dialogue or Scripture
- Spending outside an approved limit, or approving anything for Troy
- Extending clips for dialogue. It was tried once and the sound was bad
- Another provider, or any call that does not go through media-services

## Dependencies

- A check of the picture needs a model that looks at frames, offered by media-services. It has no story there yet.

## Success Metrics

- The second episode takes fewer clips for each shot kept than the first, which took 2.4.
- An episode costs about $15 instead of about $21. This is an estimate.

## Open Design Decisions

- Whether the storyboard should have an approval of its own. It has none now. Unattended runs would need one.

## Premortem

- **The storyboard adds work and saves nothing.** A still cannot show movement, and movement caused many of the rejects. The second episode is the test, and the step can be passed by.
- **Warnings are wrong so often that they are ignored.** They are measured against the first episode's real takes (S03).
- **A check is trusted further than it sees.** It says only what was heard, and never that a take is good (S04).
- **A retry spends on what a retry cannot fix.** It waits for evidence (S05).

---

*Created: 2026-12-28*
