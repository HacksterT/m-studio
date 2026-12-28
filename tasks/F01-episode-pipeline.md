---
type: prd
feature: F01
status: active
created: 2026-12-28
priority: high
---

# F01: Episode Pipeline

## Overview

**Feature:** Episode pipeline, script to finished cut
**Problem:** A season can be written, with every shot described, and nothing turns a script into an episode. By hand it means attaching references, pasting every prompt and assembling each episode in Clipchamp.
**Goal:** A first real episode finished and approved, made from its script by commands in this repo, with Clipchamp never opened and every cost known before it was spent.

## Context

The scripts already have a strict format: each shot has an id, a length, reference tags, an audio line and a prompt. media-services already renders pictures, clips and narration on this Mac over HTTP. The missing piece is between them, and after them.

A real first episode is the test of the whole idea, so this feature ends with making one rather than with software being finished. What proves slow or awkward there decides what F02 is. The long-term aim is a studio that runs by itself between two reviews by Troy: the plan and budget, then the final cut.

## Stories

| ID | Title | Priority | Status |
|----|-------|----------|--------|
| F01-S01 | Read a script and plan an episode | Must-Have | Done |
| F01-S02 | Approvals, budgets and the media-services client | Must-Have | Done |
| F01-S03 | Make and choose the cast pictures | Must-Have | Done |
| F01-S04 | Render the shots and pick takes | Must-Have | Done |
| F01-S05 | Assemble the cut | Must-Have | Done |
| F01-S06 | Letter the cut: notes, captions and cards | Must-Have | Done |
| F01-S07 | Make a first real episode (kept privately) | Must-Have | Backlog |

A finished story's file is in `tasks/completed/`.

S01 comes first and S02 second. S03 and S04 need both. S05 mostly needs S01, so it can be built beside S03 and S04, and S06 follows it. S07 needs all six.

Seven stories is one over the usual limit. Six are building work, and the seventh is the episode itself.

## Agent handoff

Each story file is the whole prompt for one cloud-agent pull request. It carries its own context, scope, out of scope, acceptance criteria, test plan, and files likely touched. S07 is not a coding story and is not in this repo: it needs this Mac, paid renders and Troy, and its file is kept with the private series.

## Non-Goals

- No web page here. F02 is the page, and was moved ahead of S07 so the first episode is made with it.
- No unattended runs or automatic judging of takes (F03).
- No writing of scripts by a model (F04).
- No delivery into the Jot & Tittle app, and no posting anywhere (F05).
- No provider called directly. Everything goes through media-services.
- No general editor: no effects, keyframes or colour work.

## Dependencies

- media-services running on `127.0.0.1:8410` for S03, S04 and S07. S05 uses it for voiceover.
- Homebrew's `ffmpeg-full` for anything that draws text.
- A theme and a sting from Suno, made by Troy, for S07.

## Success Metrics

- Episode 1 is approved by Troy as good enough to release.
- It cost no more than its approved budget, and the total can be read from files here.
- Swapping one take and rebuilding the cut takes one command each and no other rework.
- Episode 2 needs no code change.

## Premortem

It is March, and this failed. The likely reasons:

- **The lead looked like a different person in every shot.** S07 starts with a cheap three-shot test, and stops there if the face does not hold.
- **The text looked cheap.** Handwriting placed badly on a blurred page reads as a sticker. S06 lets each note be positioned, and S07 treats this as a thing to judge. It may need a round of its own.
- **Money went quietly.** An agent re-rendered until it was happy. S02 refuses any render outside an approved limit.
- **Clips joined badly.** Room sound jumped at each cut, or audio drifted. S05 converts everything first, crossfades the sound at cuts and checks the length afterwards.
- **It became a video editor project.** The non-goals above, and F02 waiting until an episode exists.

## Open Design Decisions

- **Voiceover voice.** media-services' voices first, ElevenLabs if none fits. Troy decides by ear in S07.
- **Whether 720p enlarged to 1080x1920 is sharp enough** on a phone. S07 answers it. The alternative, 1080p from a first frame, gives up references and chosen voices.
- **How readable notes should be.** Handwriting in a real hand is slower to read than captions, and most people watch muted. S07 judges it.

---

*Created: 2026-12-28*
