"use client";
import Link from "next/link";
import type { CSSProperties } from "react";
import { ButtonIcon } from "@/components/Icon";
import { MathFrac } from "@/components/MathFrac";
import { leaveSample } from "@/lib/handoff";
import { FOUND } from "@/lib/q16-scene";

const [STEM, ...CHOICES] = FOUND;
const STEM_WORDS = "Which fraction is equivalent to".split(" ");

/** First screen: what it does, for whom, one button, and Question 16 being read out loud, once, in pictures only.
 *  The reading is plain CSS (home.css) and ends in the finished state. The blue words are what the voice would say: a screen
 *  reader already reads the fraction itself, so they are left out for it. */
export function Hero() {
  return (
    <section className="hero wrap" aria-labelledby="hero-title">
      <div className="hero-say">
        <h1 id="hero-title" className="h1">
          <span>Math you</span> <span>can hear.</span>
        </h1>
        <p className="lead">Helps teachers write the math into worksheet PDFs as words, for blind and low-vision students.</p>
        <div className="hero-do">
          <Link href="/fix/#sample" onNavigate={leaveSample} className="btn" data-testid="try-sample">
            Try a sample worksheet <ButtonIcon name="arrow" />
          </Link>
          <a href="#own" className="ghost" data-testid="own-link">Use your own PDF</a>
        </div>
      </div>
      <div className="stage" data-testid="hero-card">
        <div className="paper">
          <div className="q">
            <span className="num">16</span>
            <p>
              {STEM_WORDS.map((w, k) => <span key={w}><span className="w" style={{ "--k": k } as CSSProperties}>{w}</span> </span>)}
              <span className="whole"><span className="fr"><MathFrac n={STEM.n} d={STEM.d} /></span> ?</span>
              <span className="say big" aria-hidden="true"><span className="bars"><i /><i /><i /><i /><i /></span>{STEM.words}</span>
            </p>
          </div>
          <ul className="ans" role="list">
            {CHOICES.map((c) => (
              <li key={c.choice}><b>{c.choice}</b> <span className="fr"><MathFrac n={c.n} d={c.d} /></span> <span className="say" aria-hidden="true">{c.words}</span></li>
            ))}
          </ul>
          <p className="from">New York State, Grade 3 math test, 2023</p>
        </div>
      </div>
    </section>
  );
}
