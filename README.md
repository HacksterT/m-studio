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
  lettering.json  logo.png            how notes look and what the end card says. Both optional
  season-01/e01/
    script.md                         script, shots, voiceover, overlays, verse card
    approvals.json  spend.jsonl       what Troy approved, and every paid request
    picks.json                        which take each shot uses
    timeline.json                     how the takes, sound, notes and cards become one video
    captions.json                     when each spoken line is said
    suggestions.json                  wordings left for Troy to look at
    heard.json                        what was really said in each take
    takes/  vo/  out/                 renders and the finished cut
docs/
  episode-format.md                   how script.md is laid out
  story-check.md                      reading a season for what does not hold, before any picture
  microdrama-workflow.md              making clips by hand, and what the paid tests taught
  roadmap.md                          what comes after the first episode
  decisions/                          why the stack and boundaries are what they are
tasks/                                PRDs: backlog/, active, completed/
src/mstudio/  tests/                  the mstudio command, and the page's server
ui/                                   the studio page
scripts/                              start and stop the studio page
fonts/                                every font words are drawn with, and its licence
```

A new season is a `season-02/` folder. A new series is a new folder under `series/`, with its own local git repo so its scripts have history. Its media is ignored there too.

## Status

The studio can read a script, check it, price it, hold an approved budget, make the cast pictures, render the shots, join them into a video with voiceover, music, notes, captions and cards, and hand over the cut Troy approves, on a page or by command. It has not made a real episode yet. The plan is [F01](tasks/F01-episode-pipeline.md), the steps themselves, and [F02](tasks/completed/F02-review-studio.md), the page.

```bash
uv sync
uv run mstudio check sample            # check every script in a series
uv run mstudio plan sample/s01e01      # an episode's shots, pictures, takes, overlays and cost
uv run mstudio status sample/s01e01    # what is approved, spent and left
uv run pytest                          # offline, and needs only the sample
```

Prices come from media-services, which has to be running for them. Set `MSTUDIO_MEDIA_URL` if it is not at `http://127.0.0.1:8410`.

Only Troy approves spending: `mstudio approve sample/s01e01 plan --budget 30` for an episode, or `mstudio approve sample refs --budget 6` for a series' cast pictures. The limit is a total, so it includes what is already spent. Changing the script, `assets.md` or `refs.json` withdraws the approval. A request whose real cost is not known counts at its estimate.

## The studio page

```bash
scripts/m-studio-start.sh     # builds it, starts it and opens http://127.0.0.1:12290
scripts/m-studio-stop.sh
```

It follows an episode through six steps: story, cast, plan and budget, scenes, cut, release. A scene there is what the script and the commands call a shot. Each button does what the matching command below does, so the page and the commands can be mixed. The green bar says what to do next, and the button that moves a step forward is at its end. Buttons that spend show their price and stay off until Troy approves a limit on the page or with `mstudio approve`.

The button at the top says whether media-services is connected. The scripts never start or stop it. Without it the page works, apart from making new pictures, clips and voiceover. Starting or stopping leaves a studio alone while it is busy with a job.

The Story step is for reading. It lists the season's episodes to go through in order, and shows one as its script tells it, then scene by scene with each prompt, voiceover line and word on screen. All of it can be edited there, a piece at a time or as the whole script, which is checked before it is saved. The script tells an episode twice, as a story and as shots, and only the shots are made, so the page lists any line that one has and the other does not. "This story is right" is kept in the episode's `story.json`. It allows no spending, and later edits leave it.

The Cast step opens with the characters as `bible.md` describes them, read from its `## Characters` section, where each `###` heading begins with the name. It also lets each voice be heard saying a line from the episode before it is chosen. Clips take only media-services' built-in voices, and the voiceover can use a custom one.

The Scenes step makes the episode one scene at a time: what happens in it, how you get to it, and its clip. It can also play the whole episode from its opening pictures with the lines read aloud, to find what is wrong while changing it costs cents. A reading costs under a cent and never reaches the cut.

Each scene can start from its portraits and place, from a new still, or from the last frame of the one before. The page shows what each would open on, and says which usually suits, from whether the place in `Refs` changed. It cannot tell that time has passed. When that one is somewhere else, as a flashback is, the last frame of the nearest earlier shot in the same place is offered too. A new still has its own prompt there, for the one moment it shows, and only the people it names are drawn from their portraits. The frame is shown before the shot is paid for. The choice is kept in the episode's `starts.json`, and `mstudio shoot` follows it.

Saving an edit changes `script.md`, and approves the same limit again if it was in force, as the button says.

An agent can leave a better wording there, for a shot or for its still, and why. It changes nothing until Troy uses it, edits it or dismisses it:

```bash
uv run mstudio suggest sample/s01e01 E01-S04 "<all of its words>" --why "One movement at a time"
uv run mstudio suggest sample/s01e01 E01-S04 "<one moment>" --why "..." --still
```

What often goes wrong with a shot's words is said above the button that pays: more speech than the shot has time for, someone who leaves without a way to go, and writing the model would make up. These are free, stop nothing, and are in `shoot --dry-run` too.

