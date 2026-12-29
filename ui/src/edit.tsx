import { type ReactNode, type Ref, useCallback, useEffect, useId, useImperativeHandle, useRef, useState } from "react";
import { dollars, get, putJson } from "./api";
import { named, sceneName } from "./names";
import { Pay, useStudio } from "./parts";
import {
  changeNote, changeShot, leaveOut, moveShot, type Music, NOTE, type Note, playing, putBack, round,
  type ShotCut, shotAt, type Timeline,
} from "./timeline";
import { ReadLine } from "./words";

interface File {
  url: string;
  seconds: number | null;
}

interface Opened {
  was: string | null;
  timeline: Timeline;
  first: Timeline;
  clips: Record<string, File>;
  voices: Record<string, File>;
  words: Record<string, string>;
  by_hand: { shot: string | null; words: string }[];
  fonts: string[];
  note_font: string;
  problems: string[];
}

export interface EditorHandle {
  /** Send what is not saved yet. False if it could not be. */
  save: () => Promise<boolean>;
  /** Open the shot that plays this far into the cut. */
  open: (seconds: number) => void;
  /** Begin a new line of voiceover on the scene that is open. */
  add: () => void;
}

const FRAME = 1 / 24;

/** The timeline being edited. Changes save themselves, one at a time and in order. */
function useDraft(name: string, cutting: boolean, onSaved: () => void) {
  const [opened, setOpened] = useState<Opened | null>(null);
  const [draft, setDraft] = useState<Timeline | null>(null);
  const [past, setPast] = useState<Timeline[]>([]);
  const [problems, setProblems] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const latest = useRef<Timeline | null>(null);
  const saved = useRef<Timeline | null>(null);
  const was = useRef<string | null>(null);
  const going = useRef<Promise<boolean> | null>(null);
  const timer = useRef(0);
  const last = useRef({ key: "", at: 0 });
  const told = useRef(onSaved);
  told.current = onSaved;
  const path = `/api/episode/${name}/timeline`;

  const open = useCallback(async () => {
    try {
      const found = await get<Opened>(path);
      was.current = found.was;
      latest.current = saved.current = found.timeline;
      setOpened(found);
      setDraft(found.timeline);
      setProblems(found.problems);
      setPast([]);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [path]);

  const save = useCallback(() => {
    clearTimeout(timer.current);
    going.current ??= (async () => {
      await null; // so `going` is set before this can end
      try {
        while (latest.current !== saved.current) {
          setSaving(true);
          const sending = latest.current;
          const answer = await putJson<{ was: string; problems: string[] }>(path, {
            was: was.current,
            timeline: sending,
          });
          was.current = answer.was;
          saved.current = sending;
          setProblems(answer.problems);
          setError(null);
          told.current();
        }
        return true;
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
        return false;
      } finally {
        going.current = null;
        setSaving(false);
      }
    })();
    return going.current;
  }, [path]);

  const show = useCallback(
    (next: Timeline) => {
      latest.current = next;
      setDraft(next);
      clearTimeout(timer.current);
      timer.current = window.setTimeout(save, 600);
    },
    [save],
  );

  /** Changes with the same key in quick succession, as in a drag, are undone together. */
  const change = useCallback(
    (make: (t: Timeline) => Timeline, key = "") => {
      const before = latest.current;
      if (!before) return;
      const next = make(before);
      if (next === before) return;
      const now = Date.now();
      const same = key !== "" && key === last.current.key && now - last.current.at < 1000;
      last.current = { key, at: now };
      if (!same) setPast((p) => [...p.slice(-99), before]);
      show(next);
    },
    [show],
  );

  const undo = () => {
    const before = past.at(-1);
    if (!before) return;
    last.current = { key: "", at: 0 };
    setPast(past.slice(0, -1));
    show(before);
  };

  // Making the cut can put newly chosen takes in, so it is read again after.
  useEffect(() => {
    if (!cutting) void open();
  }, [cutting, open]);

  useEffect(() => {
    const leaving = (e: BeforeUnloadEvent) => {
      if (latest.current !== saved.current) e.preventDefault();
    };
    addEventListener("beforeunload", leaving);
    return () => {
      removeEventListener("beforeunload", leaving);
      if (latest.current !== saved.current) void save();
    };
  }, [save]);

  return { opened, draft, change, undo: past.length > 0 ? undo : null, open, save, saving, error, problems };
}

export function Editor(props: { ref: Ref<EditorHandle>; cutting: boolean; ready: boolean }) {
  const { episode, refresh } = useStudio();
  const { opened, draft, change, undo, open, save, saving, error, problems } = useDraft(
    episode.name,
    props.cutting,
    () => void refresh(), // the cut is older than this now, and the page says so
  );
  const [chosen, setChosen] = useState<string | null>(null);
  const [from, setFrom] = useState<{ at: number } | null>(null); // a new object is a new request
  // Kept here, so that opening another scene to put it on does not lose what was typed.
  const [line, setLine] = useState<string | null>(null);
  const lines = useRef<number | null>(null);
  const top = useRef<HTMLElement>(null);
  const spoken = episode.cut.voiceover.length;
  useEffect(() => {
    if (props.cutting) lines.current = spoken; // as it was when the job began
  }, [props.cutting]);
  useEffect(() => {
    if (!props.cutting && lines.current !== null && spoken > lines.current) setLine(null);
  }, [props.cutting]);
  const length = (id: string) =>
    opened?.clips[id]?.seconds ?? episode.shots.find((s) => s.id === id)?.seconds ?? 0;

  useImperativeHandle(props.ref, () => ({
    save,
    open: (seconds) => {
      const found = draft && shotAt(draft, length, seconds);
      if (found) {
        setChosen(found.id);
        setFrom({ at: found.at });
      }
      top.current?.scrollIntoView({ behavior: "smooth" });
    },
    add: () => {
      setLine((typed) => typed ?? "");
      top.current?.scrollIntoView({ behavior: "smooth" });
    },
  }));

  if (!opened || !draft) {
    return error ? <p className="warn">{error}</p> : <p className="soft">Opening the cut…</p>;
  }
  const shot = draft.shots.find((s) => s.id === chosen) ?? draft.shots[0];
  const out = opened.first.shots.filter((s) => !draft.shots.some((d) => d.id === s.id));
  const cards = draft.cards.reduce((sum, c) => sum + c.seconds, 0);
  const total = draft.shots.reduce((sum, s) => sum + playing(s, length(s.id)), cards);
  const loose = opened.by_hand.filter((n) => !draft.shots.some((s) => s.id === n.shot));
  return (
    <section className="editor" ref={top} inert={props.cutting}>
      <header>
        <h2>Edit the cut</h2>
        <span className="soft">
          {round(total, 1)} seconds. <span role="status">{error ? "Not saved" : saving ? "Saving…" : "Saved"}</span>
        </span>
        <button type="button" className="button small" disabled={!undo} onClick={() => undo?.()}>
          Undo
        </button>
      </header>
      {error && (
        <p className="warn">
          {error}{" "}
          <button type="button" className="link" onClick={() => void open()}>
            Go back to what is saved
          </button>
        </p>
      )}
      {props.ready && problems.length > 0 && (
        <div className="warn">
          Before it can be cut:
          <ul>
            {problems.map((p) => (
              <li key={p}>{named(p)}</li>
            ))}
          </ul>
        </div>
      )}
      <ol className="strip" aria-label="Scenes, in order">
        {draft.shots.map((s) => (
          <li key={s.id}>
            <button
              type="button"
              aria-pressed={s === shot}
              onClick={() => {
                setChosen(s.id);
                setFrom(null);
              }}
            >
              <Thumb file={opened.clips[s.id]} at={s.start} />
              <strong>{sceneName(s.id)}</strong>
              <span>{round(playing(s, length(s.id)), 1)} s</span>
            </button>
          </li>
        ))}
      </ol>
      {out.length > 0 && (
        <p className="row">
          <span className="soft">Left out:</span>
          {out.map((s) => (
            <button
              key={s.id}
              type="button"
              className="button small"
              onClick={() => {
                change((t) => putBack(t, opened.first, s.id));
                setChosen(s.id);
              }}
            >
              Put {sceneName(s.id)} back
            </button>
          ))}
        </p>
      )}
      {loose.map((n) => (
        <p key={n.words} className="note">
          The script leaves this to you: {n.words}
        </p>
      ))}
      {shot && (
        <ShotEditor
          key={shot.id}
          shot={shot}
          draft={draft}
          opened={opened}
          change={change}
          from={from}
          length={length(shot.id)}
          line={line}
          onLine={setLine}
          save={save}
        />
      )}
      <Around draft={draft} first={opened.first} change={change} />
    </section>
  );
}

function Thumb({ file, at }: { file: File | undefined; at: number }) {
  if (!file) return <span className="thumb">No take</span>;
  return <video className="thumb" src={`${file.url}#t=${at + 0.1}`} muted playsInline preload="metadata" aria-hidden="true" />;
}

/** A line to be read by the voiceover's voice and laid over a scene from where it is paused. */
function NewLine(props: {
  shot: string;
  at: number;
  words: string;
  onWords: (words: string | null) => void;
  save: () => Promise<boolean>;
}) {
  const { gates, cut } = useStudio().episode;
  const { shot, at, words, onWords } = props;
  const field = useId();
  const typed = words.trim();
  return (
    <div className="words">
      <label htmlFor={field}>New voiceover on {sceneName(shot)}</label>
      <textarea id={field} rows={3} value={words} onChange={(e) => onWords(e.target.value)} />
      <p>
        Begins at {at.toFixed(1)} s, where the scene is paused. <span className="soft">Play it or drag the line under it
        to begin somewhere else. It can be moved after, too.</span>
      </p>
      <p className="soft">This also adds it to the script, and approves your {dollars(gates.plan.limit ?? 0)} limit again for it.</p>
      <div className="row">
        <Pay
          main
          price={typed.length * cut.letter_price}
          gate={gates.plan}
          action="line"
          body={{ name: shot, at, words: typed, keep: true }}
          blocked={typed ? null : "Type what it says"}
          first={props.save}
        >
          Read it and add it
        </Pay>
        <button type="button" className="link" onClick={() => onWords(null)}>
          Cancel
        </button>
      </div>
    </div>
  );
}

type Change = (make: (t: Timeline) => Timeline, key?: string) => void;

function ShotEditor(props: {
  shot: ShotCut;
  draft: Timeline;
  opened: Opened;
  change: Change;
  from: { at: number } | null;
  length: number;
  /** The new line of voiceover being written, if one is. */
  line: string | null;
  onLine: (words: string | null) => void;
  save: () => Promise<boolean>;
}) {
  const { shot, draft, opened, change, length, from } = props;
  const { episode } = useStudio();
  const file = opened.clips[shot.id];
  const video = useRef<HTMLVideoElement>(null);
  const sounds = useRef(new Map<string, HTMLAudioElement>());
  const [now, setNow] = useState(from?.at ?? shot.start);
  const [on, setOn] = useState(false);
  const [note, setNote] = useState<number | null>(shot.overlays.length > 0 ? 0 : null);
  const end = shot.end ?? length;
  const into = now - shot.start;
  const place = draft.shots.indexOf(shot);
  const set = (what: Partial<ShotCut>, key?: string) => change((t) => changeShot(t, shot.id, what), key);
  const setOne = (i: number, what: Partial<Note>, key?: string) =>
    change((t) => changeNote(t, shot.id, i, what), key && `${shot.id} ${i} ${key}`);

  const seek = (to: number) => {
    const at = Math.min(Math.max(0, to), Math.max(0, length - FRAME));
    if (video.current) video.current.currentTime = at;
    setNow(at);
  };
  useEffect(() => {
    if (from) seek(from.at);
  }, [from]);

  // While it plays: stop at the end of the trim, and lay the voiceover over it.
  const state = useRef({ shot, end });
  state.current = { shot, end };
  useEffect(() => {
    if (!on) return;
    let frame = 0;
    const look = () => {
      const v = video.current;
      if (!v) return;
      const { shot: s, end: stop } = state.current;
      setNow(v.currentTime);
      for (const voice of s.vo) {
        const sound = sounds.current.get(voice.file);
        const late = v.currentTime - s.start - voice.at;
        if (sound?.paused && late >= 0 && late < (sound.duration || 0) - 0.1) {
          sound.currentTime = late;
          sound.volume = Math.min(1, 10 ** (voice.gain_db / 20));
          void sound.play().catch(() => {});
        }
      }
      if (v.currentTime >= stop - FRAME || v.ended) v.pause();
      else frame = requestAnimationFrame(look);
    };
    frame = requestAnimationFrame(look);
    return () => {
      cancelAnimationFrame(frame);
      for (const sound of sounds.current.values()) sound.pause();
    };
  }, [on]);

  const play = () => {
    const v = video.current;
    if (!v) return;
    if (on) return v.pause();
    if (now >= end - 0.1 || now < shot.start) seek(shot.start);
    v.volume = Math.min(1, 10 ** (shot.gain_db / 20));
    void v.play().catch(() => {});
  };

  const add = (text = NOTE.text) => {
    const at = round(Math.max(0, Math.min(into, end - shot.start - 1)), 1);
    set({ overlays: [...shot.overlays, { ...NOTE, text, at, y: Math.min(72, NOTE.y + 14 * shot.overlays.length) }] });
    setNote(shot.overlays.length);
  };
  const script = opened.first.shots.find((s) => s.id === shot.id);
  const gone = script?.vo.filter((v) => !shot.vo.some((x) => x.file === v.file)) ?? [];
  const lost = script?.overlays.filter((o) => !shot.overlays.some((x) => x.text === o.text)) ?? [];
  const left = opened.by_hand.filter((n) => n.shot === shot.id);
  const picked = note === null ? undefined : shot.overlays[note];
  const said = (name: string) => episode.cut.voiceover.find((v) => v.file === name);

  return (
    <div className="bench">
      <div className="stage">
        <div className="frame">
          {file ? (
            <video
              ref={video}
              src={file.url}
              playsInline
              preload="auto"
              aria-label={`${shot.id}, take ${shot.take}`}
              onLoadedMetadata={() => seek(now)}
              onPlay={() => setOn(true)}
              onPause={() => setOn(false)}
            />
          ) : (
            <p className="none">Choose a take in Scenes to see it here</p>
          )}
          {shot.vo.map((v) => {
            const url = said(v.file)?.url ?? opened.voices[v.file]?.url;
            return (
              url && (
                <audio
                  key={v.file}
                  src={url}
                  preload="auto"
                  ref={(it) => {
                    if (it) sounds.current.set(v.file, it);
                    else sounds.current.delete(v.file);
                  }}
                />
              )
            );
          })}
          {picked && !on && <div className="covered" aria-hidden="true" />}
          {shot.overlays.map((o, i) => {
            const shown = into >= o.at - 1e-6 && (o.seconds === null || into < o.at + o.seconds);
            if (!shown && (on || i !== note)) return null;
            return (
              <NoteOnFrame
                key={i}
                note={o}
                series={episode.series}
                selected={i === note && !on}
                faint={!shown}
                onSelect={() => setNote(i)}
                onMove={(x, y) => setOne(i, { x, y }, "place")}
              />
            );
          })}
        </div>
        <Track length={length} start={shot.start} end={end} now={now} onSeek={seek} />
        <div className="row">
          <button type="button" className="button" disabled={!file} onClick={play}>
            {on ? "Pause" : "Play the scene"}
          </button>
          <span className="soft time">
            {into.toFixed(1)} of {(end - shot.start).toFixed(1)} s
          </span>
        </div>
      </div>

      <div className="panel">
        <header className="row">
          <h3>{sceneName(shot.id)}</h3>
          <button type="button" className="button small" disabled={place === 0} onClick={() => change((t) => moveShot(t, shot.id, -1))}>
            Move earlier
          </button>
          <button
            type="button"
            className="button small"
            disabled={place === draft.shots.length - 1}
            onClick={() => change((t) => moveShot(t, shot.id, 1))}
          >
            Move later
          </button>
          <button type="button" className="button small" disabled={draft.shots.length < 2} onClick={() => change((t) => leaveOut(t, shot.id))}>
            Leave it out
          </button>
        </header>
        <p className="soft">{opened.words[shot.id]}</p>

        <fieldset>
          <legend>Voiceover</legend>
          {shot.vo.map((v, i) => {
            const all = (what: Partial<typeof v>, key: string) =>
              set({ vo: shot.vo.map((x, n) => (n === i ? { ...x, ...what } : x)) }, `${shot.id} ${v.file} ${key}`);
            const words = said(v.file);
            const seconds = words?.seconds ?? opened.voices[v.file]?.seconds;
            const over = v.at + (seconds ?? 0) - (end - shot.start);
            return (
              <div key={v.file} className="voiced">
                {words && <ReadLine line={words} />}
                <div className="fields">
                  <Seconds label="Begins" value={v.at} most={end - shot.start} onChange={(at) => all({ at }, "at")} />
                  <Loudness label="Loudness" value={v.gain_db} onChange={(gain_db) => all({ gain_db }, "gain")} />
                </div>
                {over > FRAME ? (
                  <p className="warn">
                    It runs {Math.max(0.1, over).toFixed(1)} s past the end of the scene, so it cannot be cut. Begin it
                    earlier, or make it shorter.
                  </p>
                ) : (
                  seconds && (
                    <p className="soft">
                      Ends at {(v.at + seconds).toFixed(1)} of {(end - shot.start).toFixed(1)} s
                    </p>
                  )
                )}
                <button type="button" className="link" onClick={() => set({ vo: shot.vo.filter((x) => x !== v) })}>
                  Leave this line out
                </button>
              </div>
            );
          })}
          {gone.map((v) => (
            <button key={v.file} type="button" className="button small" onClick={() => set({ vo: [...shot.vo, v] })}>
              Put back “{said(v.file)?.words ?? v.file}”
            </button>
          ))}
          {props.line === null ? (
            <button type="button" className="button small" onClick={() => props.onLine("")}>
              Add a voiceover
            </button>
          ) : (
            <NewLine
              shot={shot.id}
              at={round(Math.min(Math.max(0, into), end - shot.start), 1)}
              words={props.line}
              onWords={props.onLine}
              save={props.save}
            />
          )}
        </fieldset>

        <fieldset>
          <legend>Trim</legend>
          <div className="row">
            <button type="button" className="button small" disabled={now >= end - 0.2} onClick={() => set({ start: round(now) })}>
              Start here
            </button>
            <button
              type="button"
              className="button small"
              disabled={now <= shot.start + 0.2}
              onClick={() => set({ end: now >= length - 0.05 ? null : round(now) })}
            >
              End here
            </button>
            {(shot.start > 0 || shot.end !== null) && (
              <button type="button" className="link" onClick={() => set({ start: 0, end: null })}>
                Use all of it
              </button>
            )}
          </div>
          <Loudness label="Loudness of the scene" value={shot.gain_db} onChange={(gain_db) => set({ gain_db }, `${shot.id} gain`)} />
        </fieldset>

        <fieldset>
          <legend>Words on the scene</legend>
          {left.map((n) => (
            <p key={n.words} className="note">
              The script leaves this to you: {n.words}
            </p>
          ))}
          <div className="row">
            {shot.overlays.map((o, i) => (
              <button key={i} type="button" className="button small chip" aria-pressed={i === note} onClick={() => setNote(i)}>
                {o.text}
              </button>
            ))}
            <button type="button" className="button small" onClick={() => add()}>
              Add words
            </button>
            {lost.map((o) => (
              <button
                key={o.text}
                type="button"
                className="button small"
                onClick={() => {
                  set({ overlays: [...shot.overlays, o] });
                  setNote(shot.overlays.length);
                }}
              >
                Put back “{o.text}”
              </button>
            ))}
          </div>
          {picked && note !== null && (
            <NoteFields
              note={picked}
              into={round(Math.max(0, into), 1)}
              length={end - shot.start}
              fonts={opened.fonts}
              usual={opened.note_font}
              onChange={(what, key) => setOne(note, what, key)}
              onRemove={() => {
                set({ overlays: shot.overlays.filter((_, i) => i !== note) });
                setNote(shot.overlays.length > 1 ? 0 : null);
              }}
            />
          )}
        </fieldset>
      </div>
    </div>
  );
}

function Track(props: { length: number; start: number; end: number; now: number; onSeek: (at: number) => void }) {
  const part = (n: number) => `${props.length ? (100 * n) / props.length : 0}%`;
  return (
    <div className="track">
      <div className="used" style={{ left: part(props.start), right: `calc(100% - ${part(props.end)})` }} />
      <input
        type="range"
        aria-label="Where in the take"
        min={0}
        max={props.length}
        step={FRAME}
        value={props.now}
        onChange={(e) => props.onSeek(Number(e.target.value))}
      />
    </div>
  );
}

function noteUrl(series: string, n: Note): string {
  const look = new URLSearchParams({ text: n.text, style: n.style, turn: `${n.turn}`, size: `${n.size}` });
  if (n.font) look.set("font", n.font);
  return `/api/series/${series}/note.png?${look}`;
}

/** Follows a value once it has been still for a moment. */
function useSettled<T>(value: T, ms: number): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return settled;
}

/** A note over the picture, drawn by the studio as the cut will have it, and moved by dragging. */
function NoteOnFrame(props: {
  note: Note;
  series: string;
  selected: boolean;
  faint: boolean;
  onSelect: () => void;
  onMove: (x: number, y: number) => void;
}) {
  const { note, onMove } = props;
  const url = useSettled(noteUrl(props.series, note), 200);
  const [box, setBox] = useState<[number, number, number, number] | null>(null);
  const held = useRef<{ x: number; y: number; from: Note } | null>(null);
  const to = (x: number, y: number) =>
    onMove(round(Math.min(100, Math.max(0, x)), 1), round(Math.min(100, Math.max(0, y)), 1));
  const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] } as const;
  return (
    <div
      className={`ink${props.faint ? " faint" : ""}`}
      style={{ transform: `translate(${note.x - 50}%, ${note.y - 50}%)` }}
    >
      <img src={url} alt="" draggable={false} onLoad={(e) => setBox(inked(e.currentTarget))} />
      {box && (
        <button
          type="button"
          className={props.selected ? "grip on" : "grip"}
          aria-label={`${note.text}. Drag it, or move it with the arrow keys`}
          style={{ left: `${box[0]}%`, top: `${box[1]}%`, width: `${box[2]}%`, height: `${box[3]}%` }}
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId);
            held.current = { x: e.clientX, y: e.clientY, from: note };
            props.onSelect();
          }}
          onPointerMove={(e) => {
            const frame = e.currentTarget.parentElement;
            if (!held.current || !frame) return;
            const { x, y, from } = held.current;
            if (e.clientX === x && e.clientY === y) return;
            to(from.x + (100 * (e.clientX - x)) / frame.clientWidth, from.y + (100 * (e.clientY - y)) / frame.clientHeight);
          }}
          onPointerUp={() => (held.current = null)}
          onPointerCancel={() => (held.current = null)}
          onFocus={props.onSelect}
          onKeyDown={(e) => {
            const by = step[e.key as keyof typeof step];
            if (!by) return;
            e.preventDefault();
            to(note.x + by[0], note.y + by[1]);
          }}
        />
      )}
    </div>
  );
}

