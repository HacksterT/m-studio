import { useRef, useState } from "react";
import { count, dollars, type Person, type Picture, type Shot } from "./api";
import { Editor, type EditorHandle } from "./edit";
import { BudgetGate, Pay, useStudio, Viewer } from "./parts";
import { Voices } from "./voices";

const total = (items: { price: number }[]) => items.reduce((sum, item) => sum + item.price, 0);

const STATE = {
  ready: "Not made yet",
  waiting: "Waiting",
  choose: "Choose one",
  chosen: "Chosen",
} as const;

export function Cast() {
  const { episode } = useStudio();
  const gate = episode.gates.refs;
  const { cast } = episode;
  const ready = cast.filter((p) => p.state === "ready");
  const choose = cast.filter((p) => p.state === "choose");
  const chosen = cast.filter((p) => p.state === "chosen");
  return (
    <>
      <p className="lead">
        Every shot is rendered with these voices and from these pictures, so people and places stay the
        same. Some pictures are made from another one, and wait until you have chosen it.
      </p>
      <BudgetGate which="refs" covers="It covers assets.md and refs.json as they are now.">
        <p>
          Episode {episode.number} uses {count(cast.length, "picture")}. The{" "}
          {cast.length - choose.length - chosen.length} not made yet cost about{" "}
          <strong>{gate.estimate === null ? "an amount shown once connected" : dollars(gate.estimate)}</strong>,
          at {episode.takes_each} takes each.
        </p>
      </BudgetGate>
      <People />
      <Voices />
      <div className="bar">
        <h2>Pictures</h2>
        <p>
          <strong>
            {chosen.length} of {cast.length}
          </strong>{" "}
          chosen{choose.length > 0 && `, ${choose.length} to choose now`}
        </p>
        {ready.length > 0 && (
          <Pay main price={total(ready)} gate={gate} action="pictures">
            Make the next {count(ready.length, "picture")}
          </Pay>
        )}
      </div>
      <ol className="list">
        {cast.map((picture) => (
          <PictureRow key={picture.name} picture={picture} />
        ))}
      </ol>
    </>
  );
}

