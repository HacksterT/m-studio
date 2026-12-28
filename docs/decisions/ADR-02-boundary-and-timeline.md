# ADR-02: Boundary with media-services, and our own timeline

**Date:** 2026-12-28
**Status:** Accepted
**Feature:** General

## Context

media-services renders single pictures, clips and narration and records their cost. Episodes, casts and cuts need a home, and Clipchamp needs a replacement. Grok reviewed the split and proposed it too.

## Decision

- m-studio calls media-services' HTTP API on `127.0.0.1:8410`. Not MCP, and not its files or database.
- Every take is copied into the episode folder, with the source run id beside it.
- A cut is described by `timeline.json`, a small format of our own. Shots are named by id, and every time inside a shot is measured from that shot's start.
- Every clip is converted to 1080x1920, 24 frames a second and 48 kHz stereo before joining.

## Why

Another studio on this Mac already works over the same API. Copies mean deleting a render there cannot break an episode here. Times relative to a shot survive reordering and swapping takes. Clips from different models differ in size and audio rate, and some have no audio at all, so they cannot be joined as they arrive.

## Alternatives Considered

- **OpenTimelineIO**: a standard that opens in other editors, but far more than an episode of ten shots needs. It can be an export later.
- **MCP between the two**: made for agents. A second process on media-services' data can also record one render's cost twice (its F04-S37).

## Consequences

- media-services must be running to render, though not to assemble.
- Clips take twice the disk space.
- A cut cannot be opened in another editor, only its finished file.
- 720p footage is enlarged to 1080x1920, which is soft but suits overlays and phones.

---

*Recorded: 2026-12-28*
