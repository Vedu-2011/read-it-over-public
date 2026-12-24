"use client";
import { useEffect, useRef, useState } from "react";
import { clamp01, prefersReducedMotion } from "@/lib/motion/env";
import { scrubSection } from "@/lib/motion/load";
import { setTone } from "@/lib/motion/tone";
import { useTone } from "@/lib/motion/useTone";
import { CHOICES, ORDER, PAGE_H, PAGE_W, UNIT } from "@/lib/q16-order";
import { ONE_WORDS, PIECES, QUESTION_MARKS, sceneAt } from "@/lib/steps-scene";
import shapes from "@/lib/reel-shapes.json";
import reel from "@/lib/reel.json";

/** One sentence a step. The longer story, with every number, is on /how. */
const STEPS = [
  "It reads every mark and its exact spot.",
  "It finds the math. Here: five fractions.",
  "It rebuilds each one, or says “Can’t\u00a0tell”.",
  "The words go into the same PDF.",
] as const;
const pc = (v: number, of: number) => `${((v / of) * 100).toFixed(3)}%`;

/** Where each step starts, as a share of the scroll. Step three does two things, so it stays longest. */
const STARTS = [0, 0.19, 0.43, 0.79, 1];
/** Share of step three after which the one it could not read slides in. */
const CANT_ENTERS = 0.4;
/** The still picture of step one (reduced motion) has read this many marks. */
const STILL_LIT = 5;

/** One step of the story, drawn from Question 16's own printed marks. Every word, letter and fraction is one piece that
 *  travels from step to step, measured from the space it is given. `lit` = how many marks have been read so far. */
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
      <div className="hs-sheet" style={{ width: PAGE_W * page.k, transform: `translate(${page.x.toFixed(1)}px, ${page.y.toFixed(1)}px) rotate(${page.r}deg)` }}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/q16/page9.webp" alt="" width={2448} height={3168} loading="lazy" decoding="async" />
      </div>
      <svg className="hs-marks" width={W} height={H}>
        {PIECES.map((p, i) => (
          <g key={p.id} className={p.group >= 0 ? "is-math" : ""} style={{ transform: at[i], transitionDelay: step === 3 ? "0ms" : `${i * 22}ms` }}>
            <g transform={`scale(${1 / UNIT})`}>
              {p.marks.map((m) => <path key={m.id} d={m.d} fillRule="evenodd" className={ORDER.indexOf(m) < lit ? "is-read" : ""} />)}
              {p.bar && <rect x={p.bar[0] * UNIT} y={p.bar[1] * UNIT} width={(p.bar[2] - p.bar[0]) * UNIT} height={(p.bar[3] - p.bar[1]) * UNIT} className={lit >= QUESTION_MARKS ? "is-read" : ""} />}
            </g>
          </g>
        ))}
      </svg>
      <div className="hs-sheet hs-tags" style={{ width: PAGE_W * page.k, transform: `translate(${page.x.toFixed(1)}px, ${page.y.toFixed(1)}px) rotate(${page.r}deg)` }}>
        <span className="hs-word" style={{ left: pc(273, PAGE_W), top: pc(306.4, PAGE_H) }}>four fourths</span>
        {CHOICES.map((c, i) => (
          <span key={c.words} className="hs-word" style={{ left: pc(c.x, PAGE_W), top: pc(c.y, PAGE_H), transitionDelay: `${step === 3 ? 700 + (i + 1) * 90 : 0}ms` }}>{c.words}</span>
        ))}
      </div>
      <span className="hs-at tnum" style={{ transform: `translate(${tag.x.toFixed(1)}px, ${tag.y.toFixed(1)}px)` }}>
        x {Math.round(mark.box[0])}, y {Math.round(mark.box[1])}
      </span>
      <p className="hs-one-words" style={{ left: words.x, top: words.y, fontSize: words.size }}>
        {ONE_WORDS.split(" ").map((w) => <span key={w} className="hs-w"><span>{w}</span> </span>)}
      </p>
    </div>
  );
}

const CANT = shapes["cant-tell"];
/** A real line it would not read on its own: New York left a blank in it, and the blank is not part of any math it knows. */
function CantTell({ on, silent }: { on: boolean; silent?: boolean }) {
  const [x0, y0, x1, y1] = CANT.box;
  return (
    <figure className="hs-cant" data-on={on} aria-hidden={silent}>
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

/** Reduced motion: the same step standing still. */
function StackedStep({ i }: { i: number }) {
  const li = useRef<HTMLLIElement>(null);
  useTone(li, i === STEPS.length - 1 ? "cobalt" : "flat");
  return (
    <li ref={li} className="hs-one" data-step={i}>
      <h3>{STEPS[i]}</h3>
      <StepScene step={i} lit={i ? ORDER.length : STILL_LIT} />
      {i === 2 && <CantTell on />}
    </li>
  );
}

/** Scroll four: how it works, one step a screen. The question's own marks rearrange themselves for each step. */
export function HowSteps() {
  const root = useRef<HTMLElement>(null);
  const [step, setStep] = useState(0);
  const [lit, setLit] = useState(1);
  const [cant, setCant] = useState(false);

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion()) return;
    const owner = {};
    const unscrub = scrubSection(el, 0.3, (p) => {
      const s = Math.max(0, Math.min(STEPS.length - 1, STARTS.findLastIndex((from) => p >= from)));
      const q = (p - STARTS[s]) / (STARTS[s + 1] - STARTS[s]);
      setStep(s);
      setLit(s > 0 ? ORDER.length : Math.max(1, Math.round(clamp01(q * 1.3) * QUESTION_MARKS)));
      setCant(s === 2 && q > CANT_ENTERS);
      setTone(owner, p <= 0 || p > 0.9999 ? null : s === STEPS.length - 1 ? "cobalt" : "flat");
    });
    return () => { unscrub(); setTone(owner, null); };
  }, []);

  return (
    <section ref={root} className="hs" aria-labelledby="hs-title">
      <h2 id="hs-title" className="sr-only">How it works</h2>
      <div className="hs-pin" data-step={step} data-cant={cant}>
        <StepScene step={step} lit={lit} />
        <ol className="hs-say">
          {STEPS.map((s, i) => (
            <li key={s} data-on={i === step} data-past={i < step}><h3>{s.split(" ").map((w, k) => <span key={k} className="hs-w"><span style={{ transitionDelay: `${(i === STEPS.length - 1 ? 380 : 0) + k * 28}ms` }}>{w}</span> </span>)}</h3></li>
          ))}
        </ol>
        {/* the sheet slides in late, so its words are here from the start for anyone who is not looking at the screen */}
        <p className="sr-only">Can&rsquo;t tell: when I&rsquo;m not sure how to read a mark, like the blank with a question mark in this example, I ask you instead of guessing. {reel.cant.label}</p>
        <CantTell on={cant} silent />
      </div>
      <ol className="hs-stack">
        {STEPS.map((s, i) => <StackedStep key={s} i={i} />)}
      </ol>
    </section>
  );
}
