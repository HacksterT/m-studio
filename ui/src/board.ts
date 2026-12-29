import type { Episode, Shot } from "./api.ts";

/** A rough episode: each shot's opening picture for as long as the shot runs, and what is said over it. */
export interface Rough {
  frames: Frame[];
  cues: Cue[];
  seconds: number;
}

export interface Frame {
  id: string;
  at: number;
  seconds: number;
  picture: string | null;
  /** The shot it carries on from, when its own last frame is not made yet. */
  like: string | null;
  /** How long its lines run, once all of them were read. */
  spoken: number | null;
}

export interface Cue {
  at: number;
  seconds: number;
  url: string | null;
  who: string;
  words: string;
}

const EARLY = 0.5; // seconds before the first line of a shot
const GAP = 0.4; // and between two
const PACE = 2.5; // words a second, for a line that was not read yet

/** What directs a voice, as [pause] and <soft> do, is not said. */
export const plain = (words: string) =>
  words.replace(/\[[a-z-]+\]|<\/?[a-z-]+>/g, " ").replace(/\s+/g, " ").trim();

export const ticks = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

/** A shot's opening picture. One that carries on from a shot with no take yet borrows that one's. */
export function opening(shots: Shot[], shot: Shot): { picture: string | null; like: string | null } {
  if (shot.start.url) return { picture: shot.start.url, like: null };
  const before = shot.start.kind === "last" ? shots.find((s) => s.id === shot.start.last) : undefined;
  if (!before || shots.indexOf(before) >= shots.indexOf(shot)) return { picture: null, like: null };
  return { picture: opening(shots, before).picture, like: before.id };
}

export function rough({ shots, cut }: Pick<Episode, "shots" | "cut">): Rough {
  const frames: Frame[] = [];
  const cues: Cue[] = [];
  let at = 0;
  let free = 0; // when the last voice stops: a line that runs over is heard out before the next
  for (const shot of shots) {
    const over = cut.voiceover.filter((v) => v.shot === shot.id);
    const lines = [...shot.readings, ...over.map((v) => ({ ...v, who: "voiceover", words: plain(v.words) }))];
    let spoken = 0;
    for (const { who, words, url, seconds } of lines) {
      const length = seconds ?? words.split(" ").length / PACE;
      const start = Math.max(at + EARLY + spoken, free);
      cues.push({ at: start, seconds: length, url, who, words });
      free = start + length + GAP;
      spoken += length + GAP;
    }
    const known = lines.length > 0 && lines.every((l) => l.seconds !== null);
    frames.push({ id: shot.id, at, seconds: shot.seconds, ...opening(shots, shot), spoken: known ? spoken - GAP : null });
    at += shot.seconds;
  }
  return { frames, cues, seconds: at };
}
