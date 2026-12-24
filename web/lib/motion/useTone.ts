"use client";
import { type RefObject, useEffect } from "react";
import { setTone, type Tone } from "./tone";

/** Holds a tone while this element covers the middle of the screen. Returns the way to let go. */
export function holdTone(el: Element, tone: Tone) {
  const owner = {};
  const io = new IntersectionObserver(([e]) => setTone(owner, e.isIntersecting ? tone : null), { rootMargin: "-50% 0px -50% 0px" });
  io.observe(el);
  return () => { io.disconnect(); setTone(owner, null); };
}

export function useTone(ref: RefObject<HTMLElement | null>, tone: Tone) {
  useEffect(() => (ref.current ? holdTone(ref.current, tone) : undefined), [ref, tone]);
}
