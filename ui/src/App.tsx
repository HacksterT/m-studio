import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { type Episode, get, type Job, type Link, post, put, type Series, type StepKey } from "./api";
import { named } from "./names";
import { nextFor } from "./next";
import { StudioContext } from "./parts";
import { Scenes } from "./scenes";
import { Cast, CutStep, PlanStep, Release } from "./steps";
import { StoryStep } from "./story";

const STEP: Record<StepKey, () => ReactNode> = {
  story: StoryStep,
  cast: Cast,
  plan: PlanStep,
  scenes: Scenes,
  cut: CutStep,
  release: Release,
};

/** The address holds where you are, as #/sample/s01e01/cast, so a reload keeps it. */
function useRoute() {
  const read = () => {
    const [series, episode, step] = location.hash.replace(/^#\//, "").split("/");
    return { name: series && episode ? `${series}/${episode}` : null, step: (step || null) as StepKey | null };
  };
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const change = () => setRoute(read());
    addEventListener("hashchange", change);
    return () => removeEventListener("hashchange", change);
  }, []);
  return route;
}

export function App() {
  const route = useRoute();
  const [series, setSeries] = useState<Series[] | null>(null);
  const [episode, setEpisode] = useState<Episode | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [link, setLink] = useState<Link | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const name = route.name;
  const latest = useRef(name);
  latest.current = name;
  const asked = useRef(0);

  const fail = (e: unknown) => setProblem(e instanceof Error ? e.message : String(e));

  const load = useCallback(async () => {
    if (!name) return;
    const mine = ++asked.current;
    try {
      const found = await get<Episode>(`/api/episode/${name}`);
      if (latest.current === name && mine === asked.current) setEpisode(found); // not one a later read replaced
    } catch (e) {
      if (latest.current === name) setEpisode(null);
      fail(e);
    }
  }, [name]);

  // A job's end is shown after what it made, so no button comes back on for work already done.
  const follow = useCallback(async () => {
    const found = await get<Job | null>("/api/job");
    if (!found?.running) await load();
    setJob(found);
  }, [load]);

  const check = useCallback(async () => {
    try {
      setLink(await get<Link>("/api/media"));
    } catch {
      setLink({ up: false, url: "", why: "The studio itself is not answering" });
    }
  }, []);

  // A title can be changed in the story.
  const title = episode?.title;
  useEffect(() => {
    if (title) get<Series[]>("/api/series").then(setSeries).catch(fail);
  }, [title]);

  // The first series that is not the sample opens first.
  useEffect(() => {
    get<Series[]>("/api/series")
      .then((found) => {
        setSeries(found);
        const real = found.filter((s) => s.episodes.length > 0);
        const first = (real.find((s) => s.name !== "sample") ?? real[0])?.episodes[0];
        if (!location.hash && first) location.hash = `#/${first.name}`;
      })
      .catch(fail);
    get<Job | null>("/api/job").then(setJob).catch(fail);
  }, []);

  useEffect(() => {
    setEpisode(null);
    setProblem(null);
    void load();
  }, [load]);

  useEffect(() => {
    void check();
    const timer = setInterval(check, 15_000);
    const back = () => {
      void check();
      void load();
    };
    addEventListener("focus", back);
    return () => {
      clearInterval(timer);
      removeEventListener("focus", back);
    };
  }, [check, load]);

  // Prices come with the connection, so the episode is read again when it returns or goes.
  const up = link?.up;
  useEffect(() => {
    if (up !== undefined) void load();
  }, [up, load]);

  const busy = job?.running ?? false;
  const said = job?.lines.length ?? 0;
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(() => follow().catch(fail), 1500);
    return () => clearInterval(timer);
  }, [busy, follow]);
  useEffect(() => {
    void load(); // each line may be a new picture, and the end always changes something
  }, [busy, said, load]);

  const studio = useMemo(() => {
    if (!episode) return null;
    const doing = async (work: () => Promise<unknown>) => {
      setProblem(null);
      let worked = true;
      try {
        await work();
      } catch (e) {
        fail(e);
        worked = false;
      }
      await follow().catch(fail);
      return worked;
    };
    return {
      episode,
      busy,
      doing: busy && job?.episode === episode.name ? job.kind : null,
      refresh: load,
      cutting: busy && (job?.kind === "cut" || job?.kind === "line"),
      act: (action: string, body?: unknown) =>
        doing(() => post(`/api/episode/${episode.name}/${action}`, body)),
      upload: (what: string, file: File) => {
        const suffix = file.name.slice(file.name.lastIndexOf("."));
        return doing(() =>
          put(`/api/series/${episode.series}/music/${what}?suffix=${encodeURIComponent(suffix)}`, file),
        );
      },
    };
  }, [episode, busy, job?.kind, job?.episode, load, follow]);

  const here = route.step && route.step in STEP ? route.step : episode?.steps.find((s) => s.now)?.key;
  const Step = here && STEP[here];
  // Kept in the address, or the page would leave a step the moment it is done.
  useEffect(() => {
    if (!route.step && here && episode?.name === name) location.replace(`#/${name}/${here}`);
  }, [route.step, here, episode?.name, name]);
  useEffect(() => {
    scrollTo(0, 0);
  }, [name, here]);
  const current = series?.find((s) => name?.startsWith(`${s.name}/`));

  return (
    <>
      <header className="top">
        <span className="brand">m-studio</span>
        <label>
          <span>Series</span>
          <select
            value={current?.name ?? ""}
            onChange={(e) => {
              const first = series?.find((s) => s.name === e.target.value)?.episodes[0];
              if (first) location.hash = `#/${first.name}`;
            }}
          >
            {series?.map((s) => (
              <option key={s.name} value={s.name} disabled={s.episodes.length === 0}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>Episode</span>
          <select value={name ?? ""} onChange={(e) => (location.hash = `#/${e.target.value}${here === "story" ? "/story" : ""}`)}>
            {current?.episodes.map((e, i) => (
              <option key={e.name} value={e.name}>
                {i + 1}. {e.title}
              </option>
            ))}
          </select>
        </label>
        <Connection link={link} onCheck={check} />
      </header>
      {episode && here && <Guide episode={episode} here={here} job={job} />}

      <main>
        {series?.filter((s) => s.problem).map((s) => (
          <p key={s.name} className="warn">
            {s.name} cannot be opened. {s.problem}
          </p>
        ))}
        {episode && (
          <>
            <h1>
              {episode.number}. {episode.title}
            </h1>
            <nav aria-label="Steps">
              <ol className="steps">
                {episode.steps.map((s, i) => (
                  <li key={s.key} className={s.done ? "done" : s.now ? "now" : "later"}>
                    <a href={`#/${episode.name}/${s.key}`} aria-current={s.key === here ? "step" : undefined}>
                      <span className="mark" aria-hidden="true">
                        {s.done ? "✓" : i + 1}
                      </span>
                      {s.label}
                      {s.done && <span className="hidden">, done</span>}
                    </a>
                  </li>
                ))}
              </ol>
            </nav>
          </>
        )}
        {problem && (
          <div className="problem" role="alert">
            <p>{named(problem)}</p>
            <button type="button" className="link" onClick={() => setProblem(null)}>
              Dismiss
            </button>
          </div>
        )}
        {link && !link.up && (
          <p className="note">
            media-services is not connected, so nothing new can be made or priced. Everything else works.
            Start it with its own button, and this page will find it.
          </p>
        )}
        {studio && Step && (
          <StudioContext value={studio}>
            <Step key={`${studio.episode.name}${here}`} />
          </StudioContext>
        )}
        {!episode && !problem && <p className="soft">Opening…</p>}
      </main>
      {job && <JobBar job={job} onClose={() => setJob(null)} />}
    </>
  );
}

/** The one thing to do now. It stays in sight on every step. */
function Guide({ episode, here, job }: { episode: Episode; here: StepKey; job: Job | null }) {
  const { say, at, go } = nextFor(episode, here, job);
  return (
    <div className="guide">
      <strong>Next</strong>
      <p role="status">{say}</p>
      {at && (
        <button
          type="button"
          className="button small"
          onClick={() => document.getElementById(at)?.scrollIntoView({ behavior: "smooth", block: at === "end" ? "center" : "start" })}
        >
          Show me
        </button>
      )}
      {go && (
        <a className="button small" href={`#/${episode.name}/${go}`}>
          Go there
        </a>
      )}
    </div>
  );
}

function Connection({ link, onCheck }: { link: Link | null; onCheck: () => Promise<void> }) {
  const [checking, setChecking] = useState(false);
  const state = checking || !link ? "checking" : link.up ? "up" : "down";
  const words = { checking: "checking", up: "connected", down: "not connected" }[state];
  return (
    <button
      type="button"
      className={`connection ${state}`}
      title={link?.why ?? `${link?.url ?? ""} Press to check again`}
      onClick={async () => {
        setChecking(true);
        await onCheck();
        setChecking(false);
      }}
    >
      <span className="dot" aria-hidden="true" />
      <span role="status">media-services {words}</span>
    </button>
  );
}

function JobBar({ job, onClose }: { job: Job; onClose: () => void }) {
  // The commands end by naming the next command. Here that is a button.
  const lines = job.lines.filter((line) => line.trim() && !/ with: mstudio /.test(line));
  const last = lines.at(-1);
  const state = job.running ? "running" : job.error ? "failed" : "finished";
  return (
    <aside className={`job ${state}`} aria-label="Work in progress">
      <details open={state === "failed" || undefined}>
        <summary>
          <strong>
            {named(job.title)}
            {state === "running" ? "…" : state === "failed" ? ": stopped" : ": finished"}
          </strong>
          <span role="status">{named(job.error ?? last ?? (job.running ? "Starting" : ""))}</span>
        </summary>
        <pre>{named([...lines, ...(job.error ? [job.error] : [])].join("\n"))}</pre>
      </details>
      {!job.running && (
        <button type="button" className="link" onClick={onClose}>
          Close
        </button>
      )}
    </aside>
  );
}
