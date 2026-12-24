"use client";
import { useEffect, useRef, useState } from "react";
import { FILE_SAYS, FIXED_SAYS, sayLines } from "@/lib/hear";
import { fileWordAt, fixedGroupAt } from "@/lib/q16-order";
import { FilePanel, FixedPanel, SeenPanel } from "./Q16Rows";

/** The real Question 16: the printed page on the left, what the PDF keeps on the right. One button changes the right side
 *  into the fixed one, row by row (plain CSS in home.css). Nothing here listens to scrolling. */
export function QuestionScene() {
  const [fixed, setFixed] = useState(false);
  /** The character the voice is on, or null while it is quiet. */
  const [char, setChar] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const stop = useRef<(() => void) | null>(null);
  useEffect(() => () => stop.current?.(), []);

  const flip = () => {
    stop.current?.(); // the voice was reading the other side
    setFixed(!fixed);
  };
  const hear = () => {
    if (playing) {
      stop.current?.();
      return;
    }
    setPlaying(true);
    stop.current = sayLines([{ text: fixed ? FIXED_SAYS : FILE_SAYS, onWord: setChar }], () => {
      stop.current = null;
      setPlaying(false);
      setChar(null);
    });
  };

  return (
    <section className="qs" data-part={fixed ? "fixed" : "file"} aria-labelledby="qs-title" data-testid="question">
      <h2 id="qs-title" className="sr-only">A real test question, before and after</h2>
      <div className="qs-panels">
        <SeenPanel />
        <FilePanel now={fixed || char === null ? null : fileWordAt(char)} />
        <FixedPanel lit={fixed && char !== null ? fixedGroupAt(char) : -1} />
      </div>
      <div className="qs-do">
        <button type="button" className={fixed ? "quiet" : "go"} data-testid="show-fix" onClick={flip}>
          {fixed ? "Show it broken" : "Show the fix"}
        </button>
        <button type="button" className="hear" data-testid="hear-it" onClick={hear}>
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
            {playing ? <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" /> : <path d="M7 4.6v14.8L19.4 12z" fill="currentColor" />}
          </svg>
          {playing ? "Stop" : "Hear it"}
        </button>
        <p>From New York’s 2023 grade 3 test</p>
      </div>
    </section>
  );
}
