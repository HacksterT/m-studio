import type { Episode, Job, Shot, StepKey } from "./api.ts";

/** The one thing to do now, and where on the page it is done. */
export interface Next {
  say: string;
  /** The id of the part of this step to look at. */
  at?: string;
  /** The step to go to instead. */
  go?: StepKey;
}

const some = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;
export const called = (name: string) => (name === "voiceover" ? "the voiceover" : name);

export function nextFor(e: Episode, here: StepKey, job: Job | null): Next {
  const place = (key: StepKey) => e.steps.findIndex((s) => s.key === key);
  const now = e.steps.find((s) => s.now);
  const doing = job?.running && job.episode === e.name ? job.kind : null;
  if (now && place(here) > place(now.key)) return { say: `${now.label} comes first.`, go: now.key };

  const next = { cast, plan, shots, cut, release }[here](e, doing);
  if (next) return next;
  const after = e.steps[place(here) + 1];
  if (!after) return { say: "This episode is finished." };
  return { say: `This step is done. Go on to ${after.label}.`, go: after.key };
}

const wait = (what: string): Next => ({ say: `Wait while ${what}. There is nothing to press until then.` });
const connect: Next = { say: "Start media-services with its own button. This page will notice." };

function cast(e: Episode, doing: string | null): Next | null {
  const choose = e.cast.filter((p) => p.state === "choose");
  const ready = e.cast.filter((p) => p.state === "ready");
  const toMake = ready.length + e.cast.filter((p) => p.state === "waiting").length;
  const approved = e.gates.refs.state === "approved";
  if (!approved && (toMake > 0 || e.voiceless.length > 0)) {
    return { say: "Approve how much the pictures and voices may cost.", at: "budget" };
  }
  const voice = e.voiceless[0];
  if (voice) return { say: `Choose a voice for ${called(voice)}.`, at: "voices" };
  const first = choose[0];
  if (first) {
    const more = choose.length > 1 ? ` ${choose.length - 1} more to choose after it.` : "";
    return { say: `Choose a picture for ${first.label}.${more}`, at: "choose" };
  }
  if (doing === "pictures") return wait("the pictures are made");
  if (ready.length > 0) {
    if (e.media_off) return connect;
    return { say: `Make the next ${some(ready.length, "picture")}, with the button at the end.`, at: "end" };
  }
  return null;
}

function plan(e: Episode): Next | null {
  if (e.gates.plan.state === "approved") return null;
  return { say: "Read through the shots, then approve a budget at the end.", at: "budget" };
}

/** The shot that shows most for one take: the most faces, then speech, then the lowest price. */
export function tryFirst(shots: Shot[]): Shot | undefined {
  if (shots.some((s) => s.takes.some((t) => t.url))) return undefined;
  const faces = (s: Shot) => s.pictures.filter((p) => p.endsWith("-front")).length;
  const speaks = (s: Shot) => (s.lines.length > 0 ? 1 : 0);
  return shots
    .filter((s) => s.problems.length === 0 && s.missing.length === 0)
    .sort((a, b) => faces(b) - faces(a) || speaks(b) - speaks(a) || a.price - b.price)[0];
}

/** Shots with takes to choose from, once all of a shot's takes are here. */
export const toChoose = (shots: Shot[], doing: string | null) =>
  shots.filter(
    (s) => s.chosen === null && s.takes.some((t) => t.url) && (doing !== "shoot" || s.to_render === 0),
  );

function shots(e: Episode, doing: string | null): Next | null {
  const left = e.shots.reduce((n, s) => n + s.to_render, 0);
  const seen = e.shots.some((s) => s.takes.some((t) => t.url));
  const choose = toChoose(e.shots, doing);
  const broken = e.shots.find((s) => s.chosen === null && s.problems.length > 0);
  if (broken) return { say: `${broken.id} cannot be rendered as it is written. It says why.`, at: "shots" };
  if (doing === "shoot" && choose.length === 0) return wait("the shots are rendered");
  if (!seen) {
    if (e.media_off) return connect;
    const first = tryFirst(e.shots);
    if (!first) return { say: "No shot can be rendered yet. Each one says why.", at: "shots" };
    return { say: `Test one shot before the rest: press “Try one take” on ${first.id}.`, at: "try" };
  }
  if (left > 0 && doing !== "shoot") {
    if (e.media_off) return connect;
    return { say: "Watch your test. If the faces and voices are right, render the rest with the button at the end.", at: "choose" };
  }
  const first = choose[0];
  if (first) {
    const more = choose.length > 1 ? ` ${choose.length - 1} more to choose after it.` : "";
    return { say: `Choose a take for ${first.id}.${more}`, at: "choose" };
  }
  const lost = e.shots.find((s) => s.chosen === null);
  if (lost) return { say: `${lost.id} has no take to use. Render one more of it.`, at: "shots" };
  return null;
}

/** What the cut still lacks, in the order it is asked for. */
export function lacks(e: Episode): Next | null {
  if (e.cut.voiceover.some((v) => !v.url)) {
    return e.media_off ? connect : { say: "Make the voiceover.", at: "voiceover" };
  }
  const sound = e.cut.music.find((m) => !m.url);
  if (sound) return { say: `Add the ${sound.name}, a sound file from this Mac.`, at: "music" };
  return null;
}

function cut(e: Episode, doing: string | null): Next | null {
  if (doing === "cut") return wait("the cut is made");
  if (doing === "voiceover") return wait("the voiceover is made");
  const lacking = lacks(e);
  if (lacking) return lacking;
  if (!e.cut.video) return { say: "Make the cut, with the button at the end.", at: "end" };
  if (e.cut.old) return { say: "Something changed since this cut. Make it again, with the button at the end.", at: "end" };
  return { say: "Watch the cut. Change what is wrong below it, or go on to Release.", at: "watch" };
}

function release(e: Episode, doing: string | null): Next | null {
  if (doing === "cut") return wait("the cut is made");
  if (e.cut.released) return null;
  if (e.gates.cut.state === "approved") return { say: "Copy out the finished file.", at: "end" };
  return { say: "Watch it all the way through, then approve it at the end.", at: "watch" };
}
