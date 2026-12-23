"use client";
import { forwardRef, useEffect, useRef, useState } from "react";
import { SplitText } from "gsap/SplitText";
import { EASE, INTRO_DONE_EVENT, introAllowed, setupGsap } from "@/lib/motion/gsap";

export interface HeroProps {
  onFile: (file: File, from: DOMRect | null) => void;
  onSample: (from: DOMRect | null) => void;
  /** the visitor moved toward the tool: start loading the reader */
  onIntent: () => void;
  dragging: boolean;
}

/** The first screen: one huge line, "Drop a worksheet.", with the page itself sitting inside it as the drop target. */
export const Hero = forwardRef<HTMLButtonElement, HeroProps>(function Hero({ onFile, onSample, onIntent, dragging }, tileRef) {
  const input = useRef<HTMLInputElement>(null);
  const head = useRef<HTMLDivElement>(null);
  const localTile = useRef<HTMLButtonElement | null>(null);
  const [wide, setWide] = useState(true);

  useEffect(() => {
    const mq = window.matchMedia("(min-width: 700px)");
    const set = () => setWide(mq.matches);
    set();
    mq.addEventListener("change", set);
    return () => mq.removeEventListener("change", set);
  }, []);

  // the load: letters rise up out of their own line (each word clips them), then the page opens inside the line (transform and clip only, never opacity)
  useEffect(() => {
    const el = head.current;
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
    const words = [...el.querySelectorAll<HTMLElement>("[data-split]")];
    const splits = words.map((w) => SplitText.create(w, { type: "chars", aria: "none" }));
    const tl = g.timeline({ delay: 0.05, onComplete: done });
    tl.from(splits.flatMap((s) => s.chars), {
      yPercent: 140,
      duration: 0.7,
      ease: EASE.rise,
      stagger: 0.028,
      clearProps: "transform",
    });
    const tile = localTile.current;
    if (tile) {
      tl.from(tile, { clipPath: "inset(48% 50% 48% 50% round 0.14em)", rotate: -4, duration: 0.95, ease: EASE.rise, clearProps: "clipPath,rotate" }, 0.25);
      tl.from(tile.querySelectorAll("[data-tile-in]"), { yPercent: 120, duration: 0.6, ease: EASE.out, stagger: 0.06, clearProps: "transform" }, 0.85);
    }
    html.classList.remove("mw"); // from() has set the start state, so the pieces can show now
    return () => {
      tl.kill();
      splits.forEach((s) => s.revert());
    };
  }, []);

  const pick = () => {
    onIntent();
    input.current?.click();
  };

  return (
    <section className="pl-hero" aria-labelledby="pl-title" data-testid="hero">
      <h1 id="pl-title" className="sr-only">
        Drop a worksheet.
      </h1>
      <div ref={head} className="pl-head" onPointerMove={onIntent} onTouchStart={onIntent}>
        <div className="pl-row1">
          <span aria-hidden="true" data-split data-intro>
            Drop
          </span>
          <button
            ref={(node) => {
              localTile.current = node;
              if (typeof tileRef === "function") tileRef(node);
              else if (tileRef) tileRef.current = node;
            }}
            type="button"
            className="pl-tile"
            data-over={dragging || undefined}
            data-intro
            onClick={pick}
            onFocus={onIntent}
            data-testid="choose"
          >
            <span className="pl-tile-sheet" aria-hidden="true">
              <span className="pl-tile-frac" data-tile-in>
                <span>4</span>
                <span className="pl-tile-bar" />
                <span>4</span>
              </span>
            </span>
            <span className="pl-tile-label" data-tile-in>
              {dragging ? "Let go to read it" : wide ? "Choose a PDF, or drop it anywhere" : "Choose a PDF"}
            </span>
          </button>
          <span aria-hidden="true" data-split data-intro>
            a
          </span>
        </div>
        <div className="pl-row2" aria-hidden="true" data-split data-intro>
          worksheet.
        </div>
      </div>
      <p className="pl-sample-line" data-intro>
        <button type="button" className="pl-quiet" onClick={(e) => onSample(localTile.current?.getBoundingClientRect() ?? e.currentTarget.getBoundingClientRect())} onPointerEnter={onIntent} onFocus={onIntent} data-testid="sample">
          or try New York&apos;s 2023 Grade 3 test page
        </button>
      </p>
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
          if (f) onFile(f, localTile.current?.getBoundingClientRect() ?? null);
          e.target.value = "";
        }}
      />
    </section>
  );
});
