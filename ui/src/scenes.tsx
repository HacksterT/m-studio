import { useId, useState } from "react";
import { count, type Shot, type Take } from "./api";
import { named, sceneName } from "./names";
import { shotNow } from "./next";
import { BudgetGate, End, GoOn, Pay, Sent, useStudio, UseTake } from "./parts";
import { PlayThrough } from "./play";
import { rough } from "./rough";
import { arrival } from "./tale";
import { SceneWords, Suggested } from "./words";

function Lines({ shot }: { shot: Shot }) {
  if (shot.lines.length === 0) return null;
  return (
    <ul className="lines">
      {shot.lines.map(([who, words]) => (
        <li key={words}>
          <span>{who}</span> “{words}”
        </li>
      ))}
    </ul>
  );
}

/** The episode made scene by scene: what happens in it, how you get to it, and its clip. */
export function Scenes() {
  const { episode, doing } = useStudio();
  const { shots } = episode;
  const gate = episode.gates.plan;
  const [turned, setTurned] = useState<Record<string, boolean>>({}); // opened or closed by hand
  const now = shotNow(shots, doing)?.id;
  const chosen = shots.filter((s) => s.chosen !== null).length;
  const owed = shots.reduce((sum, s) => sum + s.price * s.to_pay, 0);
  const left = shots.reduce((sum, s) => sum + s.to_render, 0);
  const missing = shots.some((s) => s.missing.length > 0);
  const done = chosen === shots.length;
  return (
    <>
      <p className="lead">
        One scene at a time: read what happens, choose how you get to it, render a take and watch it. Using a take
        opens the next scene. Any scene can be opened at any time.
      </p>
      {gate.state === "approved" ? (
        <BudgetGate which="plan" covers="It covers the script, assets.md and refs.json as they are now.">
          <p>The limit for this episode's scenes and voiceover.</p>
        </BudgetGate>
      ) : (
        <p className="note">Approve the episode's budget in Plan and budget before rendering.</p>
      )}
      <PlayThrough />
      <section className="part" id="scenes">
        <header>
          <h2>Scenes</h2>
          <span>
            {done ? "✓ " : ""}
            {chosen} of {shots.length} have a take chosen
          </span>
        </header>
        <ol className="list">
          {shots.map((shot) => {
            const open = turned[shot.id] ?? shot.id === now;
            return (
              <ShotRow
                key={shot.id}
                shot={shot}
                now={shot.id === now}
                open={open}
                onTurn={() => setTurned({ ...turned, [shot.id]: !open })}
              />
            );
          })}
        </ol>
      </section>
      <End
        say={
          done
            ? "Every scene has a take."
            : doing === "shoot"
              ? "This can be left to run."
              : left > 0
                ? `Or render everything left at once: ${count(left, "take")}, for the scenes with none chosen.`
                : "Everything planned is rendered. Choose a take for each scene above."
        }
      >
        {left > 0 && (
          <Pay price={owed} gate={gate} action="shoot" blocked={missing ? "Choose the cast first" : null}>
            Render all the rest
          </Pay>
        )}
        <GoOn to="cut" ready={done} />
      </End>
    </>
  );
}

const ENDED: Record<string, string> = {
  rejected: "Withheld by moderation. It was charged",
  failed: "Failed. It was not charged",
  pending: "Still rendering",
};

function standing(shot: Shot): [string, string] {
  if (shot.chosen !== null) return [`✓ Take ${shot.chosen} chosen`, "chosen"];
  if (shot.takes.some((t) => t.status === "pending" && !t.url)) return ["Rendering", ""];
  if (shot.takes.some((t) => t.url && !t.old)) return ["Choose a take", "choose"];
  return [shot.takes.some((t) => t.url) ? "Changed since, render again" : "Not rendered yet", ""];
}

