import assert from "node:assert/strict";
import { test } from "node:test";
import type { Episode, Job, Shot, StepKey } from "./api.ts";
import { nextFor, tryFirst } from "./next.ts";

const keys: StepKey[] = ["cast", "plan", "shots", "cut", "release"];
const labels = ["Cast", "Plan and budget", "Shots", "Cut", "Release"];

/** An episode at a step, with only what the next thing to do depends on. */
function at(now: StepKey, change: object = {}): Episode {
  const gate = { state: "approved", limit: 9, spent: 0 };
  return {
    name: "s/s01e01",
    media_off: null,
    steps: keys.map((key, i) => ({ key, label: labels[i], done: i < keys.indexOf(now), now: key === now })),
    gates: { refs: gate, plan: gate, cut: { ...gate, state: "none" } },
    cast: [],
    voiceless: [],
    shots: [],
    cut: { voiceover: [], music: [], video: null, old: false, released: null },
    ...change,
  } as unknown as Episode;
}
const pic = (label: string, state: string) => ({ label, state });
const shot = (id: string, to_render: number, takes: number, chosen: number | null = null) => ({
  id, to_render, chosen, problems: [], missing: [], pictures: [], lines: [], price: 1, takes: Array.from({ length: takes }, () => ({ url: "x" })),
});
const running = (kind: string) => ({ kind, episode: "s/s01e01", running: true }) as Job;
const none = { state: "none", limit: null, spent: 0 };

test("the cast goes budget, voices, choosing, making, and on", () => {
  const cast = [pic("Mara, front", "choose"), pic("Joel, front", "choose"), pic("Porch", "ready")];
  const say = (change: object, job: Job | null = null) => nextFor(at("cast", { cast, ...change }), "cast", job);
  assert.equal(say({ gates: { refs: none }, voiceless: ["MARA"] }).at, "budget");
  assert.match(say({ voiceless: ["voiceover"] }).say, /voice for the voiceover/);
  assert.equal(say({}).say, "Choose a picture for Mara, front. 1 more to choose after it.");
  assert.equal(say({}, running("pictures")).at, "choose"); // no need to wait to choose
  assert.match(say({ cast: [pic("Porch", "ready")] }).say, /Make the next 1 picture, with/);
  assert.match(say({ cast: [pic("Porch", "ready")] }, running("pictures")).say, /^Wait/);
  assert.match(say({ cast: [pic("Porch", "ready")], media_off: "off" }).say, /Start media-services/);
  assert.equal(say({ cast: [pic("Porch", "chosen")] }).go, "plan");
});

test("a later step sends you back to the one that comes first", () => {
  assert.deepEqual(nextFor(at("cast"), "shots", null), { say: "Cast comes first.", go: "cast" });
  assert.equal(nextFor(at("cut"), "plan", null).go, "shots"); // and an earlier one on
});

test("shots are tried, then rendered, then chosen", () => {
  const say = (shots: object[], job: Job | null = null) => nextFor(at("shots", { shots }), "shots", job);
  assert.match(say([shot("S1", 2, 0), shot("S2", 2, 0)]).say, /Test one shot before the rest: .* on S1/);
  assert.match(say([shot("S1", 1, 1), shot("S2", 2, 0)]).say, /render the rest/);
  assert.match(say([shot("S1", 0, 1, 1), shot("S2", 2, 0)]).say, /render the rest/);
  assert.match(say([shot("S1", 2, 0)], running("shoot")).say, /^Wait/);
  assert.match(say([shot("S1", 1, 1)], running("shoot")).say, /^Wait/); // its other take is coming
  assert.equal(say([shot("S1", 0, 2), shot("S2", 1, 1)], running("shoot")).say, "Choose a take for S1.");
  assert.equal(say([shot("S1", 0, 2, 1), shot("S2", 0, 2)]).say, "Choose a take for S2.");
  assert.match(say([shot("S1", 0, 1, 1), shot("S2", 0, 0)]).say, /S2 has no take to use/);
  assert.equal(say([shot("S1", 0, 2, 1)]).go, "cut");
});

test("the cut asks for what it lacks, then to be made, watched and made again", () => {
  const say = (cut: object, job: Job | null = null) =>
    nextFor(at("cut", { cut: { voiceover: [], music: [], video: null, old: false, ...cut } }), "cut", job);
  assert.equal(say({ voiceover: [{ url: null }], music: [{ name: "theme", url: null }] }).at, "voiceover");
  assert.match(say({ music: [{ name: "theme", url: "x" }, { name: "sting", url: null }] }).say, /Add the sting/);
  assert.equal(say({}).at, "end");
  assert.match(say({}, running("cut")).say, /^Wait/);
  assert.equal(say({ video: "x" }).at, "watch");
  assert.match(say({ video: "x", old: true }).say, /Make it again/);
});

test("release ends", () => {
  const say = (state: string, released: string | null, job: Job | null = null) =>
    nextFor(at("release", { gates: { cut: { state } }, cut: { released } }), "release", job);
  assert.match(say("none", null, running("cut")).say, /^Wait/);
  assert.match(say("none", null).say, /then approve/);
  assert.match(say("approved", null).say, /Copy out/);
  assert.equal(say("approved", "/x").say, "This episode is finished.");
});

test("the shot to test has the most faces, then speech, then the lowest price", () => {
  const make = (id: string, change: object) => ({ ...shot(id, 2, 0), ...change }) as unknown as Shot;
  const two = ["MARA-front", "MARA-34", "JOEL-front"];
  const wide = make("S1", { pictures: ["MARA-front", "MARA-34", "MARA-full", "PORCH"], lines: [["MARA", "Hi"]], price: 0.1 });
  const silent = make("S2", { pictures: two, price: 0.2 });
  const dear = make("S3", { pictures: two, lines: [["MARA", "Hi"]], price: 0.9 });
  const best = make("S4", { pictures: two, lines: [["MARA", "Hi"]], price: 0.5 });
  const stuck = make("S5", { pictures: two, lines: [["MARA", "Hi"]], price: 0.1, missing: ["JOEL-front"] });
  assert.equal(tryFirst([wide, silent, dear, best, stuck])?.id, "S4");
  assert.equal(tryFirst([stuck]), undefined);
  assert.equal(tryFirst([best, { ...wide, takes: [{ url: "x" }] } as unknown as Shot]), undefined); // tested already
});
