"use client";
import Link from "next/link";
import { MathFrac } from "@/components/MathFrac";
import { leaveSample } from "@/lib/handoff";

/** First screen: what it does, for whom, one button, and one still card with the real change it makes. */
export function Hero() {
  return (
    <section className="hero" aria-labelledby="hero-title">
      <div className="hero-say">
        <h1 id="hero-title">
          <span>Math you</span> <span>can hear.</span>
        </h1>
        <p className="mid">Helps teachers fix worksheet PDFs, so blind students can hear the math.</p>
        <Link href="/fix/#sample" onNavigate={leaveSample} className="go" data-testid="try-sample">
          Try a sample worksheet
        </Link>
      </div>
      <div className="hero-card mid" data-testid="hero-card">
        <p>Which fraction is equivalent <span className="whole">to <MathFrac n="4" d="4" /> ?</span></p>
        <p>The PDF stores: equivalent to <b className="is-broken whole">? 4 4</b></p>
        <p>Fixed: equivalent to <span className="whole"><b className="is-fixed">four fourths</b>?</span></p>
      </div>
    </section>
  );
}
