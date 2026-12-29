import { useEffect, useMemo, useRef, useState } from "react";
import type { Shot } from "./api";
import { type Cue, plain, type Rough, rough, ticks } from "./board";
import { End, GoOn, Pay, useStudio } from "./parts";
import { ShotWords, StartFrom } from "./steps";

/** How every shot opens, in order, and the whole of it played with its voices. No clip is needed. */
export function Board() {
  const { episode } = useStudio();
  const { shots, cut } = episode;
  const play = useMemo(() => rough({ shots, cut }), [shots, cut]);
  const player = useRef<PlayerHandle>(null);
  const [turned, setTurned] = useState<string | null>(null);
  const bare = play.frames.filter((f) => !f.picture).length;
  const unread = [...shots.flatMap((s) => s.readings), ...cut.voiceover].filter((l) => !l.url);
  const gate = episode.gates.plan;
  const open = turned ?? shots.find((s) => s.start.kind === "fresh")?.id;
  return (
    <>
      <p className="lead">
        Every shot's opening picture, in order. Settle them here, where one costs cents, and play the episode
        through before a clip is paid for. A still cannot show movement, so an exit can still go wrong.
      </p>
      {gate.state !== "approved" && (
        <p className="note">Approve the episode's budget in Plan and budget before making anything.</p>
      )}
      <Player play={play} ref={player} />
      <section className="part" id="board">
        <header>
          <h2>Shots</h2>
          <span>
            {bare === 0 ? "✓ " : ""}
            {shots.length - bare} of {shots.length} have an opening picture
          </span>
        </header>
        <ol className="board">
          {play.frames.map((f) => (
            <li key={f.id} className={f.id === open ? "used" : undefined}>
              <button type="button" className="look" aria-label={`Play from ${f.id}`} onClick={() => player.current?.from(f.at)}>
                {f.picture ? <img src={f.picture} alt="" /> : <span className="none">No picture yet</span>}
              </button>
              <p>
                <strong>{f.id}</strong> <span className="soft">{f.seconds} seconds</span>
              </p>
              {f.like && <p className="soft">Carries on from {f.like}</p>}
              {f.spoken !== null && f.spoken > f.seconds && (
                <p className="warn">
                  Its lines run {f.spoken.toFixed(1)} seconds, and the shot is {f.seconds}.
                </p>
              )}
              <button type="button" className="button small" aria-pressed={f.id === open} onClick={() => setTurned(f.id)}>
                How it opens
              </button>
            </li>
          ))}
        </ol>
        {shots.filter((s) => s.id === open).map((s) => (
          <Opening key={s.id} shot={s} />
        ))}
      </section>
      <End
        say={
          unread.length > 0
            ? "Have the lines read to hear the episode as you play it. They are rough readings: the clips are acted anew."
            : bare > 0
              ? "The lines are read. A shot with no picture is left to the video model to frame."
              : "Every shot has an opening. Play it through once more, then go on."
        }
      >
        {unread.length > 0 && (
          <Pay price={unread.reduce((sum, l) => sum + l.price, 0)} gate={gate} action="read">
            Read the lines
          </Pay>
        )}
        <GoOn to="shots" ready={gate.state === "approved"} />
      </End>
    </>
  );
}

function Opening({ shot }: { shot: Shot }) {
  const [toStill, setToStill] = useState(false);
  return (
    <div className="item now" id="now">
      <strong>{shot.id}</strong>
      <ShotWords shot={shot} />
      <StartFrom shot={shot} toStill={toStill} onStill={setToStill} />
    </div>
  );
}

interface PlayerHandle {
  from: (seconds: number) => void;
}

function Player({ play, ref }: { play: Rough; ref: React.Ref<PlayerHandle> }) {
  const [at, setAt] = useState(0);
  const [since, setSince] = useState<{ at: number; clock: number } | null>(null); // null while stopped
  const box = useRef<HTMLElement>(null);

  // Sounds are started by the clock, each from where it would be by then, so play can begin anywhere.
  useEffect(() => {
    if (!since) return;
    const heard = new Map<Cue, HTMLAudioElement>();
    let frame = 0;
    const tick = () => {
      const now = since.at + (performance.now() - since.clock) / 1000;
      for (const cue of play.cues) {
        if (!cue.url || heard.has(cue) || now < cue.at || now >= cue.at + cue.seconds) continue;
        const sound = new Audio(cue.url);
        sound.currentTime = now - cue.at;
        heard.set(cue, sound);
        sound.play().catch(() => {}); // stopped before it began
      }
      if (now >= play.seconds) {
        setAt(0);
        setSince(null);
        return;
      }
      setAt(now);
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      for (const sound of heard.values()) sound.pause();
    };
  }, [since, play]);

  const from = (seconds: number) => {
    setAt(seconds);
    setSince({ at: seconds, clock: performance.now() });
  };
  const handle: PlayerHandle = {
    from: (seconds) => {
      from(seconds);
      box.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    },
  };
  useEffect(() => {
    if (typeof ref === "function") ref(handle);
    else if (ref) ref.current = handle;
  });

  const shown = play.frames.findLast((f) => f.at <= at) ?? play.frames[0];
  const said = play.cues.find((c) => c.at <= at && at < c.at + c.seconds);
  if (!shown) return null;
  return (
    <figure className="rough" id="rough" ref={box}>
      <div className="frame">
        {shown.picture ? <img src={shown.picture} alt={`${shown.id} opens`} /> : <div className="none">{shown.id} has no picture yet</div>}
        {since && said && <p className="said">{plain(said.words)}</p>}
      </div>
      <figcaption>
        <p>
          <strong>{shown.id}</strong>{" "}
          <span className="time">
            {ticks(at)} of {ticks(play.seconds)}
          </span>
        </p>
        <input
          type="range"
          aria-label="Where in the episode"
          min={0}
          max={play.seconds}
          step={0.1}
          value={at}
          onChange={(e) => (since ? from(Number(e.target.value)) : setAt(Number(e.target.value)))}
        />
        <button type="button" className="button main" onClick={() => (since ? setSince(null) : from(at))}>
          {since ? "Pause" : at > 0 ? "Go on playing" : "Play it through"}
        </button>
      </figcaption>
    </figure>
  );
}
