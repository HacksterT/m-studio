export type StepKey = "story" | "cast" | "plan" | "scenes" | "cut" | "release";

export interface Gate {
  state: "none" | "approved" | "withdrawn";
  limit: number | null;
  approved_at: string | null;
  changed: string[];
  spent: number;
  estimate: number | null;
  suggested: number | null;
  files: Record<string, string>;
}

export interface Person {
  name: string;
  here: boolean;
  about: { label: string | null; words: string }[];
}

export interface Picture {
  name: string;
  /** Its name for reading: "Joel, 40: front portrait". */
  label: string;
  state: "ready" | "waiting" | "choose" | "chosen";
  source: string | null;
  words: string;
  sent: string;
  chosen: number | null;
  picture: string | null;
  takes: { number: number; url: string }[];
  price: number;
}

/** A wording an agent proposes, and why. */
export interface Suggestion {
  words: string;
  why: string;
}

export interface Shot {
  id: string;
  seconds: number;
  words: string;
  /** What often goes wrong with words like these. It stops nothing. */
  cautions: string[];
  /** For what happens in it, and for its opening still. */
  suggested: { shot: Suggestion | null; still: Suggestion | null };
  audio: string;
  /** Who is in it, and where it is, for reading. */
  who: string[];
  place: string[];
  lines: [string, string][];
  /** The same lines read aloud to play the episode through, where they were. */
  readings: { who: string; words: string; url: string | null; seconds: number | null; price: number }[];
  sent: string | null;
  pictures: string[];
  missing: string[];
  problems: string[];
  remarks: string[];
  planned: number;
  to_render: number;
  to_pay: number;
  price: number;
  takes: Take[];
  chosen: number | null;
  start: Start;
}

export interface Take {
  number: number;
  url: string | null;
  status: string | null;
  error: string | null;
  old: boolean;
  /** What was said in it, once it was heard: each line that differs with what it sounds like, and when. */
  heard: { lines: string[]; differs: [string, string][]; from: number | null; to: number | null } | null;
}

/** The frame a shot opens on. Fresh is none: it is built from the portraits and the place. */
export interface Start {
  kind: "fresh" | "still" | "last";
  url: string | null;
  /** Why there is no frame yet. */
  waits: string | null;
  /** The shot whose last frame it opens on. */
  last: string | null;
  /** The shots whose last frame is offered, with that frame, or why there is none yet. */
  ends: { shot: string; url: string | null; waits: string | null }[];
  /** The shot before it, and whether that is in the same place. Null if the script does not say. */
  before: string | null;
  same_place: boolean | null;
  stills: { number: number; url: string }[];
  still: number | null;
  still_from: string[];
  still_words: string;
  still_price: number;
}

export interface VoiceLine {
  file: string;
  shot: string;
  words: string;
  url: string | null;
  seconds: number | null;
  price: number;
  old: boolean;
}

export interface Cut {
  timeline: boolean;
  problem: string | null;
  waiting: string[];
  voiceover: VoiceLine[];
  /** What a letter of voiceover costs, to price a line before it is written. */
  letter_price: number;
  music: { name: string; url: string | null }[];
  video: string | null;
  made_at: number | null;
  length: number | null;
  old: boolean;
  released: string | null;
}

export interface Story {
  jot: string | null;
  hook: string | null;
  text: string;
  /** Lines only the story has, and lines only the scenes have, each with who says it. */
  untold: [string, string][];
  unwritten: [string, string][];
  on_screen: { shot: string | null; words: string }[];
  verses: { words: string; reference: string }[];
  end_card: string | null;
  /** The whole of script.md. */
  script: string;
}

export interface Episode {
  name: string;
  series: string;
  title: string;
  number: number;
  seconds: number;
  media_off: string | null;
  steps: { key: StepKey; label: string; done: boolean; now: boolean }[];
  /** Every episode of the season, in order. */
  season: { name: string; number: number; title: string; hook: string | null; settled: boolean }[];
  story: Story;
  gates: { refs: Gate; plan: Gate; cut: Gate };
  /** The bible's characters, those in this episode first. */
  people: Person[];
  cast: Picture[];
  /** Who speaks in this episode and has no voice yet. */
  voiceless: string[];
  shots: Shot[];
  cut: Cut;
  takes_each: number;
}

export interface Series {
  name: string;
  episodes: { name: string; title: string }[];
  problem: string | null;
}

export interface Job {
  kind: string;
  episode: string;
  title: string;
  lines: string[];
  running: boolean;
  error: string | null;
}

export interface Link {
  up: boolean;
  url: string;
  why: string | null;
}

async function ask<T>(path: string, init: RequestInit = {}): Promise<T> {
  let answer: Response;
  try {
    answer = await fetch(path, init);
  } catch {
    throw new Error("The studio is not answering. Open it again with m-studio Start.");
  }
  const body = await answer.json().catch(() => null);
  if (!answer.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : `The studio answered ${answer.status}`);
  }
  return body as T;
}

export const get = <T>(path: string) => ask<T>(path);

export const post = <T>(path: string, body: unknown = {}) =>
  ask<T>(path, {
    method: "POST",
    headers: { "content-type": "application/json", "x-mstudio": "page" },
    body: JSON.stringify(body),
  });

export const put = <T>(path: string, body: Blob) =>
  ask<T>(path, { method: "PUT", headers: { "x-mstudio": "page" }, body });

export const putJson = <T>(path: string, body: unknown) =>
  ask<T>(path, {
    method: "PUT",
    headers: { "content-type": "application/json", "x-mstudio": "page" },
    body: JSON.stringify(body),
  });

/** $4.76, or "under a cent" for a line of voiceover. */
export const dollars = (amount: number) =>
  amount > 0 && amount < 0.01 ? "under a cent" : `$${amount.toFixed(2)}`;

export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
