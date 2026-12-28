// Read episode scripts and asset prompts (series/<series>/). F01-S01 ports it to Python and removes it.
// Pure logic, no I/O: callers pass file text. The production tooling builds its shot
// list from parseEpisode, and tools/episodes.test.mjs checks every episode with it.

// A shot id is ENN-SNN, with an optional letter for a shot split at a "Beat." (E04-S05b).
const SHOT_LINE = /^\*\*(E(\d{2})-S(\d{2})([a-z]?))\*\*\s*·\s*(\d+(?:\.\d+)?)s\s*·\s*Refs:\s*([^·]+?)\s*·\s*Audio:\s*(.+)$/;

/**
 * parseEpisode(text) -> {number, title, jot, sections, shots: [{id, episode, shot, split,
 * seconds, refs, audio, prompt}]}. `split` is the id's letter ("b" in E04-S05b), or "". `sections` lists the "## " headings in order.
 * A shot's prompt is the paragraph after its line, up to the next blank line.
 */
export function parseEpisode(text) {
  const lines = String(text).split("\n");
  const head = /^# Episode (\d+): (.+)$/.exec(lines[0] ?? "");
  if (!head) throw new Error('an episode file starts with "# Episode N: Title"');
  const jot = /^\*\*Jot:\*\*\s*([^·]+?)\s*(?:·|$)/m.exec(text)?.[1] ?? null;
  const sections = lines.filter((l) => l.startsWith("## ")).map((l) => l.slice(3).trim());
  const shots = [];
  for (let i = 0; i < lines.length; i++) {
    if (!lines[i].startsWith("**E")) continue;
    const m = SHOT_LINE.exec(lines[i].trim());
    if (!m) throw new Error(`line ${i + 1} looks like a shot but does not parse: ${lines[i].slice(0, 80)}`);
    const prompt = [];
    for (let j = i + 1; j < lines.length && lines[j].trim(); j++) prompt.push(lines[j].trim());
    shots.push({
      id: m[1], episode: Number(m[2]), shot: Number(m[3]), split: m[4], seconds: Number(m[5]),
      refs: m[6].split(",").map((r) => r.trim()).filter(Boolean), audio: m[7].trim(), prompt: prompt.join(" "),
    });
  }
  return { number: Number(head[1]), title: head[2].trim(), jot, sections, shots };
}

/**
 * The reference tags an assets file defines: character groups ("### MARA",
 * "### JOEL-40 (every scene)") and location and prop plates ("**PORCH**" on a
 * line of its own). Returns a Set of tags.
 */
export function assetTags(text) {
  const tags = new Set();
  for (const line of String(text).split("\n")) {
    const group = /^### ([A-Z][A-Z0-9-]*)\b/.exec(line);
    if (group) tags.add(group[1]);
    const plate = /^\*\*([A-Z][A-Z0-9-]*)\*\*\s*$/.exec(line.trim());
    if (plate) tags.add(plate[1]);
  }
  return tags;
}