/** Who everyone is, in the bible's own words, to judge voices and faces against. */
function People() {
  const { people } = useStudio().episode;
  const others = people.filter((p) => !p.here);
  if (people.length === 0) return null;
  return (
    <>
      <h2>Characters</h2>
      <Described people={people.filter((p) => p.here)} />
      {others.length > 0 && (
        <details>
          <summary>Others in the series: {others.map((p) => p.name).join("; ")}</summary>
          <Described people={others} />
        </details>
      )}
    </>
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
  const { episode, act, busy } = useStudio();
  const [open, setOpen] = useState<number | null>(null);
  const use = (take: number) => act("pick-picture", { name: picture.name, take });
  return (
    <li className="item">
      <header>
        <h3>{picture.name}</h3>
        <span className={`tag ${picture.state}`}>
          {picture.state === "waiting" ? `Waiting for ${picture.source}` : STATE[picture.state]}
        </span>
      </header>
      <p>{picture.words}</p>
      {picture.takes.length > 0 && (
        <ol className="takes">
          {picture.takes.map((take, i) => (
            <li key={take.number} className={take.number === picture.chosen ? "used" : undefined}>
              <button type="button" className="look" onClick={() => setOpen(i)}>
                <img src={take.url} loading="lazy" alt={`${picture.name}, take ${take.number}. Look closer`} />
              </button>
              <UseTake number={take.number} chosen={picture.chosen} busy={busy} onUse={use} />
            </li>
          ))}
        </ol>
      )}
      {picture.takes.length === 0 && picture.picture && (
        <img className="alone" src={picture.picture} alt={`${picture.name}, as chosen`} />
      )}
      <div className="row">
        {picture.state !== "waiting" && (
          <Pay
            price={picture.price}
            gate={episode.gates.refs}
            action="pictures"
            body={{ again: [picture.name] }}
          >
            Make {episode.takes_each} {picture.takes.length ? "more " : ""}takes
          </Pay>
        )}
        <Sent text={picture.sent} />
      </div>
      {open !== null && (
        <Viewer
          title={picture.name}
          takes={picture.takes}
          open={open}
          chosen={picture.chosen}
          onMove={setOpen}
          onUse={use}
          onClose={() => setOpen(null)}
        />
      )}
    </li>
  );
}

function UseTake(props: {
  number: number;
  chosen: number | null;
  busy: boolean;
  onUse: (take: number) => void;
}) {
  const used = props.number === props.chosen;
  return (
    <span className="use">
      <span className="number">Take {props.number}</span>
      {used ? (
        <strong>In use</strong>
      ) : (
        <button type="button" className="button small" disabled={props.busy} onClick={() => props.onUse(props.number)}>
          Use this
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
  return (
    <>
      <p className="lead">
        {count(shots.length, "shot")}, {episode.seconds} seconds. Each is rendered more than once, so you
        can choose the best: {takes} takes in all.
      </p>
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
  const { episode } = useStudio();
  const { shots } = episode;
  const gate = episode.gates.plan;
  const chosen = shots.filter((s) => s.chosen !== null).length;
  const owed = shots.reduce((sum, s) => sum + s.price * s.to_pay, 0);
  const left = shots.reduce((sum, s) => sum + s.to_render, 0);
  const missing = [...new Set(shots.flatMap((s) => s.missing))];
  return (
    <>
      <p className="lead">
        Try one take of a shot or two before rendering the rest. If a face does not hold, it is cheaper to
        find out now.
      </p>
      {gate.state === "approved" ? (
        <BudgetGate which="plan" covers="It covers the script, assets.md and refs.json as they are now.">
          <p>The limit for this episode's shots and voiceover.</p>
        </BudgetGate>
      ) : (
        <p className="note">Approve the episode's budget in Plan and budget before rendering.</p>
      )}
      {missing.length > 0 && (
        <p className="note">
          Not chosen in Cast yet: {missing.join(", ")}. A shot can be rendered once its own pictures are.
        </p>
      )}
      <div className="bar">
        <p>
          <strong>
            {chosen} of {shots.length}
          </strong>{" "}
          have a take chosen
        </p>
        {left > 0 && (
          <Pay
            main
            price={owed}
            gate={gate}
            action="shoot"
            blocked={missing.length > 0 ? "Choose the cast first" : null}
          >
            Render all {count(left, "take")} still planned
          </Pay>
        )}
      </div>
      <ol className="list">
        {shots.map((shot) => (
          <ShotRow key={shot.id} shot={shot} />
        ))}
      </ol>
    </>
  );
}

const ENDED: Record<string, string> = {
  rejected: "Withheld by moderation. It was charged",
  failed: "Failed. It was not charged",
  pending: "Still rendering",
};

function ShotRow({ shot }: { shot: Shot }) {
  const { episode, act, busy } = useStudio();
  return (
    <li className="item">
      <header>
        <h3>{shot.id}</h3>
        <span className={`tag ${shot.chosen ? "chosen" : shot.takes.some((t) => t.url) ? "choose" : ""}`}>
          {shot.chosen ? "Chosen" : shot.takes.some((t) => t.url) ? "Choose one" : "No takes yet"}
        </span>
        <span className="soft">
          {shot.seconds} seconds, {count(shot.planned, "take")} planned
        </span>
      </header>
      <p>{shot.words}</p>
      <Lines shot={shot} />
      {[...shot.problems, ...shot.remarks].map((p) => (
        <p key={p} className="warn">
          {p}
        </p>
      ))}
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
                  busy={busy}
                  onUse={(n) => act("pick-take", { name: shot.id, take: n })}
                />
              )}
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
                : null
          }
        >
          Render one {shot.takes.length ? "more " : ""}take
        </Pay>
        {shot.sent && <Sent text={shot.sent} />}
      </div>
    </li>
  );
}

export function CutStep() {
  const { episode, act, busy, cutting, upload } = useStudio();
  const { cut, shots } = episode;
  const editor = useRef<EditorHandle>(null);
  const gate = episode.gates.plan;
  const unpicked = shots.filter((s) => s.chosen === null).map((s) => s.id);
  const unspoken = cut.voiceover.filter((v) => !v.url);
  const noMusic = cut.music.filter((m) => !m.url).map((m) => m.name);
  const needs = [
    unpicked.length > 0 && `a chosen take for ${unpicked.join(", ")}`,
    unspoken.length > 0 && "the voiceover",
    noMusic.length > 0 && `a ${noMusic.join(" and a ")}`,
  ].filter(Boolean);
  return (
    <>
      <p className="lead">
        The chosen takes are joined with the voiceover, music, notes, captions and cards. This is free, so
        make it as often as you like.
      </p>
      <div className="two">
        <section>
          <h2>Voiceover</h2>
          {cut.voiceover.length === 0 && <p>This episode has none.</p>}
          {cut.voiceover.map((v) => (
            <div key={`${v.shot}${v.words}`} className="sound">
              <p>
                {v.shot}: “{v.words}”
              </p>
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
        <section>
          <h2>Music</h2>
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
      {(cut.timeline || shots.some((s) => s.chosen !== null)) && (
        <Editor ref={editor} cutting={cutting} ready={needs.length === 0} />
      )}
      <div className="bar">
        <p>
          {needs.length > 0 ? `Still needs ${needs.join(", ")}` : "Everything it needs is here"}
        </p>
        <button
          type="button"
          className="button main"
          disabled={busy || needs.length > 0}
          onClick={async () => {
            if ((await editor.current?.save()) !== false) await act("cut");
          }}
        >
          {cut.video ? "Make the cut again" : "Make the cut"}
        </button>
      </div>
      <Watch onEdit={(seconds) => editor.current?.open(seconds)} />
    </>
  );
}

function Watch({ onEdit }: { onEdit?: (seconds: number) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const { episode } = useStudio();
  const { cut } = episode;
  if (!cut.video) return null;
  return (
    <figure className="watch">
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
      <div className="bar">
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
