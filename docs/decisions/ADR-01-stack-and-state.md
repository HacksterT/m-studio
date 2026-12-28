# ADR-01: Python, FFmpeg and files

**Date:** 2026-12-28
**Status:** Accepted
**Feature:** General

## Context

The studio has to parse scripts, call media-services over HTTP, join and letter video, and later show a review page. Troy asked for the best stack and for it to stay small.

## Decision

Python 3.12 with uv, FFmpeg for all video work, and a command-line tool first. When F02 needs a page: FastAPI with a React and Vite front end. State is plain files in each episode's folder, with no database.

## Why

It is the stack media-services already runs, so its FFmpeg lessons, text rendering and speech alignment carry over. Files can be read, compared and edited by a person or an agent, and scripts are files already.

## Alternatives Considered

- **Blood**: a two-week-old pre-alpha language with no way to play or write MP4 found in it.
- **Remotion or another React video renderer**: good for motion graphics, but this is mostly joining clips and drawing text, which FFmpeg does without a browser.
- **Node throughout**: the script parser exists in it, but it is 60 lines, and the speech tools are Python.
- **DaVinci Resolve scripting**: a real editor, but it needs the application open and does not suit unattended runs.

## Consequences

- The Node parser is ported in F01-S01 and removed.
- FFmpeg must be the `ffmpeg-full` build.
- No live editing surface until F02.
- Files have no locking, so one process works on an episode at a time.

---

*Recorded: 2026-12-28*
