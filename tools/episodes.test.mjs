import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { assetTags, parseEpisode } from "./episodes.mjs";

// The sample is always here. Private series are checked too when they are on this Mac.
const ROOT = join(import.meta.dirname, "..", "series");
const SERIES = readdirSync(ROOT, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);

test("the sample defines its characters, locations and props", () => {
  const tags = assetTags(readFileSync(join(ROOT, "sample", "assets.md"), "utf8"));
  for (const t of ["MARA", "YOUNG-MARA", "JOEL-40", "KITCHEN", "PORCH", "ENVELOPE"]) assert.ok(tags.has(t), t);
});

for (const series of SERIES) {
const tags = assetTags(readFileSync(join(ROOT, series, "assets.md"), "utf8"));
const episodeFiles = readdirSync(join(ROOT, series, "season-01")).filter((f) => /^e\d{2}$/.test(f)).sort();

test(`${series}: episodes are numbered in order`, () => {
  assert.ok(episodeFiles.length > 0);
  assert.deepEqual(episodeFiles, episodeFiles.map((_, i) => `e${String(i + 1).padStart(2, "0")}`));
});

for (const file of episodeFiles) {
  test(`${series} ${file}: shots parse, run in order and use only defined references`, () => {
    const ep = parseEpisode(readFileSync(join(ROOT, series, "season-01", file, "script.md"), "utf8"));
    assert.equal(ep.number, Number(file.slice(1, 3)));
    assert.ok(ep.jot, "a **Jot:** line names the verse");
    for (const s of ["Script", "Shots"]) assert.ok(ep.sections.includes(s), `has a ## ${s} section`);
    assert.ok(ep.shots.length >= 5, "at least five shots");
    let number = 0;
    for (const shot of ep.shots) {
      if (!shot.split) number++; // a split shot (S05b) shares its number with the one before
      assert.equal(shot.episode, ep.number, `${shot.id} belongs to episode ${ep.number}`);
      assert.equal(shot.shot, number, `${shot.id} is shot ${number}`);
      assert.ok(shot.seconds >= 3 && shot.seconds <= 15, `${shot.id} runs 3 to 15 seconds`);
      assert.ok(shot.prompt.length > 40, `${shot.id} has a prompt`);
      for (const ref of shot.refs) assert.ok(tags.has(ref), `${shot.id} uses ${ref}, which assets.md does not define`);
    }
  });
}
}

test("parseEpisode: rejects a malformed shot line instead of skipping it", () => {
  assert.throws(() => parseEpisode("# Episode 1: X\n\n**E01-S01** · 7s · Refs MARA · Audio: wind\nprompt"), /does not parse/);
  assert.throws(() => parseEpisode("Episode 1"), /starts with/);
  const split = parseEpisode("# Episode 4: X\n\n**E04-S05b** · 8s · Refs: JOEL · Audio: dialogue\nJoel speaks.").shots[0];
  assert.deepEqual([split.id, split.shot, split.split, split.refs], ["E04-S05b", 5, "b", ["JOEL"]]);
});
