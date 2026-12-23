"use client";
import { useWide } from "@/lib/motion/useWide";
import { useEffect, useRef, useState } from "react";
import { prefersReducedMotion, setupGsap } from "@/lib/motion/gsap";
import { CROP_H, CROP_W, FOUND, MARKS, pct } from "@/lib/q16-scene";
import reel from "@/lib/reel.json";
import { Q16Page } from "./Q16Page";

interface Step {
  title: string;
  body: string;
}

/** Rules vs model numbers: docs/evidence/DEV-TABLE.md, "Engine end to end" rows (108 practice expressions). */
const STEPS: Step[] = [
  {
    title: "Every mark lights up.",
    body: "Inside your browser, I read every letter, digit and line the PDF draws, with its exact spot on the page.",
  },
  {
    title: "The math is found.",
    body: "Position rules and a small trained finder pick out the math. On this page: five fractions.",
  },
  {
    title: "It rebuilds each one, or says “Can’t tell”.",
    body: "Hand-written rules rebuild each expression, and a checker holds it up against the page. If a piece doesn’t fit, it says “Can’t tell” and asks you. I also trained a model for this step; on my 108 practice expressions the two came out close (59 and 58 exactly right), so rules are the default.",
  },
  {
    title: "The words go into the same PDF.",
    body: "Each expression gets a Formula tag holding its words, in reading order. The page looks exactly the same.",
  },
];

const box = (b: readonly number[]) => ({
  left: pct(b[0], CROP_W),
  top: pct(b[1], CROP_H),
  width: pct(b[2] - b[0], CROP_W),
  height: pct(b[3] - b[1], CROP_H),
});

/** What the page shows at each step. Every box comes from the engine's own output for this page. */
function StepPage({ step, className = "" }: { step: number; className?: string }) {
  return (
    <div className={`hs-stage ${className}`} data-step={step}>
      <Q16Page labels={step >= 2} className={`hs-page ${step === 3 ? "is-tagged" : ""}`}>
        {MARKS.map((m) => (
          <span key={m.id} className="hs-glow" style={box(m.box)} data-on={step === 0 || undefined} />
        ))}
        {FOUND.map((f) => (
          <span key={f.words + f.box[1]} className="hs-found" style={box(f.box)} data-on={step >= 1 || undefined} />
        ))}
      </Q16Page>
      <figure className="hs-cant" data-on={step === 2 || undefined} aria-hidden={step !== 2}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={`/reel/${reel.cant.id}.png`} alt="" width={reel.cant.size[0]} height={reel.cant.size[1]} loading="lazy" />
        <figcaption>
          <strong>Can&rsquo;t tell</strong>
          There&rsquo;s a symbol here I don&rsquo;t know yet (the π). So I ask you instead of guessing.
          <span className="hs-cant-src">{reel.cant.label}</span>
        </figcaption>
      </figure>
    </div>
  );
}

/** Scroll four: how it works, on the real page. Pinned on wide screens, stacked on phones. */
export function HowSteps() {
  const root = useRef<HTMLElement>(null);
  const [step, setStep] = useState(0);

  const wide = useWide();
  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || !wide) return;
    const gsap = setupGsap();
    const ctx = gsap.context(() => {
      gsap.timeline({
        scrollTrigger: {
          trigger: el,
          start: "top top",
          end: "+=320%",
          pin: ".hs-pin",
          scrub: true,
          onUpdate: (self) => setStep(Math.min(STEPS.length - 1, Math.floor(self.progress * STEPS.length * 0.999))),
        },
      }).fromTo(".hs-bar-fill", { scaleY: 0 }, { scaleY: 1, ease: "none" });
    }, el);
    return () => ctx.revert();
  }, [wide]);

  return (
    <section ref={root} className="hs" aria-labelledby="hs-title">
      <div className="hs-pin hs-wide">
        <span key={step} className="hs-big" aria-hidden="true">{step + 1}</span>
        <div className="hs-text">
          <h2 id="hs-title" className="hs-kicker">How it works</h2>
          <ol className="hs-list">
            {STEPS.map((s, i) => (
              <li key={s.title} className="hs-item" data-on={i === step || undefined}>
                <span className="hs-n" aria-hidden="true">{i + 1}</span>
                <div>
                  <h3 className="hs-t">{s.title}</h3>
                  <p className="hs-b">{s.body}</p>
                </div>
              </li>
            ))}
          </ol>
          <span className="hs-bar" aria-hidden="true"><span className="hs-bar-fill" /></span>
        </div>
        <StepPage step={step} />
      </div>

      <div className="hs-stack">
        <h2 className="hs-kicker">How it works</h2>
        <ol className="hs-list-s">
          {STEPS.map((s, i) => (
            <li key={s.title} className="hs-item-s">
              <span className="hs-n" aria-hidden="true">{i + 1}</span>
              <h3 className="hs-t">{s.title}</h3>
              <p className="hs-b">{s.body}</p>
              <StepPage step={i} className="hs-stage-s" />
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
