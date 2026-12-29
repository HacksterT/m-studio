import assert from "node:assert/strict";
import { test } from "node:test";
import { named, sceneName } from "./names.ts";
import { arrival, parts, pieces } from "./tale.ts";

test("a story is told in paragraphs and lines", () => {
  const story = "Night. Mara hides\nan envelope.\n\n> **MARA:** Couldn't sleep.\n> **JOEL (VO):** I should have.\n\nHe leaves.";
  assert.deepEqual(parts(story), [
    { who: null, words: "Night. Mara hides an envelope." },
    { who: "MARA", words: "Couldn't sleep." },
    { who: "JOEL (VO)", words: "I should have." },
    { who: null, words: "He leaves." },
  ]);
  assert.deepEqual(pieces("He reads *slowly* on.").map((p) => p.strong), [false, true, false]);
  assert.equal(pieces("3 * 4").length, 1);
});

test("scenes are called what the page calls them", () => {
  assert.equal(sceneName("E10-S05b"), "Scene 5b");
  assert.equal(named("E01-S02 has no take, so E01-S10 waits"), "Scene 2 has no take, so scene 10 waits");
});

test("the way to a scene follows from where the one before it was", () => {
  const to = (before: string | null, same_place: boolean | null, ends: string[] = [], place = ["Porch"]) =>
    arrival({ place, start: { before, same_place, ends: ends.map((shot) => ({ shot, url: null, waits: null })) } });
  assert.equal(to(null, false).best, "still");
  assert.equal(to("E01-S01", true, ["E01-S01"]).best, "E01-S01");
  assert.equal(to("E01-S01", null, ["E01-S01"]).best, null);
  assert.equal(to("E01-S02", null, ["E01-S02", "E01-S01"]).best, "E01-S01"); // back from a close-up of a thing
  assert.equal(to("E01-S02", false, ["E01-S02"]).best, "still");
  assert.match(to("E01-S02", false, ["E01-S02"]).say, /here: Porch\. The end of scene 2/);
  const back = to("E01-S02", false, ["E01-S02", "E01-S01"]);
  assert.equal(back.best, "E01-S01");
  assert.match(back.say, /from scene 2\. Scene 1 was the last one here/);
});
