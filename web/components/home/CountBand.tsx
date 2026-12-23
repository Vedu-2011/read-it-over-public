"use client";
import { useEffect, useRef } from "react";
import numbers from "@/data/evidence-numbers.json";
import { PIN_QUERY, useWide } from "@/lib/motion/useWide";
import { cubicOut, mix, prefersReducedMotion, smooth, span, tween } from "@/lib/motion/env";
import { scrubSection } from "@/lib/motion/load";
import { useTone } from "@/lib/motion/useTone";

/** From data/HOW-COMMON.md, checked by tests/unit/evidence-numbers.test.ts. */
const { nyFlagged: FLAGGED, nyFound: FOUND } = numbers.common;
const COUNT_ENDS = 0.4;
const PHONE_COUNT_S = 1.4;
/** While it counts, the number alone fills the screen. */
const BIG = 2.9;

/** Scroll three: how common this is. One number, full width, on cobalt, with its source beside it. */
export function CountBand() {
  const root = useRef<HTMLElement>(null);
  const pinned = useWide(PIN_QUERY);
  useTone(root, "cobalt");

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion()) return;
    const num = el.querySelector<HTMLElement>("[data-count]")!;
    const finish = () => { num.textContent = String(FLAGGED); };
    if (pinned) {
      // the band holds still while scrolling counts every flagged expression, one by one
      const line = el.querySelector<HTMLElement>(".cb-line")!;
      const of = el.querySelector<HTMLElement>(".cb-of")!;
      const under = el.querySelector<HTMLElement>(".cb-under")!;
      const LOW = window.matchMedia("(max-aspect-ratio: 1/1)").matches ? 14 : 0;
      const unscrub = scrubSection(el, 0.4, (p) => {
        const t = span(p, 0, COUNT_ENDS);
        num.textContent = String(Math.round(FLAGGED * t ** 1.3));
        line.style.transform = `translateY(${mix(LOW, 0, smooth(span(p, 0.34, 0.66)))}svh) scale(${mix(BIG, 1, smooth(span(p, 0.34, 0.66)))})`;
        of.style.transform = `translateY(${mix(130, 0, cubicOut(span(p, 0.52, 0.72)))}%)`;
        under.style.transform = `translateY(${mix(78, 0, cubicOut(span(p, 0.56, 0.82)))}vh)`;
      });
      return () => {
        unscrub();
        finish();
        [line, of, under].forEach((n) => { n.style.transform = ""; });
      };
    }
    let stop: (() => void) | null = null;
    const io = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return;
      io.disconnect();
      stop = tween(PHONE_COUNT_S, cubicOut, (v) => { num.textContent = String(Math.round(FLAGGED * v)); });
    }, { rootMargin: "0px 0px -30% 0px" });
    io.observe(el);
    return () => { io.disconnect(); stop?.(); finish(); };
  }, [pinned]);

  return (
    <section ref={root} className="cb" aria-labelledby="cb-title">
      <div className="cb-pin">
        <h2 id="cb-title" className="sr-only">
          {FLAGGED} of {FOUND} math expressions my detector found in New York&rsquo;s six released 2023 tests were stored out of order with no spoken label
        </h2>
        <div className="cb-fit" aria-hidden="true">
          <p className="cb-line">
            <span className="cb-num" data-count={FLAGGED}>{FLAGGED}</span>
            <span className="cb-clip"><span className="cb-of">of {FOUND}</span></span>
          </p>
        </div>
        <div className="cb-under">
          <p className="cb-say">
            math expressions my detector found in New York&rsquo;s released 2023 tests, grades 3 to 8, were stored out of order, with no spoken label.
          </p>
          <p className="cb-src">
            <b>Source.</b> My own run of my detector on the six PDFs, with 10 page crops from each file looked at by an AI agent. These are the
            detector&rsquo;s counts, not a measure of everything it might miss, and not a test with a screen reader.{" "}
            <a href="/how/#counted">How I counted</a>
          </p>
        </div>
      </div>
    </section>
  );
}
