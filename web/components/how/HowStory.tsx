"use client";
import { type CSSProperties, useEffect, useRef, useState } from "react";
import { BAR, BEATS, type Beat, MARKS, S, VIEW, WORD_AT, WORD_MARKS, copiedText, gaps, lowestInExpr, problems, storedMarks, wordX } from "@/lib/how-stage";
import { setTone, type Tone } from "@/lib/motion/tone";
import { More } from "./More";

/* One real expression, read the way the engine reads it. Every mark, number and word on this stage comes from
   web/data/how-story.json, which web/scripts/how-story.py writes by running the engine on the real file. */

const TONES: Record<Beat, Tone> = { 0: "night", 1: "flat", 2: "flat", 3: "flat", 4: "cobalt" };
const STAGGER_MS = 45;
const two = (p: number | null) => (p == null ? "–" : p.toFixed(2));
const [fixedFrom, fixedTo] = [S.fixed.mcids[0], S.fixed.mcids[S.fixed.mcids.length - 1]];
const at = (wide: string, phone: string, delay = 0) => ({ "--at": wide, "--at-phone": phone, transitionDelay: `${delay}ms` }) as CSSProperties;

function Stage({ beat }: { beat: Beat }) {
  return (
    <div className={`story-stage beat-${beat}`} aria-hidden="true">
      <svg viewBox={`0 0 ${VIEW.w} ${VIEW.h}`} className="ss-svg">
        <g className="ss-all">
          {MARKS.map((m, k) => {
            const spot = beat < 2 ? [m.row, m.rowPhone] : beat === 3 ? [m.swapped, m.swappedPhone] : [m.home, m.homePhone];
            return <path key={m.i} d={m.d} className={`ss-m${m.frac ? " is-frac" : ""}`} style={at(spot[0], spot[1], k * STAGGER_MS)} />;
          })}
          <g style={at(BAR.home, BAR.homePhone)} className="ss-m is-frac"><path d={BAR.d} className="ss-bar" /></g>
          {MARKS.map((m, k) => (
            <g key={m.i} style={at(m.scoreAt, m.scoreAtPhone)} className="ss-m">
              <text className="ss-score" textAnchor="middle" style={{ transitionDelay: `${k * STAGGER_MS}ms` }}>{m.score}</text>
            </g>
          ))}
        </g>
        <g className="ss-word">
          <g className="ss-m" style={at(WORD_AT.wide, WORD_AT.phone)}>
            {WORD_MARKS.map((m) => <path key={m.i} d={m.d} className={m.i === wordX.i ? "is-x" : undefined} />)}
          </g>
        </g>
      </svg>
      <div className="story-foot">
        {beat === 0 && <p>Copied out by PDFium: <b className="story-q">{copiedText}</b></p>}
        {beat === 2 && <p className="story-say">{S.expr.speech}</p>}
        {beat === 3 && (
          <ul className="story-why">
            {gaps.map((g) => <li key={g.part}>{g.part}: gap <b className="tnum">{g.gap}</b></li>)}
          </ul>
        )}
        {beat === 4 && <p className="story-tag"><span>Formula</span> {S.fixed.alt}</p>}
      </div>
    </div>
  );
}

