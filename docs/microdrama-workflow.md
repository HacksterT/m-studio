# Making clips by hand in media-services

> Moved here from media-services on 2026-12-28. It covers the manual way, in the browser tabs, and holds what paid renders taught us about prompts, references and voices. The studio automates these steps (F01). "The tabs" are media-services' tabs.

How to make a vertical, dialogue-driven episode with media-services: what to do in which tab, in what order, and what it costs. Prices and limits are as of 2026-12-23, and the dialogue setup was tested on 2026-12-28. In that repo, run `uv run media-services check-lineup` to see whether xAI has changed its models or image prices since.

## The short version

1. Write the episode as scenes of 15 seconds or less.
2. Make one reference picture per character and per location, once, and reuse them all season.
3. Draft on Video 1.5 Lite. Render finals on Video 1.5.
4. When a shot has to pick up where the last one stopped, use **Start the next shot from this clip's last frame**.
5. Join the clips, add captions and music. The studio does this (F01-S05 and F01-S06).

A 90-second episode is six 15-second clips. At one final take each on 1.5 at 720p with three reference pictures, that is **$12.78**. Retakes are the real variable, which is what drafting on Lite is for.

## Choose how each shot is made

There are two ways to get a character on screen, and they trade different things away.

| | From references | From a first frame |
|---|---|---|
| Model | Video 1.5 only | Lite for drafts, 1.5 for finals |
| You supply | Character and location pictures, up to 14 | One finished still of the opening composition |
| Voice | Up to 3 preset voices | Whatever xAI generates |
| Top resolution | 720p | 1080p, native on 1.5 and upscaled on Lite |
| 15 seconds costs | $2.10 at 720p, plus $0.01 per picture | $3.75 at 1080p or $2.10 at 720p on 1.5; $0.45 at 720p on Lite; plus $0.01 |
| Gives up | 1080p, and exact control of the opening frame | Control over who sounds like what |

**Use references for anything with dialogue.** A preset voice is the only control here over how a character sounds, so it is the way to keep them sounding like the same person from clip to clip. The price is 720p.

**Use a first frame for shots without speech:** establishing shots, inserts, reactions. You control the composition exactly and can have 1080p.

Pick one resolution for the whole episode. Cutting between 720p dialogue and 1080p inserts shows.

## 1. Write to the clip

A clip is at most 15 seconds, and speech fits at about 2.5 words a second. That makes **about 37 words the ceiling for a full clip**, and fewer if you want pauses, which drama does.

Plan each clip as one scene beat: one location, two or three people, one turn in the story. A clip can hold a cut, so a wide shot followed by an over-the-shoulder is one render, not two.

Keep a table like this for the episode. It becomes your render list.

| Clip | Beat | Cast | Location | Words | Starts from |
|---|---|---|---|---|---|
| 1 | She finds the letter | Mara | Kitchen | 0 | Still |
| 2 | He walks in, she hides it | Mara, Joel | Kitchen | 24 | References |
| 3 | He asks what it was | Mara, Joel | Kitchen | 30 | Last frame of 2, plus references |

## 2. Make the cast and the sets (Imagine Image tab)

Set the aspect ratio to **9:16** before anything else. The tab opens on 1:1.

Use Image 2.0 at medium and 2k, which is $0.08 a picture.

- **Characters:** one clear, front-facing portrait each, plain background, in the clothes they wear in the episode. Clothing carries over from the picture, so a costume change is a new picture.
- **Locations:** one empty shot of each set, with nobody in it.
- **Opening stills**, for shots made from a first frame: give Image 2.0 the character and location pictures (up to 5) and describe the composition. Each source picture adds $0.01.

Write down the voice you choose for each character along with their picture. The Narrate tab is the place to audition voices, since video uses the same preset ones. Your cloned voice works on Narrate only; xAI refuses it on video for this account.

## 3. Draft on Lite (Imagine Video tab)

Lite takes a first frame and speaks lines written in the prompt, but takes no references and no chosen voices. Use it to find out whether the action, camera and timing work, not to judge the performance. A 15-second draft at 720p is $0.45.

Lite opens at 1080p, which costs $0.14 a second instead of $0.03. **Set drafts to 720p.** The tab remembers that for Lite alone, so it does not follow you onto 1.5.

## 4. Render finals on 1.5

For a dialogue clip:

1. Model **video-1.5**, aspect ratio **9:16**, duration to fit the words. The tab remembers the model and ratio you last picked, and a resolution for each model, so check them once per episode rather than once per visit.
2. Add the character pictures, then the location, under **Reference images**. The first is `<IMAGE_0>`, the next `<IMAGE_1>`, and so on. Click a tag to cite it.
3. Add a voice per speaking character. The first is `<AUDIO_0>`.
4. Write the prompt. Read the estimate on the button before pressing it: a queued render cannot be cancelled.

**For a back-and-forth, write the lines into the prompt yourself.** The line box beside each voice holds one line per voice, so it cannot alternate speakers.

### Prompt template

