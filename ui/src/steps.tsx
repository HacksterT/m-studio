import { type ReactNode, useRef, useState } from "react";
import { count, dollars, type Person, type Picture } from "./api";
import { Editor, type EditorHandle } from "./edit";
import { named, sceneName } from "./names";
import { lacks } from "./next";
import { BudgetGate, End, GoOn, Pay, Sent, Turns, useStudio, UseTake, Viewer } from "./parts";
import { Voices } from "./voices";
import { ReadLine } from "./words";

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
        Who is in it, how they sound and how they look. Every scene is rendered from what you choose here, so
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

export function PlanStep() {
  const { episode } = useStudio();
  const { shots } = episode;
  const takes = shots.reduce((n, s) => n + s.planned, 0);
  const approved = episode.gates.plan.state === "approved";
  return (
    <>
      <p className="lead">
        {count(shots.length, "scene")}, {episode.seconds} seconds. Each may need more than one take, so the plan
        allows {takes} in all. The story is read and changed in the first step.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Scene</th>
              <th>Seconds</th>
              <th>What happens</th>
              <th>Takes</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {shots.map((shot) => (
              <tr key={shot.id}>
                <th scope="row">{sceneName(shot.id)}</th>
                <td>{shot.seconds}</td>
                <td>
                  {shot.words}
                  {shot.problems.map((p) => (
                    <p key={p} className="warn">
                      {named(p)}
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
      <BudgetGate which="plan" covers="It covers the script, assets.md and refs.json as they are now.">
        <p>
          The whole episode costs about{" "}
          <strong>
            {episode.gates.plan.estimate === null
              ? "an amount shown once connected"
              : dollars(episode.gates.plan.estimate)}
          </strong>
          . You can approve less, try a scene or two, and raise it later.
        </p>
      </BudgetGate>
      <End say={approved ? "The budget is approved. Nothing has been rendered yet." : "Approve a budget above first."}>
        <GoOn to="scenes" ready={approved} />
      </End>
    </>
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
  const editable = cut.video !== null || cut.timeline;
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
            <div key={v.file} className="sound">
              <ReadLine line={v} lead={sceneName(v.shot)}>
                {v.url ? <audio src={v.url} controls preload="metadata" /> : <p className="soft">Not made yet</p>}
              </ReadLine>
            </div>
          ))}
          {unspoken.length > 0 && (
            <Pay price={total(unspoken)} gate={gate} action="voiceover">
              Make the voiceover
            </Pay>
          )}
          {editable ? (
            <button type="button" className="button" disabled={cutting} onClick={() => editor.current?.add()}>
              Add a voiceover
            </button>
          ) : (
            <p className="soft">Once there is a cut, you can add a line to any scene here.</p>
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
      {editable && <Editor ref={editor} cutting={cutting} ready={!lacking} />}
      <End
        say={
          lacking
            ? (lacks(episode)?.say ?? `Choose a take for ${unpicked.map(sceneName).join(", ")} first.`)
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
        {cut.waiting.length > 0 && <p className="warn">Spoken without captions: {cut.waiting.map(named).join(", ")}</p>}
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
              change the scene on screen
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