/** Each beat on screen is 25 words or fewer, counting the line under the marks. The rest is under More detail. */
const STEPS: { title: string; line: React.ReactNode; more: React.ReactNode }[] = [
  {
    title: "The file stores marks, not math.",
    line: "This is the order it keeps them in. The fraction’s 9 and 5 come last.",
    more: (
      <>
        <p>
          This is choice A of Question 20. The file keeps it as {MARKS.length} loose marks in the order they were drawn:{" "}
          <b className="story-q">{storedMarks}</b>. The fraction&rsquo;s 9 and 5 come last.
        </p>
        <p>
          Copy it out with PDFium, the PDF engine inside Chrome, and you get <b className="story-q">{copiedText}</b>. The y and the x come
          out as nothing at all (more on that below).
        </p>
        <p>{S.source}. Everything here is the engine&rsquo;s own output on that page.</p>
      </>
    ),
  },
  {
    title: "A small finder scores every mark.",
    line: <>{S.finderCut} or more counts as math. The x in &ldquo;x{"\u2011"}intercept&rdquo; scores {two(wordX.score)}, so it stays a word.</>,
    more: (
      <p>
        A small trained network gives each mark a score from 0 to 1 for how likely it is to be math. It sees only characters, their places and
        sizes, never tags or font names. All {MARKS.length} marks in choice A score {two(lowestInExpr)} or more. The x in &ldquo;x-intercept&rdquo;
        scores {two(wordX.score)}, so it stays part of a word. Anything scoring {S.finderCut} or more counts as math. The points (9, 0) and
        (0, −5) in the question light up too, except the bracket that closes (9, 0).
      </p>
    ),
  },
  {
    title: "Rules join them by where they sit.",
    line: "9 above a short bar, 5 below it: a fraction.",
    more: (
      <p>
        The 9 sits right above a short bar and the 5 right below it, so the rules make them a fraction. Then each piece is read left to right
        by its place on the page, not by the order it was stored. That gives &ldquo;{S.expr.speech}&rdquo;.
      </p>
    ),
  },
  {
    title: "The checker refuses a wrong one.",
    line: <>I swapped the 9 and the 5. It says &ldquo;Can&rsquo;t{"\u00a0"}tell&rdquo;.</>,
    more: (
      <>
        <p>
          To test it, I swapped the top and bottom of the fraction, which would read &ldquo;{S.check.wrong.speech}&rdquo;. The checker works
          out where each piece should sit and measures where the marks really are. It found:
        </p>
        <ul>
          {problems.map((p) => <li key={p}>{p}</li>)}
        </ul>
        <p>So it answers &ldquo;Can&rsquo;t tell&rdquo; and asks a person, instead of reading a wrong fraction out loud. The real tree passes every check.</p>
      </>
    ),
  },
  {
    title: "The words go into the same PDF.",
    line: "A Formula tag holds them. The page looks the same.",
    more: (
      <p>
        The fixed file gets a Formula tag around these marks (marked content {fixedFrom} to {fixedTo}) holding the words &ldquo;{S.fixed.alt}&rdquo;.
        The page looks exactly the same. This page has {S.fixed.formulasOnPage} of these tags; the whole test has {S.fixed.formulasInFile}.
      </p>
    ),
  },
];

/** A beat starts when its top passes this share of the screen height. */
const START_LINE = 0.55;
/** The marks and the line under them end this far down the screen. */
const STAGE_SHARE = 0.69;

/** The scroll story: the marks fill the screen and stay, while five short beats pass under them. */
export function HowStory() {
  const [beat, setBeat] = useState<Beat>(0);
  const root = useRef<HTMLDivElement>(null);
  const steps = useRef<(HTMLLIElement | null)[]>([]);

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    el.dataset.live = "yes";
    const owner = {};
    let frame = 0;
    const update = () => {
      frame = 0;
      const line = window.innerHeight * START_LINE;
      let next: Beat = 0;
      steps.current.forEach((li, b) => { if (li && li.getBoundingClientRect().top <= line) next = b as Beat; });
      setBeat(next);
      // More detail makes the text taller: the picture shrinks into the room that is left, so it is never cut off
      const text = steps.current[next]?.querySelector<HTMLElement>(".story-text");
      const open = !!text?.querySelector("details[open]");
      const room = open && text ? (window.innerHeight - text.offsetHeight) / (window.innerHeight * STAGE_SHARE) : 1;
      el.style.setProperty("--fit", String(Math.max(0.3, Math.min(1, room))));
      const r = el.getBoundingClientRect();
      const covers = r.top < window.innerHeight * 0.5 && r.bottom > window.innerHeight * 0.5;
      setTone(owner, covers ? TONES[next] : null);
    };
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    const grown = new ResizeObserver(onScroll);
    for (const li of steps.current) if (li?.firstElementChild) grown.observe(li.firstElementChild);
    return () => {
      grown.disconnect();
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) cancelAnimationFrame(frame);
      setTone(owner, null);
    };
  }, []);

  return (
    <div className="story" data-beat-now={beat} ref={root}>
      <Stage beat={beat} />
      <ol className="story-steps">
        {BEATS.map((b) => (
          <li key={b} ref={(el) => { steps.current[b] = el; }} data-beat={b} className={`story-step${beat === b ? " is-on" : ""}`}>
            <div className="story-text">
              <h3>{STEPS[b].title}</h3>
              <div className="story-line">
                <p>{STEPS[b].line}</p>
                <More about={STEPS[b].title}>{STEPS[b].more}</More>
              </div>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
