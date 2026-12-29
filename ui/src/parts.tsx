import { createContext, type ReactNode, useContext, useEffect, useId, useRef, useState } from "react";
import { dollars, type Episode, type Gate, type StepKey } from "./api";

/** What every step needs: the episode, whether something is running, and how to do things. */
export interface Studio {
  episode: Episode;
  busy: boolean;
  /** The cut is being made or added to, so what it is made from cannot change. */
  cutting: boolean;
  /** Post to this episode and show the result. True if it worked. */
  act: (action: string, body?: unknown) => Promise<boolean>;
  upload: (name: string, file: File) => Promise<boolean>;
  /** Read the episode again, after something changed it another way. */
  refresh: () => Promise<void>;
  /** What is being made for this episode, if anything. */
  doing: string | null;
}

export const StudioContext = createContext<Studio | null>(null);

export function useStudio(): Studio {
  const studio = useContext(StudioContext);
  if (!studio) throw new Error("outside the studio");
  return studio;
}

/** A button that costs money says how much, and asks once more before a large amount. */
export function Pay(props: {
  children: ReactNode;
  price: number;
  gate: Gate;
  action: string;
  body?: unknown;
  main?: boolean;
  blocked?: string | null;
  /** What has to work before it is paid for. */
  first?: () => Promise<boolean>;
}) {
  const { episode, busy, act } = useStudio();
  const { price, gate } = props;
  const left = (gate.limit ?? 0) - gate.spent;
  const why = episode.media_off
    ? "media-services is not connected"
    : gate.state !== "approved"
      ? "Approve a budget first"
      : props.blocked
        ? props.blocked
        : price > left + 1e-9
          ? `Only ${dollars(Math.max(0, left))} is left of the limit`
          : null;
  const go = async () => {
    if (price >= 2 && !window.confirm(`This will spend about ${dollars(price)}. Go ahead?`)) return;
    if (!props.first || (await props.first())) await act(props.action, props.body);
  };
  return (
    <span className="pay">
      <button
        type="button"
        className={props.main ? "button main" : "button"}
        disabled={busy || why !== null}
        onClick={() => void go()}
      >
        {props.children}
        {episode.media_off ? null : <span className="price">{dollars(price)}</span>}
      </button>
      {why && <span className="why">{why}</span>}
    </span>
  );
}

/** The end of a step: its one main button, and why it cannot be pressed yet. */
export function End({ say, children }: { say: ReactNode; children: ReactNode }) {
  return (
    <div className="end" id="end">
      <p>{say}</p>
      {children}
    </div>
  );
}

/** On to the next step, once this one is done. */
export function GoOn({ to, ready }: { to: StepKey; ready: boolean }) {
  const { episode } = useStudio();
  const label = episode.steps.find((s) => s.key === to)?.label;
  return (
    <button
      type="button"
      className="button main"
      disabled={!ready}
      onClick={() => (location.hash = `#/${episode.name}/${to}`)}
    >
      Go on to {label}
    </button>
  );
}

/** One thing at a time: what is left to choose, with the first of it open. */
export function Turns(props: { ids: string[]; open: string; names?: (id: string) => string; onOpen: (id: string) => void }) {
  if (props.ids.length < 2) return null;
  return (
    <ol className="turns" aria-label="Still to choose">
      {props.ids.map((id) => (
        <li key={id}>
          <button type="button" className="button small" aria-pressed={id === props.open} onClick={() => props.onOpen(id)}>
            {props.names?.(id) ?? id}
          </button>
        </li>
      ))}
    </ol>
  );
}

