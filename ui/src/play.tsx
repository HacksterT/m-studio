import { useEffect, useMemo, useState } from "react";
import { sceneName } from "./names";
import { Pay, useStudio } from "./parts";
import { type Cue, plain, type Rough, rough, ticks } from "./rough";

/** The whole episode played from its opening pictures, with its lines read aloud. No clip is needed. */
export function PlayThrough() {
  const { episode } = useStudio();
  const { shots, cut } = episode;
  const play = useMemo(() => rough({ shots, cut }), [shots, cut]);
  const unread = [...shots.flatMap((s) => s.readings), ...cut.voiceover].filter((l) => !l.url);
  return (
    <details className="part" id="rough">
      <summary>
        <h2>Play the episode through</h2>
        <span>from its opening pictures, with the lines read aloud</span>
      </summary>
      <Player play={play} />
      {unread.length > 0 && (
        <Pay price={unread.reduce((sum, l) => sum + l.price, 0)} gate={episode.gates.plan} action="read">
          Have the lines read
        </Pay>
      )}
      <p className="soft">
        They are rough readings and never reach the cut: the clips are acted anew. A picture cannot show movement.
      </p>
    </details>
  );
}

function Player({ play }: { play: Rough }) {
  const [at, setAt] = useState(0);
  const [since, setSince] = useState<{ at: number; clock: number } | null>(null); // null while stopped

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
  const shown = play.frames.findLast((f) => f.at <= at) ?? play.frames[0];
  const said = play.cues.find((c) => c.at <= at && at < c.at + c.seconds);
  if (!shown) return null;
  return (
    <figure className="rough">
      <div className="frame">
        {shown.picture ? <img src={shown.picture} alt={`${sceneName(shown.id)} opens`} /> : <div className="none">{sceneName(shown.id)} has no picture yet</div>}
        {since && said && <p className="said">{plain(said.words)}</p>}
      </div>
      <figcaption>
        <p>
          <strong>{sceneName(shown.id)}</strong>{" "}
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
