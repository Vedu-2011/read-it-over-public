"use client";
import { type CSSProperties, useEffect, useRef, useState } from "react";
import { useWide } from "@/lib/motion/useWide";
import { clamp01, mix, prefersReducedMotion } from "@/lib/motion/env";
import { scrubSection } from "@/lib/motion/load";
import { setTone } from "@/lib/motion/tone";
import { useTone } from "@/lib/motion/useTone";
import { BARS, CHOICES, ORDER, PAGE_H, PAGE_W, UNIT } from "@/lib/q16-order";
import shapes from "@/lib/reel-shapes.json";
import reel from "@/lib/reel.json";
import { Depth } from "./Depth";

/** One sentence a step. The longer story, with every number, is on /how. */
const STEPS = [
  "It reads every mark and its exact spot.",
  "It finds the math. Here: five fractions.",
  "It rebuilds each one, or says “Can’t\u00a0tell”.",
  "The words go into the same PDF.",
] as const;

/** Where the camera looks on page 9 at each step: a point in PDF points, how many points fit across, and a tilt. */
interface Shot { x: number; y: number; across: number; tilt: number }
const WIDE_SHOTS: Shot[] = [
  { x: 162, y: 340, across: 240, tilt: -4 },
  { x: 166, y: 390, across: 262, tilt: 3 },
  { x: 188, y: 398, across: 304, tilt: -2 },
  { x: 229, y: 372, across: 312, tilt: -4 },
];
const PHONE_SHOTS: Shot[] = [
  { x: 176, y: 372, across: 216, tilt: -3 },
  { x: 176, y: 396, across: 220, tilt: 2 },
  { x: 208, y: 402, across: 262, tilt: -2 },
  { x: 238, y: 400, across: 286, tilt: -3 },
];
/** The still picture of step one has read this many marks. */
const PHONE_LIT = 9;
const BASE_ACROSS = 200;
/** Share of step three after which the one it could not read slides in. */
const CANT_ENTERS = 0.34;

const pc = (v: number, of: number) => `${((v / of) * 100).toFixed(3)}%`;
const shotStyle = (s: Shot): CSSProperties => ({
  transform: `rotate(${s.tilt}deg) scale(${(BASE_ACROSS / s.across).toFixed(4)}) translate(-${pc(s.x, PAGE_W)}, -${pc(s.y, PAGE_H)})`,
});

/** Page 9 of the real test with its marks as shapes, so each step can light the marks it is talking about.
 *  `lit` = how many marks have been read so far. */
function StepPage({ step, lit, shot }: { step: number; lit: number; shot: Shot }) {
  const last = ORDER[Math.min(lit, ORDER.length) - 1];
  return (
    <div className="hs-sheet" data-step={step} style={shotStyle(shot)}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/q16/page9.webp" alt="" width={2448} height={3168} loading="lazy" decoding="async" />
      <svg viewBox={`0 0 ${PAGE_W * UNIT} ${PAGE_H * UNIT}`}>
        {ORDER.map((m, i) => (
          <path key={m.id} d={m.d} fillRule="evenodd" className={`hs-m ${m.group >= 0 ? "is-math" : ""} ${i < lit ? "is-read" : ""}`} />
        ))}
        {BARS.map((b) => (
          <rect key={b[1]} x={b[0] * UNIT} y={b[1] * UNIT} width={(b[2] - b[0]) * UNIT} height={(b[3] - b[1]) * UNIT} className={`hs-m is-math ${lit >= ORDER.length ? "is-read" : ""}`} />
        ))}
      </svg>
      {step === 0 && last && (
        <span className="hs-at tnum" style={{ left: pc(last.box[2] + 3, PAGE_W), top: pc(last.box[3], PAGE_H) }}>
          x {Math.round(last.box[0])}, y {Math.round(last.box[1])}
        </span>
      )}
      <span className="hs-word hs-word-top" data-on={step >= 2} style={{ left: pc(271, PAGE_W), top: pc(306.4, PAGE_H) }}><i>Formula</i> four fourths</span>
      {CHOICES.map((c, i) => (
        <span key={c.words} className="hs-word" data-on={step >= 2} style={{ left: pc(c.x, PAGE_W), top: pc(c.y, PAGE_H), transitionDelay: `${(i + 1) * 70}ms` }}><i>Formula</i> {c.words}</span>
      ))}
    </div>
  );
}

