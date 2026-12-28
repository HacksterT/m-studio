# m-studio

A studio for making microdramas: short vertical episodes, written, rendered and assembled on one Mac. Everything about a series lives in one folder, from the concept to the finished file.

This repo is the studio, not the shows. Real series are private: `series/` is ignored apart from `series/sample/`, an invented one that the tests use.

## How an episode is made

```
write -> GATE 1: plan and budget -> render shots -> pick takes -> assemble -> GATE 2: final cut -> deliver
```

Troy reviews twice. Gate 1 approves the script, the cast and a spending limit before anything is paid for. Gate 2 approves the finished cut before it leaves. Everything between is meant to run by itself in the end; today people and agents do more of it by hand.

## Where things are

```
series/<series>/
  concept.md  bible.md  assets.md     the show: premise, characters, reference prompts
  refs.json                           which pictures each character, place and prop uses
  production.md  marketing.md         how it is made, how it is released
  refs/  audio/                       chosen reference pictures, music
  season-01/e01/
    script.md                         script, shots, voiceover, overlays, verse card
    takes/  vo/  out/                 renders and the finished cut
docs/
  episode-format.md                   how script.md is laid out
  microdrama-workflow.md              making clips by hand, and what the paid tests taught
  roadmap.md                          what comes after the first episode
  decisions/                          why the stack and boundaries are what they are
tasks/                                PRDs: backlog/, active, completed/
src/mstudio/  tests/                  the mstudio command
```

A new season is a `season-02/` folder. A new series is a new folder under `series/`, with its own local git repo so its scripts have history. Its media is ignored there too.

## Status

The studio can read a script, check it and plan an episode. It cannot render yet. The plan is [F01](tasks/F01-episode-pipeline.md), which takes a script to a finished episode.

```bash
uv sync
uv run mstudio check sample            # check every script in a series
uv run mstudio plan sample/s01e01      # an episode's shots, pictures, takes and overlays
uv run pytest                          # offline, and needs only the sample
```
