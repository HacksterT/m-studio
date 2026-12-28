---
type: prd
feature: F02
status: active
created: 2026-12-28
priority: high
---

# F02: Review Studio

## Overview

**Feature:** A page that follows an episode from its cast to its finished file
**Problem:** Everything the studio does is a command. Following the work means remembering which command comes next, and judging pictures and clips needs separate pages.
**Goal:** Troy makes an episode start to finish in the browser, seeing at each step what is done, what is next and what it costs.

## Context

This was planned for after the first real episode. Troy asked for it before starting one, so it comes first and F01-S07 is made with it.

The commands stay. The page calls the same functions, so the approvals, limits and files are the same, and either can be used at any time.

## Stories

| ID | Title | Priority | Status |
|----|-------|----------|--------|
| F02-S01 | Follow an episode on one page, from cast to release | Must-Have | Done |
| F02-S02 | Edit the cut on the page | Should-Have | Backlog |
| F02-S03 | Hear voices and choose them | Nice-to-Have | Backlog |

A finished story's file is in `tasks/completed/`. S02 and S03 get their files when the first real episode has shown what they need.

## Agent handoff

Each story file is the whole prompt for one cloud-agent pull request. It carries its own context, scope, out of scope, acceptance criteria, test plan, and files likely touched.

## Non-Goals

- No writing of scripts or cast prompts on the page. They are files, edited as files (F04 is the writing room).
- No unattended runs (F03).
- No general video editor.
- No access from another device. It can spend money, so it answers only this Mac.

## Dependencies

- media-services, for making anything new. The page opens without it and says so.
- Node, to build the page.

## Success Metrics

- Episode 1 is made without typing a command.
- Nothing is paid for that was not approved, and every button that spends says how much.

## Open Design Decisions

- **How much of the timeline S02 should edit.** Placing notes by hand is certain. Trimming shots and moving music wait to be asked for.

## Premortem

- **A stray click spends money.** Spending needs an approved limit, each button shows its price, and anything of $2 or more asks again (S01).
- **Another website sends it a request.** It answers only its own address and its own page (S01).
- **The page is closed or restarted during a render.** Work goes on in the server, the scripts leave a busy one alone, and a clip already sent is found again (S01).

---

*Created: 2026-12-28*
