"use client";
type MotionLib = typeof import("./gsap");
export interface MotionKit {
  gsap: ReturnType<MotionLib["setupGsap"]>;
  ScrollTrigger: MotionLib["ScrollTrigger"];
}

const IDLE_TIMEOUT_MS = 1200;
const WAKE_EVENTS = ["wheel", "touchstart", "pointerdown", "keydown", "scroll"] as const;
let kit: Promise<MotionKit> | null = null;

/** Resolves once the first screen is painted and the browser is idle, or at the visitor's first scroll or press. */
function afterFirstPaint(): Promise<void> {
  return new Promise((resolve) => {
    let done = false;
    const go = () => {
      if (done) return;
      done = true;
      WAKE_EVENTS.forEach((e) => window.removeEventListener(e, go));
      resolve();
    };
    WAKE_EVENTS.forEach((e) => window.addEventListener(e, go, { passive: true, once: true }));
    const idle = () => (window.requestIdleCallback ? window.requestIdleCallback(go, { timeout: IDLE_TIMEOUT_MS }) : setTimeout(go, 200));
    if (document.readyState === "complete") requestAnimationFrame(() => idle());
    else window.addEventListener("load", () => requestAnimationFrame(() => idle()), { once: true });
  });
}

/** GSAP and ScrollTrigger, fetched once, after first paint. */
export function loadMotion(): Promise<MotionKit> {
  kit ??= afterFirstPaint()
    .then(() => import("./gsap"))
    .then((m) => ({ gsap: m.setupGsap(), ScrollTrigger: m.ScrollTrigger }));
  return kit;
}

/** Runs `build` when GSAP is ready. Returns the effect cleanup: it stops a build that has not started, and undoes one that has. */
export function withMotion(scope: Element, build: (k: MotionKit) => void | (() => void)): () => void {
  let gone = false;
  let undo: (() => void) | null = null;
  loadMotion().then((k) => {
    if (gone) return;
    let extra: void | (() => void);
    const ctx = k.gsap.context(() => { extra = build(k); }, scope);
    undo = () => { extra?.(); ctx.revert(); };
  }).catch(() => { /* the library did not load: every scene already shows a finished first state */ });
  return () => { gone = true; undo?.(); };
}

/** Calls `onProgress` with 0..1 while a tall section scrolls past its sticky screen, eased a little behind the scroll. */
export function scrubSection(section: HTMLElement, lag: number, onProgress: (p: number) => void): () => void {
  return withMotion(section, ({ gsap }) => {
    const state = { p: 0 };
    onProgress(0);
    gsap.to(state, {
      p: 1,
      ease: "none",
      onUpdate: () => onProgress(state.p),
      scrollTrigger: { trigger: section, start: "top top", end: "bottom bottom", scrub: lag },
    });
  });
}