function ShotRow({ shot, now, open, onTurn }: { shot: Shot; now: boolean; open: boolean; onTurn: () => void }) {
  const { episode, act, busy, doing } = useStudio();
  const held = busy && (doing !== "shoot" || shot.chosen !== null);
  const [state, tone] = standing(shot);
  const [toStill, setToStill] = useState(false); // looking at stills, with none in use yet
  const over = episode.cut.voiceover.filter((v) => v.shot === shot.id);
  const spoken = rough(episode).frames.find((f) => f.id === shot.id)?.spoken ?? null;
  const needsStill = toStill && shot.start.kind !== "still";
  const head = (
    <button type="button" className="turn" aria-expanded={open} onClick={onTurn}>
      <strong>{sceneName(shot.id)}</strong>
      <span className={`tag ${tone}`}>{state}</span>
      <span className="soft">
        {shot.seconds} seconds{open && ` (${shot.id} in the script)`}
      </span>
      {!open && <span className="soft gist">{shot.words}</span>}
    </button>
  );
  const box = { className: `item${now ? " now" : ""}`, id: now ? "now" : undefined };
  if (!open) return <li {...box}>{head}</li>;
  return (
    <li {...box}>
      {head}
      <h3>1. What happens</h3>
      <SceneWords shot={shot} />
      <Lines shot={shot} />
      {over.map((v) => (
        <p key={v.words} className="soft">
          Voiceover: “{v.words}”
        </p>
      ))}
      {spoken !== null && spoken > shot.seconds && (
        <p className="warn">
          Its lines run {spoken.toFixed(1)} seconds when read aloud, and the scene is {shot.seconds}.
        </p>
      )}
      {[...shot.problems, ...shot.remarks].map((p) => (
        <p key={p} className="warn">
          {named(p)}
        </p>
      ))}
      <h3>2. How you get here</h3>
      <StartFrom shot={shot} toStill={toStill} onStill={setToStill} />
      <h3>3. The clip</h3>
      {shot.takes.length > 0 && (
        <ol className="takes">
          {shot.takes.map((take) => (
            <li key={take.number} className={take.number === shot.chosen ? "used" : undefined}>
              {take.url ? (
                <video src={take.url} controls playsInline preload="metadata" aria-label={`${sceneName(shot.id)}, take ${take.number}`} />
              ) : (
                <div className="none">
                  {ENDED[take.status ?? ""] ?? "The file is lost"}
                  {take.error && `: ${take.error}`}
                </div>
              )}
              {take.url && (
                <UseTake
                  number={take.number}
                  chosen={shot.chosen}
                  held={held}
                  onUse={(n) => act("pick-take", { name: shot.id, take: n })}
                />
              )}
              {take.url && <Heard take={take} />}
              {take.old && take.url && <p className="soft">Made before the script or its start changed</p>}
            </li>
          ))}
        </ol>
      )}
      <div className="row">
        <Pay
          price={shot.price}
          gate={episode.gates.plan}
          action="shoot"
          body={{ again: [shot.id] }}
          blocked={
            shot.problems.length > 0
              ? "The problem above comes first"
              : shot.missing.length > 0
                ? `Needs ${shot.missing.join(", ")}`
                : needsStill
                  ? "Choose a still first, or another start"
                  : shot.start.waits && named(shot.start.waits)
          }
        >
          {shot.takes.length ? "Pay for one more take" : "Render one take"}
        </Pay>
        {shot.sent && <Sent text={shot.sent} />}
      </div>
    </li>
  );
}

/** What the speech model on this Mac heard in a take. It hears words, and sees nothing. */
function Heard({ take: { heard } }: { take: Take }) {
  if (!heard) return null;
  if (heard.differs.length === 0) {
    return (
      <p className="soft">
        {heard.lines.length > 0 ? `✓ Says its words, ${heard.from} to ${heard.to} seconds` : "✓ No one speaks"}
      </p>
    );
  }
  return heard.differs.map(([line, sounds]) => (
    <p key={line} className="warn">
      {!line
        ? `No one should speak, and it sounds like “${sounds}”. It may be a cry or a breath`
        : sounds === "nothing"
          ? `“${line}” was not heard`
          : `“${line}” sounds like “${sounds}”`}
    </p>
  ));
}

