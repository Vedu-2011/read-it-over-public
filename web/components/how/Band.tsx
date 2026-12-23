"use client";
import { type ReactNode, useRef } from "react";
import type { Tone } from "@/lib/motion/tone";
import { useTone } from "@/lib/motion/useTone";

export type Look = "paper" | "night" | "peach" | "cobalt";
const TONES: Record<Look, Tone> = { paper: "flat", night: "night", peach: "flat", cobalt: "cobalt" };

/** One full-width part of /how: a heading, a line or a number big enough to read from the back of a room, then More detail. */
export function Band({ id, title, look, testId, giant, children }: { id: string; title: string; look: Look; testId?: string; giant?: boolean; children: ReactNode }) {
  const ref = useRef<HTMLElement>(null);
  useTone(ref, TONES[look]);
  return (
    <section ref={ref} id={id} className={`how-band is-${look}`} aria-labelledby={`${id}-h`} data-testid={testId}>
      <h2 id={`${id}-h`} className={giant ? "how-h2 is-giant" : "how-h2"}>{title}</h2>
      {children}
    </section>
  );
}

/** A plain full-width stretch that keeps the edge glow off, like the bands around it. */
export function Flat({ className, children }: { className: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useTone(ref, "flat");
  return <div ref={ref} className={className}>{children}</div>;
}
