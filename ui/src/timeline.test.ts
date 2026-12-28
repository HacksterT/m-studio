import assert from "node:assert/strict";
import { test } from "node:test";
import { changeNote, leaveOut, moveShot, NOTE, playing, putBack, shotAt, type Timeline } from "./timeline.ts";

const shot = (id: string) => ({ id, take: 1, start: 0, end: null, gain_db: 0, vo: [], overlays: [] });
const first: Timeline = {
  version: 1,
  shots: ["A", "B", "C", "D"].map(shot),
  music: [
    { file: "theme", from: "B", at: 2, to: "B", start: 0, gain_db: -18 },
    { file: "theme", from: "C", at: 1, to: "D", start: 0, gain_db: -18 },
  ],
  sting: { file: "sting", shot: "D", at: 5, gain_db: -6 },
  cards: [
    { kind: "verse", text: "v", reference: "r", still: { shot: "A", at: 3 }, seconds: 5 },
    { kind: "end", lines: ["x"], seconds: 3 },
  ],
};
const ids = (t: Timeline) => t.shots.map((s) => s.id).join("");
const runs = (t: Timeline) => t.music.map((m) => `${m.from}${m.at}-${m.to}`);

/** What the studio refuses: something that names a shot that is not here, or music backwards. */
function sound(t: Timeline) {
  const order = t.shots.map((s) => s.id);
  for (const m of t.music) assert.ok(order.includes(m.from) && order.indexOf(m.from) <= order.indexOf(m.to));
  if (t.sting) assert.ok(order.includes(t.sting.shot));
  for (const c of t.cards) if (c.kind === "verse") assert.ok(order.includes(c.still.shot));
}

test("any shot can be left out, and everything still points somewhere", () => {
  for (const id of "ABCD") sound(leaveOut(first, id));
  assert.deepEqual(runs(leaveOut(first, "B")), ["C1-D"]);
  assert.deepEqual(runs(leaveOut(first, "C")), ["B2-B", "D0-D"]);
  assert.deepEqual(runs(leaveOut(first, "D")), ["B2-B", "C1-C"]);
  assert.equal(leaveOut(first, "D").sting?.shot, "C");
  let t = first;
  for (const id of "ABCD") sound((t = leaveOut(t, id)));
  assert.equal(ids(t), "D"); // the last one stays
});

test("a shot goes back where the script has it", () => {
  for (const id of "ABCD") assert.equal(ids(putBack(leaveOut(first, id), first, id)), "ABCD");
  assert.equal(putBack(first, first, "A"), first);
});

test("moving a shot never turns music round", () => {
  assert.equal(ids(moveShot(first, "C", 1)), "ABDC");
  for (const id of "ABCD") for (const by of [-1, 1] as const) sound(moveShot(first, id, by));
  assert.equal(moveShot(first, "A", -1), first);
  assert.equal(ids(first), "ABCD"); // and nothing here is changed in place
});

test("a moment in the cut is found in its shot, trims and all", () => {
  const t = { ...first, shots: first.shots.map((s) => (s.id === "B" ? { ...s, start: 2, end: 5 } : s)) };
  assert.equal(playing(t.shots[1]!, 8), 3);
  assert.deepEqual(shotAt(t, () => 6, 7), { id: "B", at: 3 });
  assert.deepEqual(shotAt(t, () => 6, 9.5), { id: "C", at: 0.5 });
  assert.equal(shotAt(t, () => 6, 21.5), null);
});

test("a note changes alone", () => {
  const t = { ...first, shots: [{ ...shot("A"), overlays: [NOTE, { ...NOTE, text: "two" }] }] };
  const after = changeNote(t, "A", 1, { x: 10 });
  assert.deepEqual(after.shots[0]!.overlays.map((o) => o.x), [50, 10]);
  assert.equal(t.shots[0]!.overlays[1]!.x, 50);
});
