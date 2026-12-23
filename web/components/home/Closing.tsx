"use client";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { mix, prefersReducedMotion, smooth } from "@/lib/motion/env";
import { scrubSection } from "@/lib/motion/load";
import { useTone } from "@/lib/motion/useTone";
import { Depth } from "./Depth";
import { FixedSheet } from "./FixedSheet";

/** The end: one line and one action. The fixed page slides under the headline the whole way down, and a PDF dropped
 *  anywhere on the page opens in the fixer (PdfDrop). The link plays the cobalt wipe into /fix. */
export function Closing() {
  const root = useRef<HTMLElement>(null);
  useTone(root, "flat");

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion()) return;
    const sheet = el.querySelector<HTMLElement>(".cl-sheet")!;
    const unscrub = scrubSection(el, 0.5, (p) => {
      // the page comes down from above and lands just clear of the headline
      const from = window.innerWidth < window.innerHeight ? -20 : -28;
      sheet.style.transform = `translate3d(${mix(14, 0, p)}vw, ${mix(from, 0, p)}vh, 0) rotate(${mix(14, -3, smooth(p))}deg)`;
    });
    return () => {
      unscrub();
      sheet.style.transform = "";
    };
  }, []);

  return (
    <section ref={root} className="cl" aria-labelledby="cl-title">
      <div className="cl-pin">
        <Depth pieces={[{ glyph: "four", drift: -0.12, style: { width: "min(36vw, 50vh)", left: "3vw", top: "0vh", rotate: "-8deg" } }]} />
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
