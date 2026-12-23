"use client";
import { gsap } from "gsap";
import { CustomEase } from "gsap/CustomEase";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SplitText } from "gsap/SplitText";

/** GSAP 3.15 is free, including SplitText, ScrollTrigger and CustomEase (GSAP "no charge" standard license). */
let ready = false;

/** House eases (MOTION-SYSTEM section 2). rise = headlines and wipes, out = UI entrances, stamp = a small overshoot. */
export const EASE = { rise: "rio-rise", out: "rio-out", stamp: "rio-stamp" } as const;

export function setupGsap() {
  if (ready || typeof window === "undefined") return gsap;
  gsap.registerPlugin(ScrollTrigger, SplitText, CustomEase);
  CustomEase.create(EASE.rise, "0.65,0,0.35,1");
  CustomEase.create(EASE.out, "0.23,1,0.32,1");
  CustomEase.create(EASE.stamp, "M0,0 C0.2,0 0.3,1.18 0.55,1.08 0.75,1 0.85,1 1,1");
  ready = true;
  return gsap;
}

export function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** Desktop (>= 1024 px) with a fine pointer: the only place pinned scenes and the live 3D run. */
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

/** Lines rise and un-blur. Never touches opacity (axe-safe). Returns the SplitText so the caller can revert it. */
export function splitLines(el: Element, opts: { delay?: number; stagger?: number; duration?: number; scroll?: boolean } = {}) {
  const g = setupGsap();
  return SplitText.create(el, {
    type: "lines",
    autoSplit: true,
    aria: "none",
    onSplit(self) {
      g.set(el, { visibility: "visible" });
      return g.from(self.lines, {
        yPercent: 45,
        filter: "blur(14px)",
        duration: opts.duration ?? 0.95,
        ease: EASE.rise,
        stagger: opts.stagger ?? 0.08,
        delay: opts.delay ?? 0,
        clearProps: "filter,transform",
        scrollTrigger: opts.scroll ? { trigger: el, start: "top 88%", once: true } : undefined,
      });
    },
  });
}

/** Counts a number up from 0. The element already holds the final value, so no-JS and screenshots are right. */
export function countUp(el: HTMLElement, opts: { duration?: number; delay?: number } = {}) {
  const g = setupGsap();
  const to = Number(el.dataset.count);
  if (!Number.isFinite(to)) return null;
  const state = { v: 0 };
  el.textContent = "0";
  return g.to(state, {
    v: to,
    duration: opts.duration ?? 1.1,
    delay: opts.delay ?? 0,
    ease: "power3.out",
    onUpdate: () => { el.textContent = String(Math.round(state.v)); },
    onComplete: () => { el.textContent = String(to); },
  });
}