/** Where the words are in a note's picture, in percent: left, top, width, height. */
function inked(img: HTMLImageElement): [number, number, number, number] | null {
  const [w, h] = [135, 240];
  const canvas = Object.assign(document.createElement("canvas"), { width: w, height: h });
  const draw = canvas.getContext("2d");
  if (!draw) return null;
  draw.drawImage(img, 0, 0, w, h);
  const { data } = draw.getImageData(0, 0, w, h);
  let [left, top, right, bottom] = [w, h, -1, -1];
  for (let i = 3; i < data.length; i += 4) {
    if ((data[i] ?? 0) < 16) continue;
    const x = ((i - 3) / 4) % w;
    const y = Math.floor((i - 3) / 4 / w);
    left = Math.min(left, x);
    right = Math.max(right, x);
    top = Math.min(top, y);
    bottom = Math.max(bottom, y);
  }
  if (right < 0) return null;
  return [((left - 2) / w) * 100, ((top - 2) / h) * 100, ((right - left + 5) / w) * 100, ((bottom - top + 5) / h) * 100];
}

function NoteFields(props: {
  note: Note;
  into: number;
  length: number;
  fonts: string[];
  usual: string;
  onChange: (what: Partial<Note>, key?: string) => void;
  onRemove: () => void;
}) {
  const { note, into, onChange } = props;
  return (
    <div className="fields">
      <label className="wide">
        <span>Words</span>
        <textarea rows={2} maxLength={500} value={note.text} onChange={(e) => onChange({ text: e.target.value }, "text")} />
      </label>
      <label>
        <span>Look</span>
        <select
          value={note.style}
          onChange={(e) =>
            onChange(e.target.value === "printed" ? { style: "printed", turn: 0, size: 52, font: null } : { style: "note", turn: 2, size: 84 })
          }
        >
          <option value="note">Handwritten</option>
          <option value="printed">Printed card</option>
        </select>
      </label>
      <label>
        <span>Lettering</span>
        <select value={note.font ?? ""} onChange={(e) => onChange({ font: e.target.value || null })}>
          <option value="">{note.style === "note" ? `The series' own, ${props.usual}` : "The usual print"}</option>
          {props.fonts.map((f) => (
            <option key={f} value={f}>
              {f}
            </option>
          ))}
        </select>
      </label>
      <Slide label="Size" value={note.size} least={24} most={200} step={2} onChange={(size) => onChange({ size }, "size")} />
      <Slide label="Tilt" value={note.turn} least={-20} most={20} step={0.5} unit="°" onChange={(turn) => onChange({ turn }, "turn")} />
      <Seconds label="Appears" value={note.at} most={props.length} onChange={(at) => onChange({ at }, "at")} />
      <label>
        <span>Stays</span>
        <select
          value={note.seconds === null ? "end" : "for"}
          onChange={(e) =>
            onChange({ seconds: e.target.value === "end" ? null : round(Math.max(0.5, Math.min(3, props.length - note.at)), 1) })
          }
        >
          <option value="end">To the end of the scene</option>
          <option value="for">For a time</option>
        </select>
      </label>
      {note.seconds !== null && (
        <Seconds label="For" value={note.seconds} least={0.1} most={props.length} onChange={(seconds) => onChange({ seconds }, "for")} />
      )}
      <div className="row wide">
        <button type="button" className="button small" disabled={into >= props.length - 0.1} onClick={() => onChange({ at: into })}>
          Appear at this moment
        </button>
        <button type="button" className="button small" disabled={into <= note.at + 0.1} onClick={() => onChange({ seconds: round(into - note.at, 1) })}>
          Go at this moment
        </button>
        <button type="button" className="link" onClick={props.onRemove}>
          Remove these words
        </button>
      </div>
    </div>
  );
}