```text
The woman from <IMAGE_0> is Mara and speaks with the voice from <AUDIO_0>.
The man from <IMAGE_1> is Joel and speaks with the voice from <AUDIO_1>.
They are in the kitchen from <IMAGE_2>. Mara stays on the left, Joel on the right.
Two shots joined by one hard cut. No fades.

Shot 1, wide. Mara stands at the counter with her back to the door and slides an
envelope under a folded towel. Joel comes in, still in his coat. He stops and says,
"You're up late."

Hard cut to a close shot over Joel's shoulder, held to the end. Mara turns, smiling
a moment too late, and says lightly, "Couldn't sleep." Her hand stays on the towel.
Joel looks at the hand, then at her. Quietly: "What's under there?"

Sound: a refrigerator hum and rain outside, under the dialogue throughout.
Continuity: one envelope, one blue towel. Nothing appears or disappears.
Natural lip sync for each speaker. No on-screen text.
```

What each part is for:

- **Names tied to tags first,** so every later line can say "Mara" and mean one picture.
- **Fixed sides of the frame,** so a cut does not swap the characters over.
- **Action before the line, and how it is said,** because the prompt is the only direction the performance gets.
- **A props list,** because objects otherwise multiply or vanish between shots.
- **No on-screen text,** because captions belong in the editor, where they can be corrected.

## 5. Carry a shot into the next

On any finished clip, press **Start the next shot from this clip's last frame**. The frame is loaded as the first frame of the next render, and you can see it before paying. It works on every model and adds $0.01.

Four things to know:

- **Look at the frame.** If it caught a blink or a blur, the next shot starts from that. Re-rendering the earlier clip is cheaper than building on a bad frame.
- **Tags move.** The loaded frame becomes `<IMAGE_0>`, so your references now start at `<IMAGE_1>`. The form says so, but it does not rewrite your prompt.
- **You get the new shot alone,** not the two joined. Its first frame repeats the last one of the previous clip, so trim one frame at that join.
- **Do not chain for long.** Each link starts from generated footage, so expect faces and colour to drift. Every two or three links, cut to a new angle built fresh from the reference pictures.

**Extend this clip**, the button beside it, is different: it returns the old and new footage as one file, but only on the classic model, at 720p at most and with no chosen voices.

To land a shot on an exact image, such as a reveal, give 1.5 that picture as the **Last frame**. Up to 4 keyframes can pin moments in between. Either one caps the clip at 720p.

## 6. Shots that sit under music or narration

Turn **Sound** off. The clip arrives with no audio track, so there is nothing to strip. It costs the same. It cannot be combined with voices.

Record any voice-over on the Narrate tab, at $15 per million characters, which is well under a cent for a line or two. Turning on character timestamps there gives you an SRT for the narration.

## 7. Assemble

media-services renders shots and does not join them. Each clip is at `~/Projects/media-services/data/generated-videos/<date>/<time-and-prompt>/video.mp4`.

Whatever does the joining: a 9:16 frame, clips in table order, trim the repeated frame at each continued join, then one music bed across the whole episode. The generated background sound changes at every clip boundary, and a continuous bed is what hides it. Captions go on last. Your script is the correct text, so paste from it rather than trusting automatic captions for names.

## What an episode costs

Ninety seconds, six 15-second clips, two characters and one location:

| Step | Working | Cost |
|---|---|---|
| Cast and set pictures | 3 at $0.08 | $0.24 |
| Opening stills for drafts | 6 at $0.08, plus 3 source pictures each at $0.01 | $0.66 |
| Lite drafts at 720p | 6 at $0.46 | $2.76 |
| 1.5 finals at 720p, one take | 6 at $2.13 | $12.78 |
| **Total** | | **$16.44** |

Each extra final take is $2.13. The cast and set pictures are paid for once and reused.

A clip that content moderation withholds is still billed, and there is no file. If a scene is close to a line, find out on Lite first.

## Working habits

- The tab renders one clip at a time and locks its form while it does. Open a second browser tab to queue another.
- Closing the tab loses nothing. The server finishes the download and records the cost while it is running.
- Each card's copy button gives you the prompt back. Keep the good ones with the episode.
- If a render fails with "internal error", send the same thing again before changing the prompt. The one seen here was not billed and worked the second time.

## What has been tested

Three clips on 1.5 at 480p, 2026-12-28, $1.09 plus $0.16 for the two portraits:

- **Two voices, two people from reference pictures, three alternating lines in 6 seconds.** Every line came back word for word, in order, from the right speaker. Faces and clothes matched the portraits.
- **The next shot from that clip's last frame, same cast and voices.** Faces, clothes and room held, and the first frame repeats the last one closely enough to cut on. The first attempt failed inside xAI and was not billed; the same request then worked.
- **Sound off on 1.5.** No audio track in the file, at the normal price.

Still open: three voices in one clip, a full 15-second exchange, and how far faces drift over several continued shots. Voices were checked by transcript and pitch, so listen to a clip before you settle on a cast.

## Sources

xAI's [video overview](https://docs.grok.com/developers/model-capabilities/video/overview), [video generation](https://docs.grok.com/developers/model-capabilities/video/generation) and [reference-to-video](https://docs.grok.com/developers/model-capabilities/video/reference-to-video) pages, read 2026-12-23, and media-services' own paid renders. Where the two disagreed, the render won.
