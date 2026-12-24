"use client";
import { useRef } from "react";
import numbers from "@/data/evidence-numbers.json";
import { useTone } from "@/lib/motion/useTone";

/** From data/HOW-COMMON.md, checked by tests/unit/evidence-numbers.test.ts. */
const { nyFlagged: FLAGGED, nyFound: FOUND } = numbers.common;

/** Scroll three: how common this is. The whole number and what it counts are there from the first look: nothing counts up. */
export function CountBand() {
  const root = useRef<HTMLElement>(null);
  useTone(root, "cobalt");
  return (
    <section ref={root} className="cb" aria-labelledby="cb-title">
      <h2 id="cb-title" className="sr-only">
        {FLAGGED} of {FOUND} math expressions my detector found in New York&rsquo;s six released 2023 tests were stored out of order with no spoken label
      </h2>
      <p className="cb-not">Not just that question.</p>
      <div className="cb-fit" aria-hidden="true">
        <p className="cb-line"><span className="cb-num">{FLAGGED}</span> <span className="cb-of">of {FOUND}</span></p>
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
    </section>
  );
}
