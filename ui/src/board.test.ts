import assert from "node:assert/strict";
import { test } from "node:test";
import type { Episode } from "./api.ts";
import { opening, plain, rough } from "./board.ts";

const shot = (id: string, seconds: number, start: object = {}, readings: object[] = []) => ({
  id, seconds, readings, start: { kind: "fresh", url: null, last: null, ...start },
});
const line = (words: string, seconds: number | null) => ({ who: "MARA", words, seconds, url: seconds ? "x" : null });
const play = (shots: object[], voiceover: object[] = []) => rough({ shots, cut: { voiceover } } as unknown as Episode);

test("each shot is shown for as long as it runs", () => {
  const { frames, seconds } = play([shot("S1", 5), shot("S2", 6)]);
  assert.deepEqual(frames.map((f) => f.at), [0, 5]);
  assert.equal(seconds, 11);
});

test("a shot that carries on borrows the picture it carries on from, however far back", () => {
  const shots = play([
    shot("S1", 5, { kind: "still", url: "one.png" }),
    shot("S2", 5, { kind: "last", last: "S1" }),
    shot("S3", 5, { kind: "last", last: "S2" }),
    shot("S4", 5),
    shot("S5", 5, { kind: "last", last: "S1", url: "frame.png" }),
  ]).frames;
  assert.deepEqual(shots.map((f) => f.picture), ["one.png", "one.png", "one.png", null, "frame.png"]);
  assert.deepEqual(shots.map((f) => f.like), [null, "S1", "S2", null, null]);
});

test("a shot moved before the one it carries on from has no picture, and does not go round for ever", () => {
  const shots = [shot("S1", 5, { kind: "last", last: "S2" }), shot("S2", 5, { kind: "last", last: "S1" })];
  assert.equal(opening(shots as never, shots[1] as never).picture, null);
});

test("lines follow one another, and one that runs over is heard out", () => {
  const { cues, frames } = play([shot("S1", 4, {}, [line("a", 2), line("b", 3)]), shot("S2", 4, {}, [line("c", 1)])]);
  assert.deepEqual(cues.map((c) => +c.at.toFixed(1)), [0.5, 2.9, 6.3]);
  assert.equal(+(frames[0]?.spoken ?? 0).toFixed(1), 5.4);
});

test("a line not read yet is shown for about as long as it takes to say", () => {
  const { cues, frames } = play([shot("S1", 4, {}, [line("one two three four five", null)])]);
  assert.equal(cues[0]?.seconds, 2);
  assert.equal(frames[0]?.spoken, null); // a guess is not a reason to warn
});

test("the voiceover is shown without what directs it", () => {
  assert.equal(play([shot("S1", 9)], [{ shot: "S1", words: "[sigh] I should have <soft>mailed it.</soft>", url: null, seconds: null }]).cues[0]?.words, "I should have mailed it.");
  assert.equal(plain("a [long-pause] b"), "a b");
});
