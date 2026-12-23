"use client";
import { type RefObject, useEffect } from "react";
import { setTone, type Tone } from "./tone";

/** Holds a tone while this element covers the middle of the screen. */
export function useTone(ref: RefObject<HTMLElement | null>, tone: Tone) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const owner = {};
    const io = new IntersectionObserver(([e]) => setTone(owner, e.isIntersecting ? tone : null), { rootMargin: "-50% 0px -50% 0px" });
    io.observe(el);
    return () => { io.disconnect(); setTone(owner, null); };
  }, [ref, tone]);
}
