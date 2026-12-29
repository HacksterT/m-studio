import assert from "node:assert/strict";
import { test } from "node:test";
import type { Episode, Job, Shot, StepKey } from "./api.ts";
import { nextFor, shotNow } from "./next.ts";

const keys: StepKey[] = ["story", "cast", "plan", "scenes", "cut", "release"];
const labels = ["Story", "Cast", "Plan and budget", "Scenes", "Cut", "Release"];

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
  id, to_render, chosen, start: { waits: null }, problems: [], missing: [], pictures: [], lines: [], price: 1, takes: Array.from({ length: takes }, () => ({ url: "x" })),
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
  assert.deepEqual(nextFor(at("cast"), "scenes", null), { say: "Cast comes first.", go: "cast" });
  assert.equal(nextFor(at("cut"), "plan", null).go, "scenes"); // and an earlier one on
});

test("the story is read, settled, and left for the next step or the next episode", () => {
  const say = (name: string, settled: boolean) =>
    nextFor({ ...at("story"), name, number: 2, season: [{ name: "s/s01e01", settled }, { name: "s/s01e02", settled }] } as Episode, "story", null);
  assert.match(say("s/s01e01", false).say, /then press “This story is right”/);
  assert.match(say("s/s01e01", true).say, /or read the next episode first/);
  assert.equal(say("s/s01e02", true).say, "This story is settled. Go on to Cast.");
  assert.equal(say("s/s01e02", true).go, "cast");
});

test("scenes go in order, each rendered, watched and chosen before the next", () => {
  const say = (shots: object[], job: Job | null = null) => nextFor(at("scenes", { shots }), "scenes", job);
  assert.equal(say([shot("S1", 2, 0), shot("S2", 2, 0)]).say, "S1: choose how you get to it, then render one take.");
  assert.match(say([shot("S1", 1, 1), shot("S2", 2, 0)]).say, /^S1: watch it, then press/);
  assert.equal(say([shot("S1", 0, 1, 1), shot("S2", 2, 0)]).say, "S2: choose how you get to it, then render one take.");
  assert.equal(say([shot("S1", 2, 0), shot("S2", 1, 1)]).say, "S1: choose how you get to it, then render one take."); // one tried out of order
  assert.equal(say([shot("S1", 0, 2, 1)]).go, "cut");
  assert.match(say([shot("S1", 2, 0)], running("stills")).say, /^Wait while the stills/);
  assert.match(say([{ ...shot("S1", 0, 0), start: { waits: "E01-S01b has no take chosen yet" } }]).say, /^S1: scene 1b has no take/);
  const stuck = { ...shot("S1", 2, 0), problems: ["x"] };
  assert.match(say([stuck]).say, /cannot be rendered/);
});

test("while shots render, only one with all its takes is offered", () => {
  const say = (shots: object[]) => nextFor(at("scenes", { shots }), "scenes", running("shoot")).say;
  assert.match(say([shot("S1", 2, 0)]), /^Wait/);
  assert.match(say([shot("S1", 1, 1)]), /^Wait/); // its other take is coming
  assert.match(say([shot("S1", 1, 1), shot("S2", 0, 2)]), /^S2: watch it/);
});

test("a take of words since changed is not one to choose", () => {
  const old = { ...shot("S1", 1, 1), takes: [{ url: "x", old: true }] } as unknown as Shot;
  assert.match(nextFor(at("scenes", { shots: [old] }), "scenes", null).say, /has changed since/);
  assert.equal(shotNow([old], null), old);
});

test("the cut asks for what it lacks, then to be made, watched and made again", () => {
  const say = (cut: object, job: Job | null = null) =>
    nextFor(at("cut", { cut: { voiceover: [], music: [], video: null, old: false, ...cut } }), "cut", job);
  assert.equal(say({ voiceover: [{ url: null }], music: [{ name: "theme", url: null }] }).at, "voiceover");
  assert.match(say({ music: [{ name: "theme", url: "x" }, { name: "sting", url: null }] }).say, /Add the sting/);
  assert.equal(say({}).at, "end");
  assert.match(say({}, running("cut")).say, /^Wait/);
  assert.match(say({ video: "x", old: true }, running("line")).say, /^Wait/);
  assert.match(say({}, running("shoot")).say, /^Wait/); // takes can all be chosen before they are heard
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
