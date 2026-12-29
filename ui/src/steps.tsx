import { type ReactNode, useId, useRef, useState } from "react";
import { count, dollars, type Person, type Picture, type Shot, type Suggestion, type Take } from "./api";
import { Editor, type EditorHandle } from "./edit";
import { lacks, shotNow } from "./next";
import { BudgetGate, End, GoOn, Pay, Turns, useStudio, Viewer } from "./parts";
import { Voices } from "./voices";

const total = (items: { price: number }[]) => items.reduce((sum, item) => sum + item.price, 0);

export function Cast() {
  const { episode, doing } = useStudio();
  const gate = episode.gates.refs;
  const { cast } = episode;
  const [open, setOpen] = useState<string | null>(null);
  const ready = cast.filter((p) => p.state === "ready");
  const choose = cast.filter((p) => p.state === "choose");
  const chosen = cast.filter((p) => p.state === "chosen");
  const later = cast.filter((p) => p.state === "ready" || p.state === "waiting");
  const current = choose.find((p) => p.name === open) ?? choose[0];
  const label = (name: string) => cast.find((p) => p.name === name)?.label ?? name;
  const done = chosen.length === cast.length && episode.voiceless.length === 0;
  const making = doing === "pictures";
  return (
    <>
      <p className="lead">
        Who is in it, how they sound and how they look. Every shot is rendered from what you choose here, so
        people and places stay the same.
      </p>
      <BudgetGate which="refs" covers="It covers assets.md and refs.json as they are now.">
        <p>
          Episode {episode.number} uses {count(cast.length, "picture")}. The {later.length} not made yet cost about{" "}
          <strong>{gate.estimate === null ? "an amount shown once connected" : dollars(gate.estimate)}</strong>,
          at {episode.takes_each} takes each. Hearing a voice costs under a cent.
        </p>
      </BudgetGate>
      <People />
      <Voices />
      <section className="part" id="pictures">
        <header>
          <h2>Pictures</h2>
          <span>
            {chosen.length === cast.length ? "✓ " : ""}
            {chosen.length} of {cast.length} chosen
          </span>
        </header>
        <Finished what="pictures chosen" items={chosen}>
          {chosen.map((picture) => (
            <PictureRow key={picture.name} picture={picture} />
          ))}
        </Finished>
        {current && (
          <div id="choose" className="now-choosing">
            <Turns ids={choose.map((p) => p.name)} open={current.name} names={label} onOpen={setOpen} />
            <PictureRow key={current.name} picture={current} />
          </div>
        )}
        {later.length > 0 && (
          <div className="later">
            <h3>{making ? "Being made, and still to make" : "Still to make"}</h3>
            <ul>
              {later.map((p) => (
                <li key={p.name}>
                  {p.label}
                  {p.state === "waiting" && p.source && (
                    <span className="soft">, once you have chosen {label(p.source)}</span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
      <End
        say={
          done
            ? "Everyone and everywhere is chosen."
            : making
              ? "Pictures are being made. You can choose from the ones that are here."
              : choose.length > 0
                ? `Choose ${count(choose.length, "more picture")} above first.`
                : ready.length > 0
                  ? `Everything made so far is chosen. These come next: ${ready.map((p) => p.label).join("; ")}.`
                  : "Finish the steps above first."
        }
      >
        {ready.length > 0 || later.length > 0 ? (
          <Pay
            main
            price={total(ready)}
            gate={gate}
            action="pictures"
            blocked={choose.length > 0 ? "Choose the ones above first" : ready.length === 0 ? "Nothing can be made yet" : null}
          >
            Make the next {count(ready.length, "picture")}
          </Pay>
        ) : (
          <GoOn to="plan" ready={done} />
        )}
      </End>
    </>
  );
}

/** What is settled, folded out of the way. It can still be opened and changed. */
function Finished({ what, items, children }: { what: string; items: unknown[]; children: ReactNode }) {
  if (items.length === 0) return null;
  return (
    <details className="finished">
      <summary>
        ✓ {items.length} {what}. Look again, or change one
      </summary>
      <ol className="list">{children}</ol>
    </details>
  );
}

/** Who everyone is, in the bible's own words, to judge voices and faces against. */
function People() {
  const { people, voiceless, cast } = useStudio().episode;
  const others = people.filter((p) => !p.here);
  if (people.length === 0) return null;
  return (
    <details className="part" open={voiceless.length > 0 || cast.every((p) => p.state !== "chosen")}>
      <summary>
        <h2>Characters</h2>
        <span>Who everyone is, from the bible</span>
      </summary>
      <Described people={people.filter((p) => p.here)} />
      {others.length > 0 && (
        <details>
          <summary>Others in the series: {others.map((p) => p.name).join("; ")}</summary>
          <Described people={others} />
        </details>
      )}
    </details>
  );
}

function Described({ people }: { people: Person[] }) {
  return (
    <ul className="people">
      {people.map((person) => (
        <li key={person.name} className="item">
          <h3>{person.name}</h3>
          {person.about.map((a) => (
            <p key={a.words}>
              {a.label && <strong>{a.label}: </strong>}
              {a.words}
            </p>
          ))}
        </li>
      ))}
    </ul>
  );
}

function PictureRow({ picture }: { picture: Picture }) {
  const { episode, act, busy, doing } = useStudio();
  const [open, setOpen] = useState<number | null>(null);
  const settled = picture.state === "chosen";
  // One not chosen yet can be, while others are made. Changing one they are made from cannot.
  const held = settled ? busy : busy && doing !== "pictures" && doing !== "audition";
  const use = (take: number) => act("pick-picture", { name: picture.name, take });
  const from = episode.cast.find((p) => p.name === picture.source);
  const beside = from?.picture ? { url: from.picture, label: from.label } : null;
  return (
    <li className="item">
      <h3>{picture.label}</h3>
      {!settled && (
        <p>
          <strong>Press “Use this” under the best one.</strong> Click a picture to see it large
          {beside && ", next to the one you chose. It should be the same person"}.
        </p>
      )}
      <p className="soft">{picture.words}</p>
      {picture.takes.length > 0 && (
        <div className="compare">
          {beside && (
            <figure>
              <img src={beside.url} alt={`${beside.label}, as chosen`} />
              <figcaption>
                <strong>You chose this</strong> {beside.label}
              </figcaption>
            </figure>
          )}
          <ol className="takes">
            {picture.takes.map((take, i) => (
              <li key={take.number} className={take.number === picture.chosen ? "used" : undefined}>
                <button type="button" className="look" onClick={() => setOpen(i)}>
                  <img src={take.url} loading="lazy" alt={`${picture.label}, take ${take.number}. Look closer`} />
                </button>
                <UseTake number={take.number} chosen={picture.chosen} held={held} onUse={use} />
              </li>
            ))}
          </ol>
        </div>
      )}
      {picture.takes.length === 0 && picture.picture && (
        <img className="alone" src={picture.picture} alt={`${picture.label}, as chosen`} />
      )}
      <details>
        <summary>None of these is right?</summary>
        <div className="row">
          <Pay price={picture.price} gate={episode.gates.refs} action="pictures" body={{ again: [picture.name] }}>
            Pay for {episode.takes_each} more takes
          </Pay>
          <Sent text={picture.sent} />
        </div>
      </details>
      {open !== null && (
        <Viewer
          title={picture.label}
          takes={picture.takes}
          open={open}
          chosen={picture.chosen}
          held={held}
          beside={beside}
          onMove={setOpen}
          onUse={use}
          onClose={() => setOpen(null)}
        />
      )}
    </li>
  );
}

function UseTake(props: {
  what?: "Take" | "Still";
  number: number;
  chosen: number | null;
  held: boolean;
  onUse: (take: number) => void;
}) {
  const used = props.number === props.chosen;
  return (
    <span className="use">
      <span className="number">{props.what ?? "Take"} {props.number}</span>
      {used ? (
        <strong>{props.what === "Still" ? "Starts here" : "In use"}</strong>
      ) : (
        <button type="button" className="button choose" disabled={props.held} onClick={() => props.onUse(props.number)}>
          {props.what === "Still" ? "Start from this" : "Use this"}
        </button>
      )}
    </span>
  );
}

function Sent({ text }: { text: string }) {
  return (
    <details>
      <summary>Exactly what is sent</summary>
      <pre>{text}</pre>
    </details>
  );
}

export function PlanStep() {
  const { episode } = useStudio();
  const { shots, cut } = episode;
  const takes = shots.reduce((n, s) => n + s.planned, 0);
  const approved = episode.gates.plan.state === "approved";
  return (
    <>
      <p className="lead">
        {count(shots.length, "shot")}, {episode.seconds} seconds. Each is rendered more than once, so you
        can choose the best: {takes} takes in all.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Shot</th>
              <th>Seconds</th>
              <th>What happens</th>
              <th>Takes</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {shots.map((shot) => (
              <tr key={shot.id}>
                <th scope="row">{shot.id}</th>
                <td>{shot.seconds}</td>
                <td>
                  {shot.words}
                  <Lines shot={shot} />
                  {shot.problems.map((p) => (
                    <p key={p} className="warn">
                      {p}
                    </p>
                  ))}
                </td>
                <td>{shot.planned}</td>
                <td>{episode.media_off ? "" : dollars(shot.price * shot.planned)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {cut.voiceover.length > 0 && (
        <>
          <h2>Voiceover</h2>
          {cut.voiceover.map((v) => (
            <p key={`${v.shot}${v.words}`}>
              {v.shot}: “{v.words}”
            </p>
          ))}
        </>
      )}
      <BudgetGate which="plan" covers="It covers the script, assets.md and refs.json as they are now.">
        <p>
          The whole episode costs about{" "}
          <strong>
            {episode.gates.plan.estimate === null
              ? "an amount shown once connected"
              : dollars(episode.gates.plan.estimate)}
          </strong>
          . You can approve less, try a shot or two, and raise it later.
        </p>
      </BudgetGate>
      <End say={approved ? "The budget is approved. Nothing has been rendered yet." : "Approve a budget above first."}>
        <GoOn to="board" ready={approved} />
      </End>
    </>
  );
}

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

export function Shots() {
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
        Work down the list: render one take, watch it, and use it or pay for another. Using one opens the next
        shot. Any shot can be opened at any time.
      </p>
      {gate.state === "approved" ? (
        <BudgetGate which="plan" covers="It covers the script, assets.md and refs.json as they are now.">
          <p>The limit for this episode's shots and voiceover.</p>
        </BudgetGate>
      ) : (
        <p className="note">Approve the episode's budget in Plan and budget before rendering.</p>
      )}
      <section className="part" id="shots">
        <header>
          <h2>Shots</h2>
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
            ? "Every shot has a take."
            : doing === "shoot"
              ? "This can be left to run."
              : left > 0
                ? `Or render everything left at once: ${count(left, "take")}, for the shots with none chosen.`
                : "Everything planned is rendered. Choose a take for each shot above."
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
  const needsStill = toStill && shot.start.kind !== "still";
  const head = (
    <button type="button" className="turn" aria-expanded={open} onClick={onTurn}>
      <strong>{shot.id}</strong>
      <span className={`tag ${tone}`}>{state}</span>
      <span className="soft">{shot.seconds} seconds</span>
      {!open && <span className="soft gist">{shot.words}</span>}
    </button>
  );
  const box = { className: `item${now ? " now" : ""}`, id: now ? "now" : undefined };
  if (!open) return <li {...box}>{head}</li>;
  return (
    <li {...box}>
      {head}
      <ShotWords shot={shot} />
      <Lines shot={shot} />
      {[...shot.problems, ...shot.remarks].map((p) => (
        <p key={p} className="warn">
          {p}
        </p>
      ))}
      <StartFrom shot={shot} toStill={toStill} onStill={setToStill} />
      {shot.takes.length > 0 && (
        <ol className="takes">
          {shot.takes.map((take) => (
            <li key={take.number} className={take.number === shot.chosen ? "used" : undefined}>
              {take.url ? (
                <video src={take.url} controls playsInline preload="metadata" aria-label={`${shot.id}, take ${take.number}`} />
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
                  : shot.start.waits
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

/** What happens in a shot, to be read, edited, or replaced by what was suggested. */
export function ShotWords({ shot }: { shot: Shot }) {
  return (
    <>
      <Words
        name={shot.id}
        words={shot.words}
        edit="Edit the prompt"
        label={`What happens in ${shot.id}`}
        suggestion={shot.suggested.shot}
      >
        This changes the script. Keep spoken words in quotation marks. A note *(like this)* is not sent.
      </Words>
      {shot.cautions.length > 0 && shot.chosen === null && (
        <div className="note">
          <strong>Worth a look before you pay</strong>
          <ul>
            {shot.cautions.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

/** A wording someone proposes. It changes nothing until one of its buttons is pressed. */
function Suggested(props: { name: string; kind: "shot" | "still"; suggestion: Suggestion; children: ReactNode }) {
  const { act, busy } = useStudio();
  const { name, kind, suggestion } = props;
  return (
    <section className="suggested" aria-label={`Suggested for ${name}`}>
      <p>
        <strong>Suggested.</strong> {suggestion.why}
      </p>
      <blockquote>{suggestion.words}</blockquote>
      <div className="row">
        {props.children}
        <button type="button" className="link" disabled={busy} onClick={() => void act("dismiss", { name, kind })}>
          Dismiss
        </button>
      </div>
    </section>
  );
}

/** Words in the script, which are what the model is told: a shot's, or a voiceover line's. */
function Words(props: {
  name: string;
  words: string;
  edit: string;
  label: string;
  voiceover?: boolean;
  suggestion?: Suggestion | null;
  children: ReactNode;
}) {
  const { name, words, voiceover = false, suggestion } = props;
  const { episode, act, busy } = useStudio();
  const [draft, setDraft] = useState<string | null>(null);
  const field = useId();
  const gate = episode.gates.plan;
  const keeps = gate.state === "approved";
  const save = (to: string) => act("words", { name, was: words, words: to, keep: keeps, voiceover });
  const kept = keeps ? `, and keep the ${dollars(gate.limit ?? 0)} limit` : "";
  if (draft === null) {
    return (
      <div className="words">
        <p className={voiceover ? undefined : "soft"}>{voiceover ? `${name}: “${words}”` : words}</p>
        <button type="button" className="button small" disabled={busy} onClick={() => setDraft(words)}>
          {props.edit}
        </button>
        {suggestion && (
          <Suggested name={name} kind="shot" suggestion={suggestion}>
            <button type="button" className="button" disabled={busy} onClick={() => void save(suggestion.words)}>
              Use it{kept}
            </button>
            <button type="button" className="button" disabled={busy} onClick={() => setDraft(suggestion.words)}>
              Edit it first
            </button>
          </Suggested>
        )}
      </div>
    );
  }
  const same = draft.split(/\s+/).filter(Boolean).join(" ") === words;
  return (
    <form
      className="words"
      onSubmit={async (e) => {
        e.preventDefault();
        if (await save(draft)) setDraft(null);
      }}
    >
      <label htmlFor={field}>{props.label}</label>
      <textarea id={field} rows={voiceover ? 3 : 5} value={draft} autoFocus onChange={(e) => setDraft(e.target.value)} />
      <p className="soft">
        {props.children}
        {keeps && ` Saving also approves your ${dollars(gate.limit ?? 0)} limit again, for the changed script.`}
      </p>
      <div className="row">
        <button type="submit" className="button main" disabled={busy || same}>
          Save{kept}
        </button>
        <button type="button" className="link" onClick={() => setDraft(null)}>
          Cancel
        </button>
      </div>
    </form>
  );
}

const STARTS = { fresh: "Portraits and place", still: "A new still" };

/** What the shot opens on, seen before it is paid for. */
export function StartFrom({ shot, toStill, onStill }: { shot: Shot; toStill: boolean; onStill: (on: boolean) => void }) {
  const { episode, act, busy } = useStudio();
  const { start } = shot;
  const [draft, setDraft] = useState<string | null>(null);
  const field = useId();
  const words = draft ?? start.still_words;
  const kind = toStill ? "still" : start.kind;
  const choose = (to: "fresh" | "still" | "last", of?: string) => {
    onStill(to === "still");
    if (to !== "still") void act("start", { name: shot.id, start: to, of });
  };
  return (
    <section className="start" aria-label={`How ${shot.id} starts`}>
      <div className="turns">
        <strong>Start from</strong>
        {(["fresh", "still"] as const).map((to) => (
          <button
            key={to}
            type="button"
            className="button small"
            aria-pressed={kind === to}
            disabled={busy}
            onClick={() => choose(to)}
          >
            {STARTS[to]}
          </button>
        ))}
        {start.lasts.map((of) => (
          <button
            key={of}
            type="button"
            className="button small"
            aria-pressed={kind === "last" && start.last === of}
            disabled={busy}
            onClick={() => choose("last", of)}
          >
            Last frame of {of}
          </button>
        ))}
      </div>
      {kind === "fresh" && (
        <p className="soft">
          No starting picture. The model works out the framing itself, so it may not match the shot before.
        </p>
      )}
      {kind === "last" &&
        (start.url ? (
          <figure>
            <img src={start.url} alt={`The last frame of ${start.last}`} />
            <figcaption>
              The shot opens on exactly this and carries on. If it is blurred, or in the wrong place, choose
              another start.
            </figcaption>
          </figure>
        ) : (
          <p className="warn">{start.waits}</p>
        ))}
      {kind === "still" && (
        <>
          <p className="soft">
            The shot opens on the still you choose. Stills can use {start.still_from.join("; ")}.
          </p>
          {start.stills.length > 0 && (
            <ol className="takes">
              {start.stills.map((still) => (
                <li key={still.number} className={still.number === start.still ? "used" : undefined}>
                  <img src={still.url} alt={`${shot.id}, still ${still.number}`} />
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

export function CutStep() {
  const { episode, act, busy, cutting, upload } = useStudio();
  const { cut, shots } = episode;
  const editor = useRef<EditorHandle>(null);
  const [asked, setAsked] = useState(false);
  const gate = episode.gates.plan;
  const unpicked = shots.filter((s) => s.chosen === null).map((s) => s.id);
  const unspoken = cut.voiceover.filter((v) => !v.url);
  const lacking = unpicked.length > 0 || lacks(episode) !== null;
  const stale = !cut.video || cut.old || cut.waiting.length > 0;
  return (
    <>
      <p className="lead">
        The chosen takes are joined with the voiceover, music, notes, captions and cards. This is free, so
        make it as often as you like.
      </p>
      <div className="two">
        <section id="voiceover">
          <h2>1. Voiceover</h2>
          {cut.voiceover.length === 0 && <p>This episode has none.</p>}
          {cut.voiceover.map((v) => (
            <div key={`${v.shot}${v.words}`} className="sound">
              <Words name={v.shot} words={v.words} edit="Edit the line" label={`Voiceover on ${v.shot}`} voiceover>
                This changes the script. Tags direct the voice and are never captioned: [pause], [long-pause], [breath]
                or [sigh] at a point, and {"<soft>, <whisper> or <slow>"} around words, as in{" "}
                {"<soft>come home</soft>"}. The Narrate page in media-services has them all.
              </Words>
              {v.url ? <audio src={v.url} controls preload="metadata" /> : <p className="soft">Not made yet</p>}
              {v.old && <p className="warn">Its words or voice have changed since it was read.</p>}
              {v.url && (
                <Pay price={v.price} gate={gate} action="voiceover" body={{ again: [v.shot] }}>
                  Read it again
                </Pay>
              )}
            </div>
          ))}
          {unspoken.length > 0 && (
            <Pay price={total(unspoken)} gate={gate} action="voiceover">
              Make the voiceover
            </Pay>
          )}
        </section>
        <section id="music">
          <h2>2. Music</h2>
          {cut.music.map((m) => (
            <div key={m.name} className="sound">
              <p>{m.name === "theme" ? "Theme" : "Sting, at the very end"}</p>
              {m.url ? <audio src={m.url} controls preload="metadata" /> : <p className="soft">Not added yet</p>}
              <label className="button small">
                {m.url ? "Replace it" : `Add the ${m.name}`}
                <input
                  type="file"
                  accept="audio/*"
                  disabled={busy}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) void upload(m.name, file);
                    e.target.value = "";
                  }}
                />
              </label>
            </div>
          ))}
        </section>
      </div>
      <Watch onEdit={(seconds) => editor.current?.open(seconds)} />
      {(cut.video || cut.timeline) && <Editor ref={editor} cutting={cutting} ready={!lacking} />}
      <End
        say={
          lacking
            ? (lacks(episode)?.say ?? `Choose a take for ${unpicked.join(", ")} first.`)
            : !cut.video
              ? "Everything it needs is here."
              : stale
                ? "Something changed since this cut."
                : "This cut is up to date. Change anything above to make it again."
        }
      >
        <span className="row">
          <button
            type="button"
            className={stale ? "button main" : "button"}
            disabled={busy || asked || lacking || !stale}
            onClick={async () => {
              setAsked(true);
              if ((await editor.current?.save()) !== false) await act("cut");
              setAsked(false);
            }}
          >
            {cut.video ? "Make the cut again" : "Make the cut"}
          </button>
          {cut.video && <GoOn to="release" ready={!busy && !cut.old} />}
        </span>
      </End>
    </>
  );
}

function Watch({ onEdit }: { onEdit?: (seconds: number) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const { episode } = useStudio();
  const { cut } = episode;
  if (!cut.video) return null;
  return (
    <figure className="watch" id="watch">
      <video ref={video} key={cut.video} src={cut.video} controls playsInline preload="metadata" aria-label="The cut" />
      <figcaption>
        <p>
          {cut.length !== null && `${cut.length.toFixed(1)} seconds, `}
          made {new Date((cut.made_at ?? 0) * 1000).toLocaleString()}
        </p>
        {cut.old && <p className="warn">Something changed since. Make the cut again to see it.</p>}
        {cut.waiting.length > 0 && <p className="warn">Spoken without captions: {cut.waiting.join(", ")}</p>}
        {onEdit && !cut.old && (
          <p>
            Pause where something is wrong, then{" "}
            <button
              type="button"
              className="link"
              onClick={() => {
                video.current?.pause();
                onEdit(video.current?.currentTime ?? 0);
              }}
            >
              change the shot on screen
            </button>
          </p>
        )}
      </figcaption>
    </figure>
  );
}

export function Release() {
  const { episode, act, busy } = useStudio();
  const { cut } = episode;
  const gate = episode.gates.cut;
  if (!cut.video) return <p className="lead">There is no cut yet. It is made in the step before this.</p>;
  const approved = gate.state === "approved";
  return (
    <>
      <p className="lead">
        Watch it through, on a phone if you can, with and without sound. Your approval is for this exact
        file, so a new cut needs a new one.
      </p>
      <Watch />
      <div className="end" id="end">
        <p>
          {cut.released
            ? `Released: ${cut.released}`
            : approved
              ? "Approved. It has not left yet"
              : gate.state === "withdrawn"
                ? "The cut was made again since you approved one"
                : "Not approved"}
        </p>
        {approved ? (
          <button
            type="button"
            className="button main"
            disabled={busy || cut.released !== null}
            onClick={() => void act("export")}
          >
            Copy out the finished file
          </button>
        ) : (
          <button
            type="button"
            className="button main"
            disabled={busy}
            onClick={() => void act("approve", { gate: "cut", files: gate.files })}
          >
            Approve this cut
          </button>
        )}
      </div>
    </>
  );
}
