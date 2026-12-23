"use client";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { useWide } from "@/lib/motion/useWide";
import { mix, prefersReducedMotion, smooth, span } from "@/lib/motion/env";
import { scrubSection } from "@/lib/motion/load";
import { useTone } from "@/lib/motion/useTone";
import { Depth } from "./Depth";
import { FixedSheet } from "./FixedSheet";

/** The end: one line and one action. The fixed page slides under the headline the whole way down, and a PDF dropped
 *  anywhere on the page opens in the fixer (PdfDrop). The link plays the cobalt wipe into /fix. */
export function Closing() {
  const root = useRef<HTMLElement>(null);
  const wide = useWide();
  useTone(root, "flat");

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || !wide) return;
    const sheet = el.querySelector<HTMLElement>(".cl-sheet")!;
    const l1 = el.querySelector<HTMLElement>(".cl-l1")!;
    const l2 = el.querySelector<HTMLElement>(".cl-l2")!;
    const unscrub = scrubSection(el, 0.5, (p) => {
      sheet.style.transform = `translate3d(${mix(34, 0, p)}vw, ${mix(64, -39, p)}vh, 0) rotate(${mix(-15, -4, smooth(p))}deg)`;
      l1.style.transform = `translate3d(${mix(7, 0, smooth(span(p, 0, 0.6)))}vw, 0, 0)`;
      l2.style.transform = `translate3d(${mix(-9, 0, smooth(span(p, 0, 0.6)))}vw, 0, 0)`;
    });
    return () => {
      unscrub();
      [sheet, l1, l2].forEach((n) => { n.style.transform = ""; });
    };
  }, [wide]);

  return (
    <section ref={root} className="cl" aria-labelledby="cl-title">
      <div className="cl-pin">
        <Depth pieces={[{ glyph: "four", drift: 0.4, style: { width: "50vw", left: "-15vw", top: "-12vh", rotate: "-12deg" } }]} />
        <div className="cl-back" aria-hidden="true"><FixedSheet className="cl-sheet" /></div>
        <h2 id="cl-title" className="cl-h">
          <span className="cl-l1">Your worksheet</span> <span className="cl-l2">is <span className="cl-next">next.</span></span>
        </h2>
        <div className="cl-do">
          <Link href="/fix/" className="cl-cta" data-testid="fix-cta">
            Bring your own worksheet
            <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true">
              <path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </Link>
          <p className="cl-drop">or drop a PDF anywhere on this page</p>
        </div>
      </div>
    </section>
  );
}
