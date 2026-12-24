"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { HERO_AFTER, HERO_BEFORE, sayLines } from "@/lib/hear";
import { BARS, ORDER, UNIT } from "@/lib/q16-order";

type Phase = "idle" | "before" | "after";

/** The stem of Question 16 as it is printed: these marks, plus the bar of its fraction. In the file's own order. */
const STEM = ORDER.filter((m) => m.stem || m.id === "q" || m.group === 0);
/** Answer choices A to D, printed under it: a wide card has room to show where the question goes on. */
const REST = ["A", "B", "C", "D"].map((letter, i) => ({ letter, marks: ORDER.filter((m) => m.id === letter || m.group === i + 1), bar: BARS[i + 1] }));
const PRINTED = STEM.filter((m) => m.stem).length; // the words before the "?"
const PAD = 2.4;
const X0 = Math.min(...STEM.map((m) => m.box[0])) - PAD;
const Y0 = Math.min(...STEM.map((m) => m.box[1])) - PAD;
const W = Math.max(...STEM.map((m) => m.box[2])) + PAD - X0;
const H = Math.max(...STEM.map((m) => m.box[3])) + PAD - Y0;
/** "? 4 4": the pieces the file stores after the words, in the order it stores them. */
const STORED = STEM.slice(PRINTED).map((m) => m.text);
const wordAt = (text: string, char: number) => text.slice(0, char).split(" ").length - 1;

/** The result, before anyone adds a file: one real question, what its file says and what the fixed file says. */
export function Preview() {
  const [phase, setPhase] = useState<Phase>("idle");
  const [word, setWord] = useState(-1);
  const stop = useRef<(() => void) | null>(null);
  useEffect(() => () => stop.current?.(), []);

  const press = useCallback(() => {
    if (phase !== "idle") return stop.current?.();
    setPhase("before");
    setWord(-1);
    stop.current = sayLines(
      [
        { text: HERO_BEFORE, onWord: (c) => setWord(wordAt(HERO_BEFORE, c)) },
        {
          text: HERO_AFTER,
          onWord: (c) => {
            setPhase("after");
            setWord(wordAt(HERO_AFTER, c));
          },
        },
      ],
      () => {
        stop.current = null;
        setPhase("idle");
        setWord(-1);
      },
    );
  }, [phase]);

  // which printed marks the voice is on: one at a time in the file's order, or the whole fraction at once when it is fixed
  const lit = (i: number, group: number) => (phase === "before" ? word === i : phase === "after" && (word < PRINTED ? word === i : group === 0));

  return (
    <figure className="pl-show" data-phase={phase} data-testid="preview">
      <div className="pl-show-print">
        <svg viewBox={`${X0} ${Y0} ${W} ${H}`} role="img" aria-label="The question as printed: Which fraction is equivalent to 4 over 4, drawn as a fraction?">
          {STEM.map((m, i) => (
            <path key={m.id} d={m.d} transform={`scale(${1 / UNIT})`} data-lit={lit(i, m.group) || undefined} />
          ))}
          <rect x={BARS[0][0]} y={BARS[0][1]} width={BARS[0][2] - BARS[0][0]} height={BARS[0][3] - BARS[0][1]} data-lit={lit(-1, 0) || undefined} />
          {REST.map(({ letter, marks, bar }) => (
            <g key={letter} className="pl-show-choice" data-choice={letter}>
              {marks.map((m) => (
                <path key={m.id} d={m.d} transform={`scale(${1 / UNIT})`} />
              ))}
              <rect x={bar[0]} y={bar[1]} width={bar[2] - bar[0]} height={bar[3] - bar[1]} />
            </g>
          ))}
        </svg>
      </div>
      <div className="pl-show-pair">
        <p className="pl-show-was">
          <span className="pl-show-label">The file says</span>{" "}
          <span className="pl-show-big">
            {STORED.map((t, i) => (
              <span key={i} data-lit={(phase === "before" && word === PRINTED + i) || undefined}>
                {t}{" "}
              </span>
            ))}
          </span>
        </p>
        <p className="pl-show-now">
          <span className="pl-show-label">After Read It Over</span> <span className="pl-show-big">four fourths</span>
        </p>
      </div>
      <figcaption className="pl-show-foot">
        <button type="button" className="btn-soft pl-show-play" onClick={press} data-testid="preview-play">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
            {phase === "idle" ? <path d="M7 4.6v14.8L19.4 12z" fill="currentColor" /> : <path d="M6.5 5h4v14h-4zM13.5 5h4v14h-4z" fill="currentColor" />}
          </svg>
          {phase === "idle" ? "Hear both" : "Stop"}
        </button>
        <span>Question 16, New York 2023, Grade 3</span>
      </figcaption>
    </figure>
  );
}
