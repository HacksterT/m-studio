import { createContext, type ReactNode, useContext, useEffect, useId, useRef, useState } from "react";
import { dollars, type Episode, type Gate } from "./api";

/** What every step needs: the episode, whether something is running, and how to do things. */
export interface Studio {
  episode: Episode;
  busy: boolean;
  /** The cut is being made, so what it is made from cannot change. */
  cutting: boolean;
  /** Post to this episode and show the result. True if it worked. */
  act: (action: string, body?: unknown) => Promise<boolean>;
  upload: (name: string, file: File) => Promise<boolean>;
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
  const go = () => {
    if (price >= 2 && !window.confirm(`This will spend about ${dollars(price)}. Go ahead?`)) return;
    void act(props.action, props.body);
  };
  return (
    <span className="pay">
      <button
        type="button"
        className={props.main ? "button main" : "button"}
        disabled={busy || why !== null}
        onClick={go}
      >
        {props.children}
        {episode.media_off ? null : <span className="price">{dollars(price)}</span>}
      </button>
      {why && <span className="why">{why}</span>}
    </span>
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
      <section className="gate approved">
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
    <section className="gate">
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
      <img src={take.url} alt={`${props.title}, take ${take.number}`} />
      <footer>
        <button type="button" className="button" onClick={() => step(-1)}>
          Previous
        </button>
        <span>
          {props.title}, take {take.number}
        </span>
        <button type="button" className="button" onClick={() => step(1)}>
          Next
        </button>
        <button
          type="button"
          className="button main"
          disabled={take.number === props.chosen}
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
