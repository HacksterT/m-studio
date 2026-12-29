import { type ReactNode, useId, useState } from "react";
import { dollars, type Shot, type Suggestion, type VoiceLine } from "./api";
import { sceneName } from "./names";
import { Pay, useStudio } from "./parts";

/** What happens in a scene, to be read, edited, or replaced by what was suggested. */
export function SceneWords({ shot }: { shot: Shot }) {
  return (
    <>
      <Words
        name={shot.id}
        words={shot.words}
        kind="shot"
        edit="Edit the prompt"
        label={`What happens in ${sceneName(shot.id)}`}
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

/** A line of voiceover, to be read or edited. */
export function VoiceWords({ line, lead }: { line: VoiceLine; lead?: string }) {
  return (
    <Words
      name={line.shot}
      id={line.file}
      words={line.words}
      kind="voiceover"
      edit="Edit the line"
      label={`Voiceover on ${sceneName(line.shot)}`}
      shown={
        <p>
          {lead && `${lead}: `}“{line.words}”
        </p>
      }
    >
      This changes the script. Tags direct the voice and are never captioned: [pause], [long-pause], [breath]
      or [sigh] at a point, and {"<soft>, <whisper> or <slow>"} around words, as in{" "}
      {"<soft>come home</soft>"}. The Narrate page in media-services has them all.
    </Words>
  );
}

/** A line of voiceover where the cut is made: its words, and reading it again. */
export function ReadLine({ line, lead, children }: { line: VoiceLine; lead?: string; children?: ReactNode }) {
  const gate = useStudio().episode.gates.plan;
  return (
    <>
      <VoiceWords line={line} lead={lead} />
      {children}
      {line.old && <p className="warn">Its words or voice have changed since it was read.</p>}
      {line.url && (
        <Pay price={line.price} gate={gate} action="voiceover" body={{ again: [line.file] }}>
          Read it again
        </Pay>
      )}
    </>
  );
}

/** A wording someone proposes. It changes nothing until one of its buttons is pressed. */
export function Suggested(props: { name: string; kind: "shot" | "still"; suggestion: Suggestion; children: ReactNode }) {
  const { act, busy } = useStudio();
  const { name, kind, suggestion } = props;
  return (
    <section className="suggested" aria-label={`Suggested for ${sceneName(name)}`}>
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

interface Draft {
  /** The words it was opened on, so a change made elsewhere since is not written over. */
  was: string;
  text: string;
}
/** What was typed and not saved, so that looking at another step or episode does not lose it. */
const drafts = new Map<string, Draft>();
const ROWS = { shot: 5, voiceover: 3, story: 18, script: 30 };

/** A part of the script, or all of it, that can be edited where it is read. */
export function Words(props: {
  name?: string;
  /** What tells its draft from another of the same name. */
  id?: string;
  words: string;
  kind: keyof typeof ROWS;
  edit: string;
  label: string;
  /** How it looks when it is only read. */
  shown?: ReactNode;
  suggestion?: Suggestion | null;
  children: ReactNode;
}) {
  const { name = "", words, kind, suggestion } = props;
  const { episode, act, busy } = useStudio();
  const key = `${episode.name} ${kind} ${props.id ?? name}`;
  const [draft, keepDraft] = useState<Draft | null>(drafts.get(key) ?? null);
  const setDraft = (to: Draft | null) => {
    if (to) drafts.set(key, to);
    else drafts.delete(key);
    keepDraft(to);
  };
  const field = useId();
  const gate = episode.gates.plan;
  const keeps = gate.state === "approved";
  const save = (was: string, to: string) => act("words", { name, was, words: to, keep: keeps, kind });
  const kept = keeps ? `, and keep the ${dollars(gate.limit ?? 0)} limit` : "";
  if (draft === null) {
    return (
      <div className="words">
        {props.shown ?? <p>{words}</p>}
        <button type="button" className="button small" disabled={busy} onClick={() => setDraft({ was: words, text: words })}>
          {props.edit}
        </button>
        {suggestion && (
          <Suggested name={name} kind="shot" suggestion={suggestion}>
            <button type="button" className="button" disabled={busy} onClick={() => void save(words, suggestion.words)}>
              Use it{kept}
            </button>
            <button
              type="button"
              className="button"
              disabled={busy}
              onClick={() => setDraft({ was: words, text: suggestion.words })}
            >
              Edit it first
            </button>
          </Suggested>
        )}
      </div>
    );
  }
  const same = draft.text.trim() === draft.was.trim();
  return (
    <form
      className="words"
      onSubmit={async (e) => {
        e.preventDefault();
        if (await save(draft.was, draft.text)) setDraft(null);
      }}
    >
      <label htmlFor={field}>{props.label}</label>
      <textarea
        id={field}
        rows={ROWS[kind]}
        value={draft.text}
        autoFocus
        onChange={(e) => setDraft({ ...draft, text: e.target.value })}
      />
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
