/** Motion helpers with no library behind them, so the first screen never waits for GSAP. */

/** House eases (MOTION-SYSTEM section 2). rise = headlines and wipes, out = UI entrances, stamp = a small overshoot. */
export const EASE = { rise: "rio-rise", out: "rio-out", stamp: "rio-stamp" } as const;

export function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** Desktop (>= 1024 px): the only place the full-screen scroll scenes and the live 3D run. */
export function isWideScreen() {
  return typeof window !== "undefined" && window.matchMedia("(min-width: 1024px)").matches;
}

/** The intro only runs when the inline head script marked the page "mw" and its safety timer has not fired. */
export function introAllowed() {
  return typeof document !== "undefined" && document.documentElement.classList.contains("mw") && !prefersReducedMotion();
}

export const INTRO_DONE_EVENT = "rio:intro-done";

export function endIntroWait() {
  document.documentElement.classList.remove("mw");
  window.dispatchEvent(new Event(INTRO_DONE_EVENT));
}

export const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v);
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;
/** 0 before `from`, 1 after `to`, straight in between. */
export const span = (v: number, from: number, to: number) => clamp01((v - from) / (to - from));
export const smooth = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);
export const cubicOut = (t: number) => 1 - (1 - t) ** 3;
export const quartInOut = (t: number) => (t < 0.5 ? 8 * t ** 4 : 1 - (-2 * t + 2) ** 4 / 2);
export const backOut = (s: number) => (t: number) => 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2;

/** A tiny tween for the few things that must move before GSAP has loaded. Returns a stop function. */
export function tween(seconds: number, ease: (t: number) => number, onStep: (v: number) => void, onDone?: () => void): () => void {
  if (seconds <= 0) {
    onStep(1);
    onDone?.();
    return () => {};
  }
  let frame = 0;
  let t0 = 0;
  const step = (now: number) => {
    t0 ||= now;
    const t = Math.min(1, (now - t0) / (seconds * 1000));
    onStep(ease(t));
    if (t < 1) frame = requestAnimationFrame(step);
    else onDone?.();
  };
  frame = requestAnimationFrame(step);
  return () => cancelAnimationFrame(frame);
}
