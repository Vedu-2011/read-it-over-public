"use client";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { prefersReducedMotion, setupGsap } from "@/lib/motion/gsap";
import { Q16Page } from "./Q16Page";

/** The end: one line, one action, over the fixed Question 16 rising into place. The link plays the cobalt wipe into /fix. */
export function Closing() {
  const root = useRef<HTMLElement>(null);

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion()) return;
    const gsap = setupGsap();
    const ctx = gsap.context(() => {
      gsap.fromTo(
        ".cl-page",
        { yPercent: 95, rotate: -9 },
        { yPercent: 42, rotate: -4, ease: "none", scrollTrigger: { trigger: el, start: "top bottom", end: "center center", scrub: 0.6 } },
      );
      // the last line grows to full size as it arrives (transform only)
      gsap.fromTo(
        ".cl-h",
        { scale: 0.62, yPercent: 40, rotate: -3 },
        { scale: 1, yPercent: 0, rotate: 0, ease: "power2.out", scrollTrigger: { trigger: el, start: "top 85%", end: "center center", scrub: 0.6 } },
      );
    }, el);
    return () => ctx.revert();
  }, []);

  return (
    <section ref={root} className="cl" aria-labelledby="cl-title">
      <div className="cl-back" aria-hidden="true">
        <Q16Page labels className="cl-page" />
      </div>
      <h2 id="cl-title" className="cl-h">
        Your worksheet is <span className="cl-next">next.</span>
      </h2>
      <Link href="/fix/" className="cl-cta" data-testid="fix-cta">
        Bring your own worksheet
        <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true">
          <path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </Link>
    </section>
  );
}
