---
type: user-story
feature: F07
status: completed
created: 2026-12-29
priority: high
---

# F07-S07: Read the story first, then make it scene by scene

**Feature:** F07, Settle It Before Paying
**Priority:** Must-Have

## Summary

The page begins with a Story step: every episode of the season to go through in order, each read as a story and then scene by scene with its prompts, and all of it open to change. The Storyboard and Shots steps become one Scenes step, where each scene has what happens, how you get to it, and its clip.

## Context

The page never showed the `## Script` section, so an episode could only be read as a table of prompts. The Storyboard step (F07-S01) was named for the story and showed only opening pictures, which a new episode does not have yet, and it repeated the controls of the Shots step after it.

## Scope

- A Story step before Cast, with the season's episodes to pick from and a way on to the next
- The story, each scene's prompt, its voiceover, its words on screen, the verse and the end card, to read together
- Editing the story, a prompt, a line of voiceover, or the whole script, checked before it is saved
- Lines that the story has and no scene says, and the other way round
- One Scenes step, showing what each way into a scene would open on and which usually suits
- "Scene 3" on the page for what the script calls E01-S03

## Out of Scope

- Hearing the lines in the Story step. That needs voices and a budget, which come later, so it is in Scenes
- Changing the scenes when the story changes, or the story when they do. The page only says that they differ
- Any model reading the story

## Acceptance Criteria

- [x] An episode opens on its story until it is settled, and one with a budget already approved counts as settled
- [x] The season can be read from the first episode to the last without leaving the step
- [x] An edit that would not read as a script is refused in sight of what was typed, and nothing is changed
- [x] An edit left unsaved is still there after looking at another episode, until the page is reloaded
- [x] Each scene shows its prompt, the ways to get to it with their pictures, and its takes, in that order
- [x] An approved limit is kept by a saved edit, as it was before

## Test Plan

### Automated

- [x] `uv run pytest`, against the fake media-services
- [x] `npm test` in `ui/`

### Manual (Troy's Mac)

Read the season in it, and make one episode with the Scenes step.

## Files likely touched

- `src/mstudio/story.py`, `script.py`, `series.py`, `words.py`, `starts.py`, `page.py`, `server.py`
- `ui/src/story.tsx`, `tale.ts`, `scenes.tsx`, `words.tsx`, `play.tsx`, `rough.ts`, `names.ts`, `next.ts`, `App.tsx`

## Technical Notes

- Whether a scene stays in the same place comes from the places in its `Refs`, and from "Flashback" at the start of its prompt. Time passing in one place is not seen, so the page says "usually".
- A line counts as said if its words are in a row in the scenes' lines or in the voiceover. A line split between two scenes is not reported.
- Settling is not an approval and is not withdrawn by an edit. Edits go on through the whole episode, and each would otherwise send the page back to its first step.

## Blockers

None.

---

*Created: 2026-12-29*
