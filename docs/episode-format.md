# How to read an episode script

Each episode has five parts:

1. **Script.** What happens, with dialogue.
2. **Shots.** One block per generation. Each shot is one clip of 6 to 10 seconds. `Refs` lists which reference images from the series' `assets.md` to attach. Append the `[STYLE]` block from that file to every prompt.
3. **VO.** Voiceover lines, generated separately in your voice tool and laid over the shot.
4. **Overlays.** Text you add in the edit: margin notes, receipts, phone screens. Never let the video model draw these.
5. **Verse card and end card.**

**Dialogue in shots:** lines in quotes inside a prompt are spoken on camera with native lip sync. Keep each on-camera line under about 12 words per clip; longer lines lip-sync badly. If a take's voice drifts, generate the line in your voice tool and use the video model's lip-sync or audio-reference mode instead.

**Runtime target:** 65 to 85 seconds before the end card.

## Format the tooling reads

One folder per episode, `series/<series>/season-NN/eNN/`, with the script in `script.md`. The first line is `# Episode N: Title`. Each shot is a line `**ENN-SNN** · <seconds>s · Refs: TAG, TAG · Audio: ...` followed by its prompt paragraph; every `Refs` tag must be a character, location or prop defined in the series' `assets.md` and have an entry in its `refs.json`. `mstudio check <series>` checks all of this and names the file and line of anything wrong.

A shot has dialogue when its audio line says `dialogue`, and not `no dialogue`.

Each line of dialogue belongs to whoever is named first in its sentence, or in the nearest sentence before that names anyone: in `Joel walks past Mara and says: "Late."`, Joel speaks. "Mara's hands" names no one. The speaker has to be in the shot's `Refs`.

A note to whoever finishes the cut is written `*(like this)*` in a shot's prompt. It is left out of what the video model is sent. The rest of the prompt and the whole audio line are sent as written, so neither should mention anything added in the edit.

Under `## VO`, each line is `- S05: "words"`. Under `## Overlays`, the simple form is `- S05: *words*` or `- S05, how it looks: *words*`. Anything else there, such as a nested list or a note after the words, is kept as written and listed by `mstudio plan` as needing a person. How it looks decides how it is drawn: print, typed, ticket, receipt, screen or phone makes a plain printed card, different or another makes a second handwriting, and everything else is the series' handwriting.

The sections are `Script`, `Shots`, `VO`, `Overlays`, `Verse card` (or `Verse cards`) and `Series end card`. Any other heading is an error, so a misspelled one cannot hide what is under it.

## Which pictures a shot gets

`series/<series>/refs.json` says which pictures from `assets.md` each tag attaches, by episode, because clothes change:

```json
{"MARA": [
  {"episodes": [1, 1], "pictures": ["MARA-front", "MARA-34", "MARA-full-coat"]},
  {"episodes": [2, 2], "pictures": ["MARA-front", "MARA-34", "MARA-full-dress"]}
 ],
 "from": {"MARA-34": "MARA-front", "MARA-full-coat": "MARA-front", "MARA-full-dress": "MARA-front"}
}
```

`from` says which picture another is made from. A character's prompt that says "same", as in "Same woman, three-quarter view", must be in it, since alone it would make a stranger.

Ranges include both ends. A tag has at most three pictures in an episode, since more blurs a likeness. Episode numbers here do not say which season, so a second season needs that added first.