/** How the scene is reached, and so what it opens on, seen before it is paid for. */
function StartFrom({ shot, toStill, onStill }: { shot: Shot; toStill: boolean; onStill: (on: boolean) => void }) {
  const { episode, act, busy } = useStudio();
  const { start } = shot;
  const [draft, setDraft] = useState<string | null>(null);
  const field = useId();
  const words = draft ?? start.still_words;
  const kind = toStill ? "still" : start.kind;
  const { say, best } = arrival(shot);
  const choose = (to: "fresh" | "still" | "last", of?: string) => {
    onStill(to === "still");
    if (to !== "still") void act("start", { name: shot.id, start: to, of });
  };
  const still = start.stills.find((s) => s.number === start.still)?.url ?? start.stills[0]?.url ?? null;
  return (
    <section className="start" aria-label={`How you get to ${sceneName(shot.id)}`}>
      <p>{say}</p>
      <div className="ways">
        {start.ends.map((end) => (
          <Way
            key={end.shot}
            name={`Carry on from ${sceneName(end.shot).toLowerCase()}`}
            on={kind === "last" && start.last === end.shot}
            best={best === end.shot}
            picture={end.url}
            empty={end.waits ? named(end.waits) : ""}
            onChoose={() => choose("last", end.shot)}
          >
            Opens on exactly its last frame and goes on from there. If this is blurred or in the wrong place,
            choose another way.
          </Way>
        ))}
        <Way
          name="A new still"
          on={kind === "still"}
          best={best === "still"}
          picture={still}
          empty="Not made yet"
          onChoose={() => choose("still")}
        >
          A picture you make first, for cents, and open on. For a new place, a jump in time or another angle.
        </Way>
        <Way
          name="Portraits and place"
          on={kind === "fresh"}
          best={false}
          picture={null}
          empty="No picture to open on"
          onChoose={() => choose("fresh")}
        >
          The model frames it itself, so it may not match the scene before.
        </Way>
      </div>
      {kind === "last" && start.url && start.last && (
        <img className="alone" src={start.url} alt={`The last frame of ${sceneName(start.last).toLowerCase()}`} />
      )}
      {kind === "still" && (
        <>
          <p className="soft">
            The scene opens on the still you choose. Stills can use {start.still_from.map((from) => named(` ${from}`).trim()).join("; ")}.
          </p>
          {start.stills.length > 0 && (
            <ol className="takes">
              {start.stills.map((still) => (
                <li key={still.number} className={still.number === start.still ? "used" : undefined}>
                  <img src={still.url} alt={`${sceneName(shot.id)}, still ${still.number}`} />
                  <UseTake
                    what="Still"
                    number={still.number}
                    chosen={start.still}
                    held={busy}
                    onUse={(n) => act("start", { name: shot.id, start: "still", still: n })}
                  />
                </li>
              ))}
            </ol>
          )}
          {shot.suggested.still && (
            <Suggested name={shot.id} kind="still" suggestion={shot.suggested.still}>
              <button
                type="button"
                className="button"
                disabled={busy || words === shot.suggested.still.words}
                onClick={() => setDraft(shot.suggested.still?.words ?? null)}
              >
                {words === shot.suggested.still.words ? "It is in the box below" : "Put it in the box below"}
              </button>
            </Suggested>
          )}
          <div className="words">
            <label htmlFor={field}>What the still shows</label>
            <textarea id={field} rows={4} value={words} onChange={(e) => setDraft(e.target.value)} />
            <p className="soft">
              One moment, before anything happens. Name who is in it: only their portraits are sent, so leave out
              anyone who comes in later. This does not change the script.
            </p>
          </div>
          <div className="row">
            <Pay
              price={start.still_price}
              gate={episode.gates.plan}
              action="stills"
              body={{ name: shot.id, words }}
              blocked={
                shot.missing.length > 0
                  ? `Needs ${shot.missing.join(", ")}`
                  : words.trim()
                    ? null
                    : "Say what the still shows first"
              }
            >
              Make 2 {start.stills.length ? "more " : ""}stills
            </Pay>
          </div>
        </>
      )}
    </section>
  );
}

/** One way to a scene, with what it would open on. */
function Way(props: {
  name: string;
  on: boolean;
  best: boolean;
  picture: string | null;
  empty: string;
  onChoose: () => void;
  children: string;
}) {
  const { busy } = useStudio();
  return (
    <button type="button" className="way" aria-pressed={props.on} disabled={busy} onClick={props.onChoose}>
      {props.picture ? <img src={props.picture} alt="" /> : <span className="none">{props.empty}</span>}
      <span>
        <strong>{props.name}</strong>
        {props.best && <span className="tag chosen">Usually best here</span>}
        <span className="soft">{props.children}</span>
      </span>
    </button>
  );
}
