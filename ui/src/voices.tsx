import { useEffect, useState } from "react";
import { get } from "./api";
import { called } from "./next";
import { Pay, useStudio } from "./parts";

interface Voice {
  id: string;
  name: string;
  gender: string | null;
}

interface Part {
  name: string;
  line: string;
  voice: string | null;
  heard: Record<string, string>;
  price: number;
  voices: string[];
}

/** Who speaks in this episode, each with a voice that can be heard saying one of their lines. */
export function Voices() {
  const { episode } = useStudio();
  const [found, setFound] = useState<{ parts: Part[]; voices: Voice[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  // The episode is a new object after anything happens, so this is read again then too.
  useEffect(() => {
    let current = true;
    get<{ parts: Part[]; voices: Voice[] }>(`/api/episode/${episode.name}/voices`)
      .then((answer) => {
        if (!current) return;
        setFound(answer);
        setError(null);
      })
      .catch((e: Error) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [episode]);
  if (error) return <p className="warn">{error}</p>;
  if (!found || found.parts.length === 0) return null;
  return (
    <details className="part" id="voices" open={episode.voiceless.length > 0}>
      <summary>
        <h2>Voices</h2>
        <span>
          {episode.voiceless.length > 0
            ? `Choose one for ${episode.voiceless.map(called).join(", ")}`
            : "✓ Everyone who speaks has one"}
        </span>
      </summary>
      <ol className="list">
        {found.parts.map((part) => (
          <PartRow key={part.name} part={part} voices={found.voices} first={part.name === episode.voiceless[0]} />
        ))}
      </ol>
    </details>
  );
}

function PartRow({ part, voices, first }: { part: Part; voices: Voice[]; first: boolean }) {
  const { episode } = useStudio();
  const [turned, setTurned] = useState<boolean | null>(null);
  const open = turned ?? first; // the first without a voice opens by itself
  const [only, setOnly] = useState("");
  const name = (id: string) => voices.find((v) => v.id === id)?.name ?? id;
  const offered = voices.filter((v) => part.voices.includes(v.id) && (!only || v.gender === only));
  const sound = part.voice ? part.heard[part.voice] : undefined;
  return (
    <li className="item">
      <header>
        <h3>{part.name === "voiceover" ? "Voiceover" : part.name}</h3>
        <span className={`tag ${part.voice ? "chosen" : "choose"}`}>
          {part.voice ? name(part.voice) : "Choose one"}
        </span>
      </header>
      <p>“{part.line}”</p>
      <div className="row">
        {part.voice &&
          (sound ? <audio className="short" src={sound} controls preload="metadata" /> : <Hear part={part} voice={part.voice} />)}
        {voices.length > 0 && (
          <button type="button" className="button" aria-expanded={open} onClick={() => setTurned(!open)}>
            {open ? "Hide the voices" : part.voice ? "Change the voice" : "Choose a voice"}
          </button>
        )}
      </div>
      {open && (
        <>
          <div className="row">
            <label className="inline">
              <span>Show</span>
              <select value={only} onChange={(e) => setOnly(e.target.value)}>
                <option value="">Every voice</option>
                <option value="female">Women</option>
                <option value="male">Men</option>
              </select>
            </label>
            {part.name !== "voiceover" && (
              <span className="soft">
                Clips are made with the built-in voices only. A voice can come out a little different there.
              </span>
            )}
          </div>
          {episode.media_off && <p className="note">media-services is not connected.</p>}
          <ul className="voices">
            {offered.map((v) => (
              <VoiceRow key={v.id} part={part} voice={v} />
            ))}
          </ul>
        </>
      )}
    </li>
  );
}

function VoiceRow({ part, voice }: { part: Part; voice: Voice }) {
  const { act, doing } = useStudio();
  const sound = part.heard[voice.id];
  const used = part.voice === voice.id;
  return (
    <li className={used ? "used" : undefined}>
      <span>
        <strong>{voice.name}</strong> <span className="soft">{voice.gender}</span>
      </span>
      {sound ? <audio src={sound} controls preload="none" aria-label={voice.name} /> : <Hear part={part} voice={voice.id} />}
      {used ? (
        <strong className="now">In use</strong>
      ) : (
        <button
          type="button"
          className="button small"
          disabled={doing === "shoot" || doing === "voiceover"}
          onClick={() => void act("pick-voice", { name: part.name, voice: voice.id })}
        >
          Use this
        </button>
      )}
    </li>
  );
}

function Hear({ part, voice }: { part: Part; voice: string }) {
  const { episode } = useStudio();
  return (
    <Pay price={part.price} gate={episode.gates.refs} action="audition" body={{ name: part.name, voice }}>
      Hear it
    </Pay>
  );
}
