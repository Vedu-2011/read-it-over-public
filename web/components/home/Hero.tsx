"use client";
import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { EASE, INTRO_DONE_EVENT, introAllowed, setupGsap, prefersReducedMotion } from "@/lib/motion/gsap";
import { fracState } from "@/lib/motion/fracState";
import { HERO_AFTER, HERO_BEFORE, sayLines } from "@/lib/hear";
import { FractionStage } from "./FractionStage";

type Phase = "idle" | "before" | "after";
const HINT_FIRST_S = 1.6;
const HINT_GAP_S = 3.2;
const HINT_SPLIT = 0.24;
const WORD_STAGGER_MS = 70;

/** The read-aloud line as words, so each word can rise in on its own (transform only, never opacity). */
function Words({ text }: { text: string }) {
  return (
    <span className="cap-words">
      {text.split(" ").map((w, i) => (
        <Fragment key={`${i}-${w}`}>
          {i > 0 && " "}
          <span className="cap-w" style={{ animationDelay: `${i * WORD_STAGGER_MS}ms` }}>{w}</span>
        </Fragment>
      ))}
    </span>
  );
}

/** First screen: the headline and nothing else. The clay 4/4 inside the line is the one button. */
export function Hero() {
  const [phase, setPhase] = useState<Phase>("idle");
  const stopRef = useRef<(() => void) | null>(null);

  const root = useRef<HTMLElement>(null);
  useEffect(() => () => stopRef.current?.(), []);

  // intro: the words rise out of a blur, then the warm tile opens inside the line (never animates text opacity)
  useEffect(() => {
    const el = root.current;
    const html = document.documentElement;
    const done = () => { html.classList.remove("mw"); window.dispatchEvent(new Event(INTRO_DONE_EVENT)); };
    if (!el || !introAllowed()) { done(); return; }
    const gsap = setupGsap();
    const ctx = gsap.context(() => {
      const tl = gsap.timeline({ onComplete: done, delay: 0.15 });
      tl.from(".hero-wide .hw", { yPercent: 70, filter: "blur(18px)", duration: 1.15, ease: EASE.rise, stagger: 0.14, clearProps: "transform,filter,translate,rotate,scale" }, 0)
        .from(".hero-wide .frac-btn", { clipPath: "inset(48% 48% 48% 48% round 0.17em)", duration: 1, ease: EASE.rise, clearProps: "clipPath" }, 0.35)
        .from(".hero-wide .frac-cue", { yPercent: 160, duration: 0.6, ease: EASE.out }, 1.05);
      html.classList.remove("mw"); // from() has already set the start state, so it is safe to show the pieces now
    }, el);
    return () => ctx.revert();
  }, []);

  // while nobody has pressed yet, the fraction nudges apart a little every few seconds (no sound) to invite a press
  const hintRef = useRef<{ kill: () => void } | null>(null);
  useEffect(() => {
    if (phase !== "idle" || prefersReducedMotion()) return;
    const gsap = setupGsap();
    const tl = gsap.timeline({ repeat: -1, repeatDelay: HINT_GAP_S, delay: HINT_FIRST_S });
    tl.to(fracState, { split: HINT_SPLIT, duration: 0.5, ease: "power2.out" })
      .to(fracState, { split: 0, duration: 0.7, ease: "back.out(2.2)" });
    hintRef.current = tl;
    return () => { tl.kill(); hintRef.current = null; };
  }, [phase]);

  const tweenSplit = useCallback((to: number, duration: number) => {
    const gsap = setupGsap();
    hintRef.current?.kill();
    gsap.to(fracState, { split: to, duration: prefersReducedMotion() ? 0 : duration, ease: to ? "power3.inOut" : "back.out(1.6)", overwrite: true });
  }, []);

  const press = useCallback(() => {
    stopRef.current?.();
    if (phase !== "idle") {
      setPhase("idle");
      tweenSplit(0, 0.6);
      return;
    }
    setPhase("before");
    tweenSplit(1, 0.9);
    const snapAt = HERO_AFTER.indexOf("four fourths");
    stopRef.current = sayLines(
      [
        { text: HERO_BEFORE },
        { text: HERO_AFTER, at: { char: snapAt, run: () => { setPhase("after"); tweenSplit(0, 0.75); } } },
      ],
      () => {
        stopRef.current = null;
        setPhase("idle");
        tweenSplit(0, 0.6);
      },
    );
  }, [phase, tweenSplit]);

  const tile = (wide: boolean) => (
    <button
      type="button"
      className="frac-btn"
      onClick={press}
      aria-describedby="hero-caption"
      aria-pressed={phase !== "idle"}
      data-intro
      data-testid={wide ? "hear-fraction" : "hear-fraction-narrow"}
    >
      <span className="sr-only">Hear this fraction</span>
      <FractionStage split={phase === "before"} live={wide} />
      <span className="frac-cue" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <path d="M4 9.5v5h3.6l4.9 4V5.5l-4.9 4H4z" fill="currentColor" />
          <path d="M16 8.6a4.6 4.6 0 0 1 0 6.8M18.6 6a8.2 8.2 0 0 1 0 12" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
        {phase === "idle" ? "Press to hear" : "Press to stop"}
      </span>
    </button>
  );

  return (
    <section ref={root} className="hero" data-phase={phase} aria-labelledby="hero-title">
      <span className="hero-glow" aria-hidden="true" />
      <h1 id="hero-title" className="sr-only">Math you can hear.</h1>
      {/* wide screens: "Math [fraction] you" / "can hear."   phones: "Math you" / [fraction] / "can hear." */}
      <div className="hero-bleed hero-wide">
        <p className="hero-line hero-w1">
          <span className="hw" data-intro aria-hidden="true">Math</span>
          {tile(true)}
          <span className="hw" data-intro aria-hidden="true">you</span>
        </p>
        <p className="hero-line hero-w2" aria-hidden="true"><span className="hw" data-intro>can hear.</span></p>
      </div>
      <div className="hero-bleed hero-narrow">
        <p className="hero-line hero-n1" aria-hidden="true"><span className="hw">Math you</span></p>
        <div className="hero-n-tile">{tile(false)}</div>
        <p className="hero-line hero-n2" aria-hidden="true"><span className="hw">can hear.</span></p>
      </div>
      <p id="hero-caption" className="hero-caption" aria-live="polite" data-phase={phase}>
        {phase === "before" && (
          <>
            <span className="cap-label">Your computer&rsquo;s voice reads the file:</span> <Words text={HERO_BEFORE} />
          </>
        )}
        {phase === "after" && (
          <>
            <span className="cap-label">After Read It Over:</span> <Words text={HERO_AFTER} />
          </>
        )}
      </p>
    </section>
  );
}
