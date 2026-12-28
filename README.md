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
tools/                                the script parser, until F01-S01 ports it
```

A new season is a `season-02/` folder. A new series is a new folder under `series/`, with its own local git repo so its scripts have history. Its media is ignored there too.

## Status

No studio code yet. The plan is [F01](tasks/backlog/F01-episode-pipeline.md), which takes a script to a finished episode.

```bash
node --test tools/episodes.test.mjs    # checks every script's shots and references,
                                        # in the sample and any private series here
```
