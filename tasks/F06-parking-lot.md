---
type: parking-lot
feature: F06
status: active
created: 2026-12-28
---

# F06: Parking Lot

## Purpose

A catch-all for smaller chunks of work that surface mid-task, during a simplify pass, a code review, or an open question, but don't warrant a full feature of their own (yet). Each item is a fully self-contained story file; this canvas exists only to give them a shared home and an F## namespace.

It is F06 because the roadmap already gives F03, F04 and F05 to other work.

## How items enter here

- Manually: someone says "park this" or "add to the parking lot: ..."
- Automatically: another skill or command finishes its main task and writes any leftover minor items here.

## How to check what's open

Do **not** read this file to find out what's pending or done. The file list *is* the status. From `tasks/`:

    ls F06-S*.md              # open parking-lot items
    ls completed/F06-S*.md    # done

Open a story only when you're about to triage or work it.

## Non-Goals

- This is not a substitute for scoping a real feature. If a parked item turns out to be bigger than one self-contained story, promote it: run `next-id.sh feature` and give it its own canvas via prd-creator.
- No status table is kept here. It would drift out of sync with the files.

---

*Created: 2026-12-28*