function Slide(props: {
  label: string;
  value: number;
  least: number;
  most: number;
  step: number;
  unit?: string;
  onChange: (value: number) => void;
}) {
  return (
    <label>
      <span>
        {props.label} <output>{`${props.value}${props.unit ?? ""}`}</output>
      </span>
      <input
        type="range"
        min={props.least}
        max={props.most}
        step={props.step}
        value={props.value}
        onChange={(e) => props.onChange(Number(e.target.value))}
      />
    </label>
  );
}

function Loudness({ label, value, onChange }: { label: string; value: number; onChange: (db: number) => void }) {
  return <Slide label={label} value={value} least={-40} most={12} step={1} unit=" dB" onChange={onChange} />;
}

/** A number of seconds. What is typed counts once it is one, so it can be cleared and retyped. */
function Seconds(props: { label: string; value: number; least?: number; most?: number; onChange: (n: number) => void }) {
  const { value, least = 0, most } = props;
  const [typed, setTyped] = useState<string | null>(null);
  const field = useId();
  return (
    <label htmlFor={field}>
      <span>{props.label}, seconds</span>
      <input
        id={field}
        type="number"
        min={least}
        max={most === undefined ? undefined : round(most, 1)}
        step={0.1}
        value={typed ?? value}
        onChange={(e) => {
          setTyped(e.target.value);
          const n = e.target.valueAsNumber;
          if (Number.isFinite(n) && n >= least) props.onChange(round(n));
        }}
        onBlur={() => setTyped(null)}
      />
    </label>
  );
}

