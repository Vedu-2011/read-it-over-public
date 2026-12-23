"use client";
import { useEffect, useRef } from "react";
import { SplitText } from "gsap/SplitText";
import { EASE, INTRO_DONE_EVENT, introAllowed, setupGsap } from "@/lib/motion/gsap";
import { CANT_YET, STAYS } from "./copy";
import { Preview } from "./Preview";
import { Steps } from "./Steps";

export interface HeroProps {
  onFile: (file: File) => void;
  onSample: () => void;
  /** the visitor moved toward the tool: start loading the reader */
  onIntent: () => void;
  dragging: boolean;
}

/** The first screen is the tool itself: a place for the PDF, a sample that plays at once, and one real result. */
export function Hero({ onFile, onSample, onIntent, dragging }: HeroProps) {
  const input = useRef<HTMLInputElement>(null);
  const root = useRef<HTMLElement>(null);

  // the load: the heading rises word by word, the drop area opens, the result slides up beside it (transform and clip only, never opacity)
  useEffect(() => {
    const el = root.current;
    const html = document.documentElement;
    const done = () => {
      html.classList.remove("mw");
      window.dispatchEvent(new Event(INTRO_DONE_EVENT));
    };
    if (!el || !introAllowed()) {
      done();
      return;
    }
    const g = setupGsap();
    const split = SplitText.create(el.querySelector("h1"), { type: "words", mask: "words", aria: "none" });
    const tl = g.timeline({
      onComplete: () => {
        split.revert();
        done();
      },
    });
    tl.from(split.words, { yPercent: 110, duration: 0.6, ease: EASE.rise, stagger: 0.035 });
    tl.from(el.querySelector(".pl-well"), { clipPath: "inset(0% 0% 100% 0% round 14px)", duration: 0.7, ease: EASE.rise, clearProps: "clipPath" }, 0.12);
    tl.from(el.querySelector(".pl-show"), { y: 56, duration: 0.7, ease: EASE.out, clearProps: "transform" }, 0.24);
    html.classList.remove("mw"); // from() has set the start state, so the pieces can show now
    return () => {
      tl.kill();
      split.revert();
    };
  }, []);

  return (
    <section ref={root} className="pl-hero" aria-labelledby="pl-title" data-testid="hero" onPointerMove={onIntent} onTouchStart={onIntent}>
      <div className="pl-intro">
        <h1 id="pl-title" data-intro>
          Fix the math in a worksheet PDF
        </h1>
        <p>For teachers whose students use screen readers: it writes each fraction, power and root into the PDF as words.</p>
      </div>
      <Steps at={1} />
      <div className="pl-tool">
        <div className="pl-well" data-over={dragging || undefined} data-intro data-testid="drop-area">
          <p className="pl-well-say">{dragging ? "Let go to read it" : "Drop a worksheet PDF here"}</p>
          <div className="pl-well-actions">
            <button
              type="button"
              className="pl-go"
              onClick={() => {
                onIntent();
                input.current?.click();
              }}
              onFocus={onIntent}
              data-testid="choose"
            >
              <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
                <path d="M12 16V5m0 0L7.5 9.5M12 5l4.5 4.5M5 19h14" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              Choose a PDF
            </button>
            <button type="button" className="pl-go pl-go-sample" onClick={onSample} onPointerEnter={onIntent} onFocus={onIntent} data-testid="sample">
              <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
                <path d="M7 4.6v14.8L19.4 12z" fill="currentColor" />
              </svg>
              <span>
                Try New York’s 2023 Grade 3 test page<span className="sr-only">, plays out loud</span>
              </span>
            </button>
          </div>
        </div>
        <Preview />
        <p className="pl-limits" data-testid="limits">
          {STAYS} {CANT_YET}
        </p>
      </div>
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        data-testid="file-input"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onFile(f);
          e.target.value = "";
        }}
      />
    </section>
  );
}
