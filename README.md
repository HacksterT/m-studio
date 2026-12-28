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
  refs/  audio/                       chosen reference pictures and their takes, music
  picks.json                          which take of each picture was chosen
  voices.json                         each speaking character's voice, and the voiceover's
  season-01/e01/
    script.md                         script, shots, voiceover, overlays, verse card
    approvals.json  spend.jsonl       what Troy approved, and every paid request
    picks.json                        which take each shot uses
    timeline.json                     how the takes, voiceover and music become one video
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

The studio can read a script, check it, price it, hold an approved budget, make the cast pictures, render the shots and join them into a video with voiceover and music. It cannot add text yet. The plan is [F01](tasks/F01-episode-pipeline.md), which takes a script to a finished episode.

```bash
uv sync
uv run mstudio check sample            # check every script in a series
uv run mstudio plan sample/s01e01      # an episode's shots, pictures, takes, overlays and cost
uv run mstudio status sample/s01e01    # what is approved, spent and left
uv run pytest                          # offline, and needs only the sample
```

Prices come from media-services, which has to be running for them. Set `MSTUDIO_MEDIA_URL` if it is not at `http://127.0.0.1:8410`.

Only Troy approves spending: `mstudio approve sample/s01e01 plan --budget 30` for an episode, or `mstudio approve sample refs --budget 6` for a series' cast pictures. The limit is a total, so it includes what is already spent. Changing the script, `assets.md` or `refs.json` withdraws the approval. A request whose real cost is not known counts at its estimate.

## Making the cast

```bash
uv run mstudio refs make sample --episode 1       # four takes of each picture still needed. Paid
uv run mstudio refs sheet sample                  # writes a page showing every take
uv run mstudio refs pick sample MARA-front 3      # choose one
uv run mstudio refs make sample --again MARA-front  # four more, keeping the old ones. Paid
```

It goes in rounds, because a picture made from another waits until that one is chosen: make, look, pick, make again. Running `make` again never pays for what is already here. In a fresh checkout it fetches the chosen pictures back from media-services for free.

## Rendering the shots

```bash
uv run mstudio shoot sample/s01e01 --dry-run      # every prompt as it would be sent, and its price. Free
uv run mstudio shoot sample/s01e01 --draft        # one take of each shot at 480p. Paid
uv run mstudio shoot sample/s01e01                # every planned take still needed, at 720p. Paid
uv run mstudio takes sample/s01e01                # writes a page to play every take
uv run mstudio pick sample/s01e01 E01-S02 2       # choose one
uv run mstudio shoot sample/s01e01 --again E01-S02  # one more take, keeping the others. Paid
```

`--shots E01-S02,E01-S06` limits any `shoot` to those. Read the dry run first: it shows who the studio thinks says each line, and which notes it left out.

`voices.json` gives each speaking character a preset voice id from media-services, as `{"MARA": "iris", "voiceover": ""}`. A shot whose speaker has none is not sent.

Stop it at any time and run it again. It finds the clips it already sent and pays for nothing twice, in a fresh checkout too. A clip withheld by moderation is billed, so the rest of that shot is held until its words change or `--again` asks for it.

## Making the cut

```bash
uv run mstudio vo sample/s01e01                   # voiceover lines that have no file. Paid, under a cent
uv run mstudio timeline sample/s01e01             # writes timeline.json, or puts new picks into it
uv run mstudio cut sample/s01e01                  # joins it all into out/cut.mp4. Free
```

Music is found by name in the series' `audio/` folder: `theme` and `sting`, in any common sound format.

A voiceover file already in the episode's `vo/` always wins, so a line recorded or made anywhere else only has to be put there as `vo/E01-S05.wav` or `.mp3`. Otherwise `vo` makes it with the `voiceover` voice in `voices.json`, which can be any voice media-services lists, a cloned one included. `--again E01-S05` makes a new reading and keeps the old one in `vo/earlier/`.

`timeline.json` is meant to be edited. Move a shot by moving its line. `start` and `end` trim a take, in seconds. `gain_db` makes something louder or quieter. Every time inside a shot counts from that shot's start, so nothing else needs changing. Running `timeline` again only puts in newly chosen takes.

The cut is 1080x1920 at 24 frames a second and -14 LUFS. A clip of another shape is cropped to fill the frame. Voiceover lowers whatever is under it, and a line that runs past the end of its shot is refused rather than cut off. FFmpeg comes from Homebrew's `ffmpeg-full`, or the folder in `MSTUDIO_FFMPEG_DIR`.
