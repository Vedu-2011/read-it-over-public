"use client";
import { useEffect, useRef, useState } from "react";
import { clamp01, prefersReducedMotion } from "@/lib/motion/env";
import { scrubSection } from "@/lib/motion/load";
import { setTone } from "@/lib/motion/tone";
import { holdTone } from "@/lib/motion/useTone";
import { ASKED, CHOICES, ORDER, PAGE_H, PAGE_W, UNIT } from "@/lib/q16-order";
import { evenShift, ONE_WORDS, PIECES, QUESTION_MARKS, sceneAt } from "@/lib/steps-scene";
import shapes from "@/lib/reel-shapes.json";
import reel from "@/lib/reel.json";

/** One sentence a step. The longer story, with every number, is on /how. */
const STEPS = [
  "It reads every mark and its exact spot.",
  "It finds the math: five fractions in Question\u00a016.",
  "It rebuilds each one, or says “Can’t\u00a0tell”.",
  "The words go into the same PDF.",
] as const;
const pc = (v: number, of: number) => `${((v / of) * 100).toFixed(3)}%`;

/** Where each step starts, as a share of the scroll. Step one reads mark by mark and step three does two things, so they last longest. */
const STARTS = [0, 0.24, 0.42, 0.8, 1];
/** Share of step three after which the one it could not read slides in. */
const CANT_ENTERS = 0.45;
/** Without motion, step one has read this many marks. */
const STILL_LIT = 5;
const LAST = STEPS.length - 1;

/** One finished picture of one step, drawn from Question 16's own printed marks and measured from the space it is given.
 *  Nothing in it flies about: only the colour of a mark changes as it is read. `lit` = how many marks have been read so far. */
function StepScene({ step, lit }: { step: number; lit: number }) {
  const root = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ W: 1440, H: 900 });
  useEffect(() => {
    const el = root.current!;
    const ro = new ResizeObserver(() => setSize({ W: el.clientWidth, H: el.clientHeight }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const { W, H } = size;
  const { at, page, words, tag } = sceneAt(step, lit, W, H);
  const mark = ORDER[Math.max(1, Math.min(lit, QUESTION_MARKS)) - 1];
  return (
    <div ref={root} className="hs-scene" data-step={step} aria-hidden="true">
      {step === LAST && <div className="hs-sheet" style={{ width: PAGE_W * page.k, transform: `translate(${page.x.toFixed(1)}px, ${page.y.toFixed(1)}px) rotate(${page.r}deg)` }}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/q16/page9.webp" alt="" width={2448} height={3168} loading="lazy" decoding="async" />
      </div>}
      <svg className="hs-marks" width={W} height={H}>
        {PIECES.map((p, i) => (
          <g key={p.id} className={p.group >= 0 ? "is-math" : ""} style={{ transform: at[i] }}>
            <g transform={`scale(${1 / UNIT})`}>
              {p.marks.map((m) => (
                <path key={m.id} d={m.d} fillRule="evenodd" className={ORDER.indexOf(m) < lit ? "is-read" : ""}
                  transform={p.bar && (step === 1 || step === 2) ? `translate(0 ${evenShift(m, p.bar) * UNIT})` : undefined} />
              ))}
              {p.bar && <rect x={p.bar[0] * UNIT} y={p.bar[1] * UNIT} width={(p.bar[2] - p.bar[0]) * UNIT} height={(p.bar[3] - p.bar[1]) * UNIT} className={lit >= QUESTION_MARKS ? "is-read" : ""} />}
            </g>
          </g>
        ))}
      </svg>
      {step === LAST && <div className="hs-sheet hs-tags" style={{ width: PAGE_W * page.k, transform: `translate(${page.x.toFixed(1)}px, ${page.y.toFixed(1)}px) rotate(${page.r}deg)` }}>
        <span className="hs-word is-under" style={{ left: pc(ASKED.x, PAGE_W), top: pc(ASKED.y, PAGE_H) }}>{ASKED.words}</span>
        {CHOICES.map((c) => (
          <span key={c.words} className="hs-word" style={{ left: pc(c.x, PAGE_W), top: pc(c.y, PAGE_H) }}>{c.words}</span>
        ))}
      </div>}
      {step === 0 && <span className="hs-at tnum" style={{ transform: `translate(${tag.x.toFixed(1)}px, ${tag.y.toFixed(1)}px)` }}>
        x {Math.round(mark.box[0])}, y {Math.round(mark.box[1])}
      </span>}
      {step === 2 && <p className="hs-one-words" style={{ left: words.x, top: words.y, fontSize: words.size }}>{ONE_WORDS}</p>}
    </div>
  );
}

const CANT = shapes["cant-tell"];
/** A real line it would not read on its own: New York left a blank in it, and the blank is not part of any math it knows. */
function CantTell() {
  const [x0, y0, x1, y1] = CANT.box;
  return (
    <figure className="hs-cant">
      <svg viewBox={`${x0} ${y0} ${x1 - x0} ${y1 - y0}`} aria-hidden="true">
        {CANT.marks.map((m) => <path key={m.i} d={m.d} fillRule="evenodd" />)}
        <path d={CANT.rest} fillRule="evenodd" />
        <path d={CANT.ask} fillRule="evenodd" className="is-asked" />
      </svg>
      <figcaption>
        <strong>Can&rsquo;t tell</strong>
        There&rsquo;s a blank here with a question mark on it, and I&rsquo;m not sure how to read it. So I ask you instead of guessing.
        <span className="hs-cant-src">{reel.cant.label}</span>
      </figcaption>
    </figure>
  );
}

/** Scroll four: how it works. Four finished screens; the next one wipes up over the last, so no moment shows a half-built one.
 *  With reduced motion the same four stand under each other. */
export function HowSteps() {
  const root = useRef<HTMLElement>(null);
  const [step, setStep] = useState(0);
  const [lit, setLit] = useState(STILL_LIT);
  const [cant, setCant] = useState(false);

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    if (prefersReducedMotion()) {
      const letGo = [...el.querySelectorAll(".hs-view")].map((li, i) => holdTone(li, i === LAST ? "cobalt" : "flat"));
      return () => letGo.forEach((f) => f());
    }
    const owner = {};
    const unscrub = scrubSection(el, 0.3, (p) => {
      const s = Math.max(0, Math.min(LAST, STARTS.findLastIndex((from) => p >= from)));
      const q = (p - STARTS[s]) / (STARTS[s + 1] - STARTS[s]);
      setStep(s);
      setLit(s > 0 ? ORDER.length : Math.max(1, Math.round(clamp01(q * 1.3) * QUESTION_MARKS)));
      setCant(s > 2 || (s === 2 && q > CANT_ENTERS));
      setTone(owner, p <= 0 || p > 0.9999 ? null : s === LAST ? "cobalt" : "flat");
    });
    return () => { unscrub(); setTone(owner, null); };
  }, []);

  return (
    <section ref={root} className="hs" aria-labelledby="hs-title">
      <h2 id="hs-title" className="sr-only">How it works</h2>
      <ol className="hs-pin" data-step={step} data-cant={cant}>
        {STEPS.map((s, i) => (
          <li key={s} className="hs-view" data-step={i} data-on={i <= step}>
            <h3>{s}</h3>
            <StepScene step={i} lit={i ? ORDER.length : lit} />
            {i === 2 && <CantTell />}
            {i === LAST && <p className="hs-note">The page itself looks the same. I drew the blue words here so you can see what was added.</p>}
          </li>
        ))}
      </ol>
    </section>
  );
}