const CANT = shapes["cant-tell"];
/** The real formula it would not read: volume of a sphere, with a π it does not know yet. */
function CantTell({ on }: { on: boolean }) {
  const [x0, y0, x1, y1] = CANT.box;
  return (
    <figure className="hs-cant" data-on={on} aria-hidden={!on}>
      <svg viewBox={`${x0} ${y0} ${x1 - x0} ${y1 - y0}`} aria-hidden="true">
        {CANT.marks.map((m) => <path key={m.i} d={m.d} fillRule="evenodd" />)}
        <path d={CANT.rest} fillRule="evenodd" className="is-pi" />
      </svg>
      <figcaption>
        <strong>Can&rsquo;t tell</strong>
        There&rsquo;s a symbol here I don&rsquo;t know yet (the π). So I ask you instead of guessing.
        <span className="hs-cant-src">{reel.cant.label}</span>
      </figcaption>
    </figure>
  );
}

/** Phones and reduced motion: the same step as one full-width band. */
function StackedStep({ i }: { i: number }) {
  const li = useRef<HTMLLIElement>(null);
  useTone(li, i === STEPS.length - 1 ? "cobalt" : "flat");
  return (
    <li ref={li} className="hs-one" data-step={i}>
      <h3>{STEPS[i]}</h3>
      <div className="hs-stage" aria-hidden="true"><StepPage step={i} lit={i ? ORDER.length : PHONE_LIT} shot={PHONE_SHOTS[i]} /></div>
      {i === 2 && <CantTell on />}
    </li>
  );
}

/** Scroll four: how it works, one step a screen, on the real page. */
export function HowSteps() {
  const root = useRef<HTMLElement>(null);
  const [step, setStep] = useState(0);
  const [lit, setLit] = useState(1);
  const [cant, setCant] = useState(false);
  const wide = useWide();

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || !wide) return;
    const drift = el.querySelector<HTMLElement>(".hs-drift")!;
    const owner = {};
    const unscrub = scrubSection(el, 0.3, (p) => {
      const at = Math.min(STEPS.length - 0.0001, p * STEPS.length);
      const s = Math.floor(at);
      const q = at - s;
      setStep(s);
      setLit(s > 0 ? ORDER.length : Math.max(1, Math.round(clamp01(q * 1.25) * ORDER.length)));
      drift.style.transform = `translate3d(${mix(1.6, -1.6, q)}vw, ${mix(2.4, -2.4, q)}vh, 0)`;
      setCant(s === 2 && q > CANT_ENTERS);
      setTone(owner, s === STEPS.length - 1 && p < 0.9999 ? "cobalt" : null);
    });
    return () => { unscrub(); setTone(owner, null); };
  }, [wide]);

  return (
    <section ref={root} className="hs" aria-labelledby="hs-title">
      <h2 id="hs-title" className="sr-only">How it works</h2>
      <div className="hs-pin hs-wide" data-step={step}>
        <Depth pieces={[{ glyph: "x", drift: 0.5, style: { width: "44vw", left: "-15vw", bottom: "-20vh", rotate: "-14deg" } }]} />
        <ol className="hs-say">
          {STEPS.map((s, i) => (
            <li key={s} data-on={i === step} data-past={i < step}><h3>{s.split(" ").map((w, k) => <span key={k} className="hs-w"><span style={{ transitionDelay: `${k * 28}ms` }}>{w}</span> </span>)}</h3></li>
          ))}
        </ol>
        <div className="hs-stage" aria-hidden="true"><div className="hs-drift"><StepPage step={step} lit={lit} shot={WIDE_SHOTS[step]} /></div></div>
        <CantTell on={cant} />
      </div>

      <ol className="hs-stack">
        {STEPS.map((s, i) => (
          <StackedStep key={s} i={i} />
        ))}
      </ol>
    </section>
  );
}
