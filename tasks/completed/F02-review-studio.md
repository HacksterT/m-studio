---
type: prd
feature: F02
status: completed
created: 2026-12-28
priority: high
---

# F02: Review Studio

## Overview

**Feature:** A page that follows an episode from its cast to its finished file
**Problem:** Everything the studio does is a command. Following the work means remembering which command comes next, and judging pictures and clips needs separate pages.
**Goal:** Troy makes an episode start to finish in the browser, seeing at each step what is done, what is next and what it costs.

## Context

This was planned for after the first real episode. Troy asked for the whole studio before starting one, so all of it comes first and F01-S07 waits for it.

The commands stay. The page calls the same functions, so the approvals, limits and files are the same, and either can be used at any time.

## Stories

| ID | Title | Priority | Status |
|----|-------|----------|--------|
| F02-S01 | Follow an episode on one page, from cast to release | Must-Have | Done |
| F02-S02 | Edit the cut on the page | Must-Have | Done |
| F02-S03 | Hear voices and choose them | Must-Have | Done |
| F02-S04 | One thing to do at a time | Must-Have | Done |
| F02-S05 | Work through the shots in order | Must-Have | Done |
| F02-S06 | Start a shot from a still, or from the last frame | Must-Have | Done |
| F02-S07 | Edit a shot's prompt on the page | Must-Have | Done |
| F02-S08 | Direct how a line is spoken | Must-Have | Done |
| F02-S09 | Say what a still shows | Must-Have | Done |
| F02-S10 | Start from the last frame of an earlier shot | Must-Have | Done |
| F02-S11 | Add a voiceover in the cut | Must-Have | Done |

Each story's file is beside this one.

## Agent handoff

Each story file is the whole prompt for one cloud-agent pull request. It carries its own context, scope, out of scope, acceptance criteria, test plan, and files likely touched.

## Non-Goals

- No writing of scripts or cast prompts on the page, apart from a shot's own words (S07). They are files, edited as files (F04 is the writing room).
- No unattended runs (F03).
- No general video editor.
- No access from another device. It can spend money, so it answers only this Mac.

## Dependencies

- media-services, for making anything new. The page opens without it and says so.
- Node, to build the page.

## Success Metrics

- An episode is made without typing a command.
- Nothing is paid for that was not approved, and every button that spends says how much.

## Open Design Decisions

None.

## Premortem

- **A stray click spends money.** Spending needs an approved limit, each button shows its price, and anything of $2 or more asks again (S01).
- **Another website sends it a request.** It answers only its own address and its own page (S01).
- **The page is closed or restarted during a render.** Work goes on in the server, the scripts leave a busy one alone, and a clip already sent is found again (S01).

---

*Created: 2026-12-28*