/** The end card's lines. An empty one is only on its way to being typed, so it is not sent. */
function Lines({ lines, onChange }: { lines: string[]; onChange: (lines: string[]) => void }) {
  const [typed, setTyped] = useState<string | null>(null);
  return (
    <label className="wide">
      <span>End card, a line each</span>
      <textarea
        rows={Math.max(2, lines.length)}
        value={typed ?? lines.join("\n")}
        onChange={(e) => {
          setTyped(e.target.value);
          const full = e.target.value.split("\n").filter((line) => line.trim());
          if (full.length > 0) onChange(full);
        }}
        onBlur={() => setTyped(null)}
      />
    </label>
  );
}

/** What is not in one shot: the music, the sting and the cards. */
function Around({ draft, first, change }: { draft: Timeline; first: Timeline; change: Change }) {
  const music = (i: number, what: Partial<Music>, key?: string) =>
    change((t) => ({ ...t, music: t.music.map((m, n) => (n === i ? { ...m, ...what } : m)) }), key && `music ${i} ${key}`);
  const sting = draft.sting;
  const order = draft.shots.map((s) => s.id);
  const pick = (label: ReactNode, value: string, from: string[], onChange: (id: string) => void) => (
    <label>
      <span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {from.map((id) => (
          <option key={id} value={id}>
            {sceneName(id)}
          </option>
        ))}
      </select>
    </label>
  );
  const absent = first.cards.filter((c) =>
    c.kind === "end" ? !draft.cards.some((d) => d.kind === "end") : !draft.cards.some((d) => d.kind === "verse" && d.reference === c.reference),
  );
  // Verses come before the end card, in the script's order.
  const back = (card: (typeof absent)[number]) =>
    change((t) => ({ ...t, cards: card.kind === "end" ? [...t.cards, card] : [card, ...t.cards] }));
  return (
    <div className="two">
      <section>
        <h3>Music</h3>
        {draft.music.length === 0 && <p className="soft">None. The theme is not used.</p>}
        {draft.music.map((m, i) => (
          <div key={i} className="fields">
            {pick("From", m.from, order.slice(0, order.indexOf(m.to) + 1), (from) => music(i, { from, at: 0 }))}
            <Seconds label="Into it" value={m.at} onChange={(at) => music(i, { at }, "at")} />
            {pick("To the end of", m.to, order.slice(order.indexOf(m.from)), (to) => music(i, { to }))}
            <Seconds label="Skip the first" value={m.start} onChange={(start) => music(i, { start }, "start")} />
            <Loudness label="Loudness" value={m.gain_db} onChange={(gain_db) => music(i, { gain_db }, "gain")} />
            <button type="button" className="link" onClick={() => change((t) => ({ ...t, music: t.music.filter((_, n) => n !== i) }))}>
              Remove this stretch
            </button>
          </div>
        ))}
        <button
          type="button"
          className="button small"
          onClick={() =>
            change((t) => {
              const id = t.shots[0]?.id ?? "";
              return { ...t, music: [...t.music, { file: "theme", from: id, at: 0, to: id, start: 0, gain_db: -18 }] };
            })
          }
        >
          Add a stretch of the theme
        </button>
        <h3>Sting</h3>
        {sting ? (
          <div className="fields">
            {pick("In", sting.shot, order, (shot) => change((t) => ({ ...t, sting: { ...sting, shot, at: 0 } })))}
            <Seconds label="Into it" value={sting.at} onChange={(at) => change((t) => ({ ...t, sting: { ...sting, at } }), "sting at")} />
            <Loudness label="Loudness" value={sting.gain_db} onChange={(gain_db) => change((t) => ({ ...t, sting: { ...sting, gain_db } }), "sting gain")} />
            <button type="button" className="link" onClick={() => change((t) => ({ ...t, sting: null }))}>
              Do without a sting
            </button>
          </div>
        ) : (
          <button
            type="button"
            className="button small"
            onClick={() =>
              change((t) => {
                const known = first.sting && t.shots.some((s) => s.id === first.sting?.shot);
                const last = t.shots.at(-1)?.id ?? "";
                return { ...t, sting: known ? first.sting : { file: "sting", shot: last, at: 0, gain_db: -6 } };
              })
            }
          >
            Use the sting
          </button>
        )}
      </section>
      <section>
        <h3>Cards at the end</h3>
        {draft.cards.map((card, i) => {
          const set = (what: object, key?: string) =>
            change((t) => ({ ...t, cards: t.cards.map((c, n) => (n === i ? { ...c, ...what } : c)) }), key && `card ${i} ${key}`);
          return (
            <div key={i} className="fields">
              {card.kind === "verse" ? (
                <>
                  <p className="wide">
                    “{card.text}” {card.reference}
                  </p>
                  {pick("Over a picture from", card.still.shot, order, (shot) => set({ still: { shot, at: 0 } }))}
                  <Seconds label="Into it" value={card.still.at} onChange={(at) => set({ still: { ...card.still, at } }, "still")} />
                </>
              ) : (
                <Lines lines={card.lines} onChange={(lines) => set({ lines }, "lines")} />
              )}
              <Seconds label="Shows for" value={card.seconds} least={0.1} onChange={(seconds) => set({ seconds }, "seconds")} />
              <button type="button" className="link" onClick={() => change((t) => ({ ...t, cards: t.cards.filter((_, n) => n !== i) }))}>
                Leave this card out
              </button>
            </div>
          );
        })}
        {absent.map((card) => (
          <button key={card.kind === "end" ? "end" : card.reference} type="button" className="button small" onClick={() => back(card)}>
            Put back {card.kind === "end" ? "the end card" : card.reference}
          </button>
        ))}
      </section>
    </div>
  );
}
