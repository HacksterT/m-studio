---
type: parking-lot-item
feature: F06
status: completed
created: 2026-12-28
priority: should-have
---

# F06-S01: Settle it before paying for video

**Feature:** F06, Parking Lot
**Captured from:** Troy asking, after making the seven shots of the first real episode by hand on the page, how to make the workflow more successful and more automated.
**Priority:** Should-Have

> It was bigger than one story, so it became [F07](../F07-settle-it-before-paying.md) on 2026-12-28. What is done and what is left is kept there, and the boxes below are not.

## Summary

Move the decisions about an episode to where they are cheap, and automate the checking that was done by hand. Making the first real episode took 17 finished clips and $20.74 to get seven shots. About $9.50 of that was the seven best takes. By our own count, none of the other ten failed on acting or voice. They failed on things that could have been settled before any video was paid for: which moment a shot opens on, who is in it, which way people move, too much action for its length, or the story itself. A flaw in the story was found at the last shot, after most of the money was spent.

## Context

Today the page goes from the cast to the plan to the shots, one at a time. A shot can open on a new still with its own prompt, or on the last frame of an earlier shot, but there is no view of all the openings together. Prompts are worked out in a chat and pasted into the page, and one take was paid for with the old wording because the paste never happened. Takes were checked by hand: a transcript against the script, and a sheet of frames for lips, exits and stray text.

## Scope

In this order, each useful without the next:

1. **Story check.** Before pictures are made, read the scripts of a whole season against their own Scripture and against each other, and list what does not hold. It lists problems and never rewrites.
2. **Storyboard.** Make every shot's opening still, show them in order on one page, and play them with the voiceover and spoken lines at the planned length, so a rough episode can be watched before any video is paid for. Troy approves the board.
3. **Suggested prompts on the page.** An agent leaves a suggested wording in the shot's card. Troy accepts, edits or dismisses it there. Nothing is copied from a chat.
4. **Prompt checks, free.** Warn about too many actions for the length, a spoken line too long for the shot, a direction that could be read two ways, readable writing, and quoted words the audio line does not allow.
5. **Take checks.** After each render, compare the spoken words with the script, look for the wrong people, a wrong exit, someone looking into the camera, and stray text, and suggest a trim. The result is shown beside the take.
6. **Limited retries.** One more take for a shot that failed its checks, inside the approved limit. Troy sees only the shots that still fail.

Troy approves three things: the story, the storyboard and the final cut.

## Out of Scope

- Rewriting scripts, dialogue or Scripture
- Spending outside an approved limit, or approving anything for Troy
- Extending clips for dialogue. It was tried once and the sound was bad
- Another provider, or any call that does not go through media-services

## Acceptance Criteria

- [ ] All of an episode's opening stills can be seen in order and played with its voices before any clip is paid for
- [ ] A suggested prompt can be accepted, edited or dismissed on the page, and never changes the script by itself
- [ ] A prompt with a known fault shows a warning before the button that pays
- [ ] Each take shows whether its spoken words match the script, and what else was found
- [ ] Take checks run beside Troy's own choices for two episodes, and how often they agree is recorded, before any retry is automatic
- [ ] An automatic retry never goes over the approved limit, and happens at most once for a shot

## Test Plan

### Automated

- [ ] `uv run pytest` offline, against the fake media-services and the sample
- [ ] `npm test` in `ui/`

### Manual (Troy's Mac)

- [ ] Storyboard one real episode with the page as it is now, before building anything, to see whether it cuts the number of takes

## Tasks

- [ ] Try the storyboard by hand on the second episode
- [ ] Split this into a feature with prd-creator, one story for each part of the scope that proves worth it
- [ ] Build the storyboard and the suggested prompts first
- [ ] Then the prompt checks and the take checks
- [ ] Then the retries, once the take checks have agreed with Troy for two episodes

## Files likely touched

- `src/mstudio/page.py`, `starts.py`, `prompt.py`, `shoot.py`, `server.py`
- `ui/src/steps.tsx`, `next.ts`

## Technical Notes

This is bigger than one story, and is parked as one because it was captured at the end of a long day. Parts 5 and 6 are most of F03 in `docs/roadmap.md`, which waits for two or three episodes to hold up.

Tradeoffs: the storyboard adds a review and roughly $2 an episode, and should bring an episode from about $21 to about $15, which is an estimate. A still cannot show movement, so a wrong exit can still happen. Comparing spoken words is reliable, since the speech model already used for captions does it on this Mac. Checking lips, movement and likeness needs a model that looks at frames. That is untested, and would have to be offered by media-services.

What worked in the first episode: one long shot for one emotional beat, opening on a chosen still or an earlier shot's last frame, only the people in the opening moment named in its still, and trimming a good take instead of paying for another.

## Blockers

The first episode's final cut should be finished before this is started.

---

*Created: 2026-12-28*
