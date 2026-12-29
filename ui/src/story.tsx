import { Fragment } from "react";
import { type Shot, count } from "./api";
import { sceneName } from "./names";
import { End, GoOn, useStudio } from "./parts";
import { parts, pieces } from "./tale";
import { SceneWords, VoiceWords, Words } from "./words";

/** The season to walk through, and one episode of it to read, think about and change. */
export function StoryStep() {
  const { episode, act, busy } = useStudio();
  const { season, story, shots } = episode;
  const settled = episode.steps.find((s) => s.key === "story")?.done ?? false;
  const next = season[season.findIndex((e) => e.name === episode.name) + 1];
  const loose = story.on_screen.filter((o) => !shots.some((s) => s.id === o.shot));
  return (
    <div className="reading">
      <Season />
      <div className="tale">
        <p className="lead">
          Episode {episode.number} of {season.length || episode.number}, {episode.seconds} seconds. Read it as a story
          and change what is wrong. Nothing here costs anything.
        </p>
        <section className="part">
          <header>
            <h2>The story</h2>
            {story.jot && <span>{story.jot}</span>}
          </header>
          {story.hook && (
            <p>
              <strong>Hook:</strong> {story.hook}
            </p>
          )}
          <Words
            words={story.text}
            kind="story"
            edit="Edit the story"
            label="The story"
            shown={<Told text={story.text} />}
          >
            This changes the script. A spoken line is written {"> **MARA:** Couldn't sleep."} The scenes below are
            separate text, and they are what is made, so a new line has to go in its scene too.
          </Words>
          <Apart />
        </section>
        <section className="part">
          <header>
            <h2>Scene by scene</h2>
            <span>{count(shots.length, "scene")}, each made as one clip</span>
          </header>
          <ol className="list">
            {shots.map((shot) => (
              <SceneRead key={shot.id} shot={shot} />
            ))}
          </ol>
        </section>
        <section className="part">
          <h2>How it ends</h2>
          {story.verses.map((v) => (
            <blockquote key={v.reference}>
              “{v.words}” <span className="soft">{v.reference}</span>
            </blockquote>
          ))}
          {story.end_card && <p className="soft">End card: {story.end_card}</p>}
          {loose.map((o) => (
            <p key={o.words}>On screen: {o.words}</p>
          ))}
        </section>
        <section className="part">
          <h2>Anything else</h2>
          <Words
            words={story.script}
            kind="script"
            edit="Edit the whole script"
            label="The whole script"
            shown={
              <p className="soft">
                Add, remove or reorder scenes, or change how long one is, who is in it, the words on screen or the
                verse.
              </p>
            }
          >
            It is checked before it is saved, and refused with the line to look at if it would not work.
          </Words>
        </section>
        <End
          say={
            settled
              ? "This story is settled. It can still be changed."
              : "Press this once the story reads right. It can still be changed after."
          }
        >
          <span className="row">
            {next && (
              <a className="button" href={`#/${next.name}/story`}>
                Read episode {next.number}
              </a>
            )}
            {settled ? (
              <GoOn to="cast" ready />
            ) : (
              <button type="button" className="button main" disabled={busy} onClick={() => void act("settle")}>
                This story is right
              </button>
            )}
          </span>
        </End>
      </div>
    </div>
  );
}

/** Every episode, to pick one or go through them in order. */
function Season() {
  const { episode } = useStudio();
  const { season } = episode;
  if (season.length === 0) return null;
  return (
    <nav className="season" aria-label="Episodes">
      <p className="soft">
        {season.filter((e) => e.settled).length} of {season.length} settled
      </p>
      <ol>
        {season.map((e) => (
          <li key={e.name}>
            <a href={`#/${e.name}/story`} aria-current={e.name === episode.name ? "page" : undefined}>
              <strong>
                {e.number}. {e.title}
                {e.settled && (
                  <span className="tick">
                    {" "}
                    ✓<span className="hidden"> settled</span>
                  </span>
                )}
              </strong>
              {e.hook && <span className="soft">{e.hook}</span>}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

function Told({ text }: { text: string }) {
  return (
    <div className="told">
      {parts(text).map((part, i) => (
        <p key={i} className={part.who ? "speech" : undefined}>
          {part.who && <span>{part.who}</span>}
          {pieces(part.words).map((p, n) => (p.strong ? <em key={n}>{p.words}</em> : <Fragment key={n}>{p.words}</Fragment>))}
        </p>
      ))}
    </div>
  );
}

/** Where the story and its scenes say different things. Only the scenes are made. */
function Apart() {
  const { story } = useStudio().episode;
  if (story.untold.length + story.unwritten.length === 0) return null;
  const list = (say: string, lines: [string, string][]) =>
    lines.length > 0 && (
      <>
        <p>{say}</p>
        <ul>
          {lines.map(([who, line]) => (
            <li key={line}>
              {who}: “{line}”
            </li>
          ))}
        </ul>
      </>
    );
  return (
    <div className="note">
      <strong>The story and the scenes differ</strong>
      {list("In the story, and in no scene in these words, so it would not be heard:", story.untold)}
      {list("In a scene, and not in the story:", story.unwritten)}
    </div>
  );
}

function SceneRead({ shot }: { shot: Shot }) {
  const { cut, story } = useStudio().episode;
  return (
    <li className="item">
      <header>
        <h3>{sceneName(shot.id)}</h3>
        {shot.place.map((p) => (
          <span key={p} className="tag">
            {p}
          </span>
        ))}
        <span className="soft">
          {shot.who.length > 0 && `${shot.who.join(" and ")}. `}
          {shot.seconds} seconds. Sound: {shot.audio}
        </span>
      </header>
      <SceneWords shot={shot} />
      {cut.voiceover
        .filter((v) => v.shot === shot.id)
        .map((v) => (
          <VoiceWords key={v.words} line={v} lead="Voiceover" />
        ))}
      {story.on_screen
        .filter((o) => o.shot === shot.id)
        .map((o) => (
          <p key={o.words} className="said-on">
            On screen: {o.words}
          </p>
        ))}
    </li>
  );
}
