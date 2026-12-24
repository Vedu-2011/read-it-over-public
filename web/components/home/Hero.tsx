"use client";
import Link from "next/link";
import { Fragment, useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { backOut, cubicOut, mix, prefersReducedMotion, quartInOut, tween } from "@/lib/motion/env";
import { fracState } from "@/lib/motion/fracState";
import { HERO_AFTER, HERO_BEFORE, sayLines } from "@/lib/hear";
import { leaveSample } from "@/lib/handoff";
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

const never = () => () => {};
/** The first screen has one sentence and one button under the headline. /?first=a is the other version: the headline alone. */
const notAskedForA = () => new URLSearchParams(window.location.search).get("first") !== "a";

/** First screen: the headline (the clay 4/4 inside the line plays it), what the app does, and a way to hear a fixed worksheet. */
export function Hero() {
  const [phase, setPhase] = useState<Phase>("idle");
  const stopRef = useRef<(() => void) | null>(null);
  const more = useSyncExternalStore(never, notAskedForA, () => true);

  useEffect(() => () => stopRef.current?.(), []);
  // the load intro (words rise out of a blur, then the warm tile opens inside the line) is plain CSS: see "intro" in home.css

  const stopSplit = useRef<(() => void) | null>(null);
  const tweenSplit = useCallback((to: number, duration: number, ease = to ? quartInOut : backOut(1.6)) => {
    stopSplit.current?.();
    const from = fracState.split;
    stopSplit.current = tween(prefersReducedMotion() ? 0 : duration, ease, (v) => { fracState.split = mix(from, to, v); });
  }, []);

  // while nobody has pressed yet, the fraction nudges apart a little every few seconds (no sound) to invite a press
  useEffect(() => {
    if (phase !== "idle" || prefersReducedMotion()) return;
    let timer: ReturnType<typeof setTimeout>;
    const nudge = () => {
      tweenSplit(HINT_SPLIT, 0.5, cubicOut);
      timer = setTimeout(() => {
        tweenSplit(0, 0.7, backOut(2.2));
        timer = setTimeout(nudge, (0.7 + HINT_GAP_S) * 1000);
      }, 500);
    };
    timer = setTimeout(nudge, HINT_FIRST_S * 1000);
    return () => clearTimeout(timer);
  }, [phase, tweenSplit]);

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
      data-intro
      data-testid={wide ? "hear-fraction" : "hear-fraction-narrow"}
    >
      <span className="sr-only">{phase === "idle" ? "Press to hear this fraction" : "Press to stop"}</span>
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
    <section className="hero" data-phase={phase} aria-labelledby="hero-title">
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
      {more && (
        <div className="hero-more" data-testid="hero-more">
          <p>For teachers whose students use screen readers: Read It Over writes the math it can read into your worksheet PDF as words.</p>
          <Link href="/fix/" onNavigate={leaveSample} data-testid="hear-worksheet">
            <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
              <path d="M7 4.6v14.8L19.4 12z" fill="currentColor" />
            </svg>
            Hear a fixed worksheet
          </Link>
        </div>
      )}
      <p id="hero-caption" className="hero-caption" aria-live="polite" data-phase={phase}>
        {phase === "before" && (
          <>
            <span className="cap-label">Before Read It Over:</span> <Words text={HERO_BEFORE} />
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
