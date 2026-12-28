/** timeline.json as the page edits it. Every change returns a new one, so it can be undone. */

export interface Note {
  text: string;
  style: "note" | "printed";
  x: number;
  y: number;
  turn: number;
  size: number;
  at: number;
  seconds: number | null;
  font: string | null;
}

export interface Voice {
  file: string;
  at: number;
  gain_db: number;
}

export interface ShotCut {
  id: string;
  take: number | null;
  start: number;
  end: number | null;
  gain_db: number;
  vo: Voice[];
  overlays: Note[];
}

export interface Music {
  file: string;
  from: string;
  at: number;
  to: string;
  start: number;
  gain_db: number;
}

export interface Sting {
  file: string;
  shot: string;
  at: number;
  gain_db: number;
}

export type Card =
  | { kind: "verse"; text: string; reference: string; still: { shot: string; at: number }; seconds: number }
  | { kind: "end"; lines: string[]; seconds: number };

export interface Timeline {
  version: number;
  shots: ShotCut[];
  music: Music[];
  sting: Sting | null;
  cards: Card[];
}

export const round = (n: number, places = 2) => Number(n.toFixed(places));

export const NOTE: Note = {
  text: "Write the note here",
  style: "note",
  x: 50,
  y: 42,
  turn: 2,
  size: 84,
  at: 0.5,
  seconds: null,
  font: null,
};

/** How long a shot plays, given how long its take is. */
export const playing = (shot: ShotCut, clip: number) => Math.max(0, (shot.end ?? clip) - shot.start);

export function changeShot(t: Timeline, id: string, change: Partial<ShotCut>): Timeline {
  return { ...t, shots: t.shots.map((s) => (s.id === id ? { ...s, ...change } : s)) };
}

export function changeNote(t: Timeline, id: string, index: number, change: Partial<Note>): Timeline {
  const shot = t.shots.find((s) => s.id === id);
  if (!shot) return t;
  return changeShot(t, id, {
    overlays: shot.overlays.map((o, i) => (i === index ? { ...o, ...change } : o)),
  });
}

/** Move a shot one place. Music whose ends that would cross keeps running forwards. */
export function moveShot(t: Timeline, id: string, by: -1 | 1): Timeline {
  const at = t.shots.findIndex((s) => s.id === id);
  const other = t.shots[at + by];
  const shot = t.shots[at];
  if (!shot || !other) return t;
  const shots = [...t.shots];
  shots[at] = other;
  shots[at + by] = shot;
  const place = (name: string) => shots.findIndex((s) => s.id === name);
  const music = t.music.map((m) =>
    place(m.from) <= place(m.to) ? m : { ...m, from: m.to, to: m.from, at: 0 },
  );
  return { ...t, shots, music };
}

/** Take a shot out. Whatever pointed at it moves to the shot beside it. */
export function leaveOut(t: Timeline, id: string): Timeline {
  const at = t.shots.findIndex((s) => s.id === id);
  if (at < 0 || t.shots.length < 2) return t;
  const before = t.shots[at - 1]?.id;
  const after = t.shots[at + 1]?.id;
  const beside = (before ?? after) as string;
  const music = t.music
    .filter((m) => m.from !== id || m.to !== id)
    .map((m) => ({
      ...m,
      ...(m.from === id ? { from: after as string, at: 0 } : {}),
      ...(m.to === id ? { to: before as string } : {}),
    }));
  return {
    ...t,
    shots: t.shots.filter((s) => s.id !== id),
    music,
    sting: t.sting?.shot === id ? { ...t.sting, shot: beside, at: 0 } : t.sting,
    cards: t.cards.map((c) =>
      c.kind === "verse" && c.still.shot === id ? { ...c, still: { shot: beside, at: 0 } } : c,
    ),
  };
}

/** Put a shot back where the script has it, among the shots that are here. */
export function putBack(t: Timeline, first: Timeline, id: string): Timeline {
  const order = first.shots.map((s) => s.id);
  const shot = first.shots.find((s) => s.id === id);
  if (!shot || t.shots.some((s) => s.id === id)) return t;
  const earlier = order.slice(0, order.indexOf(id)).reverse();
  const near = earlier.find((name) => t.shots.some((s) => s.id === name));
  const at = near ? t.shots.findIndex((s) => s.id === near) + 1 : 0;
  return { ...t, shots: [...t.shots.slice(0, at), shot, ...t.shots.slice(at)] };
}

/** The shot playing so many seconds into the cut, and the moment in its take. */
export function shotAt(t: Timeline, clip: (id: string) => number, seconds: number) {
  let left = seconds;
  for (const shot of t.shots) {
    const length = playing(shot, clip(shot.id));
    if (left < length) return { id: shot.id, at: shot.start + left };
    left -= length;
  }
  return null; // a card
}
