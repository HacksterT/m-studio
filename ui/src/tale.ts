import type { Shot, Start } from "./api.ts";
import { sceneName } from "./names.ts";

/** One piece of a story: what someone says, or what happens. */
export interface Part {
  who: string | null;
  words: string;
}

/** The story as it is read, from how it is written: `> **MARA:** Couldn't sleep.` is Mara speaking. */
export function parts(text: string): Part[] {
  const found: Part[] = [];
  let open = false; // the last part is a paragraph that the next line carries on
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    const speech = /^>\s*\*\*([^*]+?):?\*\*:?\s*(.+)$/.exec(line);
    const last = found.at(-1);
    if (!line) open = false;
    else if (speech) {
      found.push({ who: speech[1] ?? "", words: speech[2] ?? "" });
      open = false;
    } else if (open && last) last.words += ` ${line}`;
    else {
      found.push({ who: null, words: line.replace(/^>\s*/, "") });
      open = true;
    }
  }
  return found;
}

/** Words in pieces, with those between asterisks marked. */
export const pieces = (words: string) =>
  words
    .split(/(\*{1,2}[^*]+\*{1,2})/)
    .filter(Boolean)
    .map((p) => (p.length > 2 && p.startsWith("*") && p.endsWith("*") ? { strong: true, words: p.replaceAll("*", "") } : { strong: false, words: p }));

/** How a scene follows from what came before, and the start that usually suits it. */
export function arrival(shot: Pick<Shot, "place"> & { start: Pick<Start, "before" | "same_place" | "ends"> }): {
  say: string;
  /** "still", or the scene to carry on from. Null where only the story can say. */
  best: string | null;
} {
  const { before, same_place, ends } = shot.start;
  if (!before) return { say: "This is the first scene. A new still sets how the episode opens.", best: "still" };
  const last = sceneName(before).toLowerCase();
  if (same_place) {
    return { say: `It is in the same place as ${last}. Carry on from where that stops, unless time has passed.`, best: before };
  }
  const back = ends.find((e) => e.shot !== before)?.shot;
  if (same_place === null && back) {
    return { say: `The script does not say where ${last} is. ${sceneName(back)} was the last one here, so carry on from it, or make a still.`, best: back };
  }
  if (same_place === null) {
    return { say: `The script does not name a place for both this and ${last}. Carry on if it follows straight on from it.`, best: null };
  }
  if (back) {
    return { say: `The story comes back here from ${last}. ${sceneName(back)} was the last one here, so carry on from it, or make a still.`, best: back };
  }
  const to = shot.place[0];
  return {
    say: `The story moves to another place or time here${to ? `: ${to}` : ""}. The end of ${last} would not fit, so make a new still.`,
    best: "still",
  };
}