/** One of the approvals that allow spending. */
export function BudgetGate(props: { which: "refs" | "plan"; covers: string; children: ReactNode }) {
  const { episode, busy, act } = useStudio();
  const gate = episode.gates[props.which];
  const [typed, setTyped] = useState<string | null>(null);
  const [changing, setChanging] = useState(false);
  const field = useId();
  const value = typed ?? String(gate.limit ?? gate.suggested ?? "");
  const limit = Number(value);
  const usable = Number.isFinite(limit) && limit > 0;
  const approved = gate.state === "approved";

  const approve = async () => {
    if (await act("approve", { gate: props.which, limit, files: gate.files })) {
      setChanging(false);
      setTyped(null);
    }
  };

  if (approved && !changing) {
    const part = gate.limit ? Math.min(1, gate.spent / gate.limit) : 0;
    return (
      <section className="gate approved" id="budget">
        <div className="meter" aria-hidden="true">
          <span style={{ width: `${part * 100}%` }} />
        </div>
        <p>
          <strong>{dollars(gate.spent)}</strong> spent of the {dollars(gate.limit ?? 0)} you approved
        </p>
        <button type="button" className="link" onClick={() => setChanging(true)}>
          Change the limit
        </button>
      </section>
    );
  }
  return (
    <section className="gate" id="budget">
      <h2>{approved ? "Change the limit" : "Your approval is needed"}</h2>
      {gate.state === "withdrawn" && (
        <p className="warn">
          {gate.changed.join(" and ")} changed after you approved, so nothing more is spent until you
          approve again.
        </p>
      )}
      {props.children}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void approve();
        }}
      >
        <label htmlFor={field}>Spend up to</label>
        <span className="money">
          <span aria-hidden="true">$</span>
          <input
            id={field}
            inputMode="decimal"
            value={value}
            onChange={(e) => setTyped(e.target.value)}
          />
        </span>
        <button type="submit" className="button main" disabled={busy || !usable}>
          Approve{usable ? ` up to ${dollars(limit)}` : ""}
        </button>
        {approved && (
          <button type="button" className="link" onClick={() => setChanging(false)}>
            Keep it as it is
          </button>
        )}
      </form>
      <p className="soft">
        A total, counting the {dollars(gate.spent)} already spent. Rendering stops when it is reached.{" "}
        {props.covers}
      </p>
    </section>
  );
}

/** Pictures large enough to judge, one at a time. */
export function Viewer(props: {
  title: string;
  takes: { number: number; url: string }[];
  open: number;
  chosen: number | null;
  held: boolean;
  /** A picture to compare each with. */
  beside: { url: string; label: string } | null;
  onMove: (index: number) => void;
  onUse: (number: number) => void;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { takes, open, onMove } = props;
  const take = takes[open];
  useEffect(() => dialog.current?.showModal(), []);
  if (!take) return null;
  const step = (by: number) => onMove((open + by + takes.length) % takes.length);
  return (
    <dialog
      ref={dialog}
      className="viewer"
      onClose={props.onClose}
      onClick={(e) => e.target === dialog.current && dialog.current?.close()}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") step(-1);
        if (e.key === "ArrowRight") step(1);
      }}
      aria-label={`${props.title}, take ${take.number}`}
    >
      <div className={props.beside ? "pair" : undefined}>
        {props.beside && <img src={props.beside.url} alt={`${props.beside.label}, as chosen`} />}
        <img src={take.url} alt={`${props.title}, take ${take.number}`} />
      </div>
      <footer>
        <button type="button" className="button" onClick={() => step(-1)}>
          Previous
        </button>
        <span>
          {props.beside && "Left: the one you chose. Right: "}
          {props.title}, take {take.number}
        </span>
        <button type="button" className="button" onClick={() => step(1)}>
          Next
        </button>
        <button
          type="button"
          className="button main"
          disabled={props.held || take.number === props.chosen}
          onClick={() => {
            props.onUse(take.number);
            dialog.current?.close();
          }}
        >
          {take.number === props.chosen ? "In use" : "Use this one"}
        </button>
        <button type="button" className="link" onClick={() => dialog.current?.close()}>
          Close
        </button>
      </footer>
    </dialog>
  );
}

export function UseTake(props: {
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

export function Sent({ text }: { text: string }) {
  return (
    <details>
      <summary>Exactly what is sent</summary>
      <pre>{text}</pre>
    </details>
  );
}
