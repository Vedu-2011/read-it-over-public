"use client";
import { type CSSProperties, useEffect, useRef } from "react";
import { prefersReducedMotion } from "@/lib/motion/env";
import { withMotion } from "@/lib/motion/load";

export type DepthGlyph = "four" | "two" | "ask" | "root" | "x" | "five";
export interface DepthPiece {
  glyph: DepthGlyph;
  /** Place and size: any CSS (left/right/top/bottom/width/rotate). Keep pieces hanging off the edges, clear of text. */
  style: CSSProperties;
  /** How far it drifts while its section passes, in screen heights. Small = far away. */
  drift: number;
}

/** A few of the real printed marks, modelled in pale clay, far behind a light scene. They move slower than the page. */
export function Depth({ pieces }: { pieces: DepthPiece[] }) {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = root.current;
    const section = el?.closest("section");
    if (!el || !section || prefersReducedMotion()) return;
    return withMotion(el, ({ gsap }) => {
      el.querySelectorAll<HTMLElement>("img").forEach((img) => {
        const by = Number(img.dataset.drift);
        gsap.fromTo(img, { y: () => by * innerHeight * 0.5 }, {
          y: () => -by * innerHeight * 0.5,
          ease: "none",
          scrollTrigger: { trigger: section, start: "top bottom", end: "bottom top", scrub: 0.8, invalidateOnRefresh: true },
        });
      });
    });
  }, []);
  return (
    <div ref={root} className="depth" aria-hidden="true">
      {pieces.map((p, i) => (
        // eslint-disable-next-line @next/next/no-img-element
        <img key={i} src={`/depth/${p.glyph}.webp`} alt="" width={1000} height={1000} loading="lazy" decoding="async" data-drift={p.drift} style={p.style} />
      ))}
    </div>
  );
}
