"use client";
import { useEffect, useRef, useState } from "react";
import { FILE_SAYS, FIXED_SAYS, sayLines } from "@/lib/hear";
import { fileWordAt, fixedGroupAt } from "@/lib/q16-order";
import { ButtonIcon } from "@/components/Icon";
import { FilePanel, SeenPanel } from "./Q16Rows";

/** The real Question 16: the printed page on the left, what the PDF keeps on the right. One button changes the right side
 *  into the fixed one, row by row: the loose tiles slide together and become the words (plain CSS in home.css). Nothing here listens to scrolling. */
export function QuestionScene() {
  const [fixed, setFixed] = useState(false);
  /** The character the voice is on, or null while it is quiet. */
  const [char, setChar] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const stop = useRef<(() => void) | null>(null);
  useEffect(() => () => stop.current?.(), []);

  /** On a phone the card that changes is under the buttons, so a press brings all of it on screen. Beside each other, nothing moves. */
  const cards = useRef<HTMLDivElement>(null);
  const bringUp = () => {
    if (!window.matchMedia("(max-width: 1023px)").matches) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    cards.current?.lastElementChild?.scrollIntoView({ block: "nearest", behavior: still ? "instant" : "smooth" });
  };

  const flip = () => {
    stop.current?.(); // the voice was reading the other side
    setFixed(!fixed);
    bringUp();
  };
  const hear = () => {
    if (playing) {
      stop.current?.();
      return;
    }
    setPlaying(true);
    bringUp();
    stop.current = sayLines([{ text: fixed ? FIXED_SAYS : FILE_SAYS, onWord: setChar }], () => {
      stop.current = null;
      setPlaying(false);
      setChar(null);
    });
  };

  return (
    <section className="qs field-deep on-deep" data-part={fixed ? "fixed" : "file"} aria-labelledby="qs-title" data-testid="question">
      <div className="wrap">
        <div className="qs-head">
          <h2 id="qs-title" className="h2">
            <span>The page looks fine.</span>{" "}
            <span className="swap" data-longest="Now the file does too.">
              <span>{fixed ? "Now the file does too." : "The file doesn’t."}</span>
            </span>
          </h2>
          <div className="qs-do">
            <button type="button" className="btn light" data-testid="show-fix" onClick={flip}>
              <span className="swap" data-longest="Show it broken">
                <span>{fixed ? "Show it broken" : "Show the fix"}</span>
              </span>{" "}
              <ButtonIcon name={fixed ? "back" : "arrow"} />
            </button>
            <button type="button" className="btn-soft hear" data-testid="hear-it" onClick={hear}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                {playing ? <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" /> : <path d="M7 4.6v14.8L19.4 12z" fill="currentColor" />}
              </svg>
              {playing ? "Stop" : "Hear it"}
            </button>
          </div>
        </div>
        <div className="two" ref={cards}>
          <SeenPanel />
          <FilePanel fixed={fixed} now={fixed || char === null ? null : fileWordAt(char)} lit={fixed && char !== null ? fixedGroupAt(char) : -1} />
        </div>
        <p className="qs-checked" data-testid="q16-checked">Checked in Preview: VoiceOver gives &ldquo;four fourths&rdquo;.</p>
      </div>
    </section>
  );
}
