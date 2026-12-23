"use client";
import { useWide } from "@/lib/motion/useWide";
import { useEffect, useRef } from "react";
import { countUp, prefersReducedMotion, setupGsap } from "@/lib/motion/gsap";

/** From data/HOW-COMMON.md: "New York had 133 flagged expressions among 133 detected candidates in 6 checked PDFs." */
const FLAGGED = 133;
const FOUND = 133;

/** Scroll three: how common this is. One number, full width, on cobalt, with its source beside it. */
export function CountBand() {
  const root = useRef<HTMLElement>(null);

  const wide = useWide();
  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion()) return;
    const gsap = setupGsap();
    const ctx = gsap.context(() => {
      const num = el.querySelector<HTMLElement>("[data-count]")!;
      // the nav turns light while the cobalt band sits under it
      gsap.timeline({ scrollTrigger: { trigger: el, start: "top 60px", end: "bottom 60px",
        onToggle: (s) => document.documentElement.classList.toggle("on-dark", s.isActive) } });
      if (wide) {
        // wide screens: the band holds still while scrolling counts every flagged expression, one by one
        const n = { v: 0 };
        num.textContent = "0";
        gsap.timeline({ scrollTrigger: { trigger: el, start: "top top", end: "+=140%", pin: true, scrub: 0.5 } })
          .fromTo(".cb-line", { scale: 1.55 }, { scale: 1, duration: 0.55, ease: "power2.inOut" }, 0)
          .to(n, { v: FLAGGED, duration: 0.55, ease: "power1.in", onUpdate: () => { num.textContent = String(Math.round(n.v)); } }, 0)
          .from(".cb-of", { yPercent: 40, filter: "blur(14px)", duration: 0.25, ease: "rio-rise" }, 0.3)
          .from(".cb-under", { yPercent: 40, duration: 0.25, ease: "rio-rise" }, 0.5)
          .to({}, { duration: 0.25 }, 0.75);
        return;
      }
      gsap.timeline({ scrollTrigger: { trigger: el, start: "top 70%", once: true } })
        .add(() => { countUp(num, { duration: 1.4 }); }, 0)
        .from(".cb-of", { yPercent: 40, filter: "blur(12px)", duration: 0.9, ease: "rio-rise" }, 0.25);
      gsap.to(".cb-line", { xPercent: -6, ease: "none", scrollTrigger: { trigger: el, start: "top bottom", end: "bottom top", scrub: true } });
    }, el);
    return () => { ctx.revert(); document.documentElement.classList.remove("on-dark"); };
  }, [wide]);

  return (
    <section ref={root} className="cb" data-dark aria-labelledby="cb-title">
      <h2 id="cb-title" className="sr-only">
        {FLAGGED} of {FOUND} math expressions my detector found in New York&rsquo;s six released 2023 tests were stored out of order with no spoken label
      </h2>
      <div className="cb-fit" aria-hidden="true">
        <p className="cb-line">
          <span className="cb-num" data-count={FLAGGED}>{FLAGGED}</span>
          <span className="cb-of">of {FOUND}</span>
        </p>
      </div>
      <div className="cb-under">
        <p className="cb-say">
          math expressions my detector found in New York&rsquo;s released 2023 tests, grades 3 to 8, were stored out of order, with no spoken label.
        </p>
        <p className="cb-src">
          <span className="cb-src-k">Source</span>
          My own run of my detector on the six PDFs, with 10 page crops checked by eye in each file. These are the
          detector&rsquo;s counts, not a measure of everything it might miss, and not a test with a screen reader.{" "}
          <a href="/how/#counted">How I counted</a>
        </p>
      </div>
    </section>
  );
}