Each new take is heard by the speech model on this Mac, for free, and compared with its words. The result is beside the take. It hears and does not see: a take can say its lines and still show the wrong thing.

The Cut step has an editor for everything in `timeline.json`: trims, order, words placed by dragging, voiceover, music and cards. It saves as you go, and lists what would stop the cut. A new line of voiceover can be written there too: pause a scene where it should start, press "Add a voiceover" and type it. It is read first, and only then added to the script and the cut, with the approved limit kept. The words are drawn by FFmpeg, so they look as they will in the finished file.

Only this Mac can open it. The rest of this file is the same work from the command line.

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

`mstudio heard sample/s01e01` hears any take not heard yet, and counts how often the check agreed with the takes chosen. It needs the speech model that captions use.

`--shots E01-S02,E01-S06` limits any `shoot` to those. Read the dry run first: it shows who the studio thinks says each line, and which notes it left out.

`voices.json` gives each speaking character a preset voice id from media-services, as `{"MARA": "iris", "voiceover": ""}`. A shot whose speaker has none is not sent.

Stop it at any time and run it again. It finds the clips it already sent and pays for nothing twice, in a fresh checkout too. A clip withheld by moderation is billed, so the rest of that shot is held until its words change or `--again` asks for it.

## Making the cut

```bash
uv run mstudio vo sample/s01e01                   # voiceover lines that have no file. Paid, under a cent
uv run mstudio timeline sample/s01e01             # writes timeline.json, or puts new picks into it
uv run mstudio captions sample/s01e01             # times the spoken lines, on this Mac. Free
uv run mstudio cut sample/s01e01                  # joins it all into out/cut.mp4. Free
uv run mstudio export sample/s01e01               # copies the approved cut to out/sample-s01e01.mp4
```

Music is found by name in the series' `audio/` folder: `theme` and `sting`, in any common sound format.

A voiceover file already in the episode's `vo/` always wins, so a line recorded or made anywhere else only has to be put there as `vo/E01-S05.wav` or `.mp3`. Otherwise `vo` makes it with the `voiceover` voice in `voices.json`, which can be any voice media-services lists, a cloned one included. `--again E01-S05` makes a new reading of that shot's lines, or `--again vo/E01-S05-2` of one of them, and keeps the old one in `vo/earlier/`. A line can direct its voice with Grok's speech tags, as in `[sigh] I should have <soft>mailed it.</soft>`. They are sent and never captioned, and media-services refuses one it does not know before it is paid for.

`timeline.json` is meant to be edited. Move a shot by moving its line. `start` and `end` trim a take, in seconds. `gain_db` makes something louder or quieter. Every time inside a shot counts from that shot's start, so nothing else needs changing. Running `timeline` again only puts in newly chosen takes.

The cut is 1080x1920 at 24 frames a second and -14 LUFS. A clip of another shape is cropped to fill the frame. Voiceover lowers whatever is under it, and a line that runs past the end of its shot is refused rather than cut off. FFmpeg comes from Homebrew's `ffmpeg-full`, or the folder in `MSTUDIO_FFMPEG_DIR`.

`export` copies out only the exact file Troy approved, with `mstudio approve sample/s01e01 cut`. Making the cut again needs a new approval.

## Words on screen

No video model writes any of them. They are drawn onto the finished picture with the fonts in `fonts/`, which needs the `ass` filter in `ffmpeg-full`. A font that lacks a character is refused, and so are words in the top 10 or bottom 20 percent of the frame, where phone apps draw their own.

**Notes** come from the script's `## Overlays`, and each can be edited in the timeline:

```json
{"text": "I should have mailed it. (J.)", "style": "note", "x": 50, "y": 42, "turn": 2, "size": 84, "at": 0.5, "seconds": null, "font": null}
```

`x` and `y` are the centre of the words in percent of the frame, `turn` is in degrees, and `seconds` of `null` lasts to the end of the shot. `style` is `note` for handwriting or `printed` for a plain card, which is what a ticket, receipt or screen gets. `font` picks another from [fonts/](fonts/README.md). Items the script leaves to a person are listed and not drawn: add them to the shot's `overlays` yourself.

**Captions** use the script's exact words. A speech model on this Mac only says when each was spoken, and a line it hears differently is marked `CHECK`, because the take may be wrong. A voiceover line that a note already shows is not captioned. `captions.json` can be edited, and a line is timed again only when its take or words change. This needs two things once:

```bash
uv sync --group captions
export MSTUDIO_WHISPER_DIR=<media-services>/data/models/faster-whisper-small
```

**Cards** follow the last shot, in the timeline's `cards`: each verse over a blurred still, then the end card. A verse that differs from the script by one character is refused. The end card's lines come from the series' `lettering.json`, with `{reference}` for the episode's verse, and a script's own `## Series end card` replaces the first:

```json
{"note_font": "Caveat", "note_color": "#1F3A93", "note_opacity": 90, "end_card": ["A sample series.", "Read {reference}."]}
```

This is a file of its own, and not part of `assets.md`, so that changing a font does not withdraw the approval to spend.
