"use client";
import { useEffect, useRef, useState } from "react";
import { FILE_SAYS, FIXED_SAYS } from "@/lib/hear";
import { ORDER, UNIT, fileWordAt, fixedGroupAt, type OrderMark } from "@/lib/q16-order";
import { PlayButton } from "./PlayButton";
import { Q16Page } from "./Q16Page";

/** The stored order in lines a phone can show: the question, then "? 4 4", then each choice. */
const ROWS: OrderMark[][] = [[0, 2], [2, 5], [5, 8], [8, 11], [11, 14], [14, 17], [17, 20]].map(([a, b]) => ORDER.slice(a, b));
const STEM_TOP_PT = 301.3;
const GAP_PT = { stem: 3.4, math: 2.6 };

/** Marks side by side in stored order, in points: where each one goes and how big the line is. */
function layRow(marks: OrderMark[]) {
  const stem = marks[0].stem;
  const gap = stem ? GAP_PT.stem : GAP_PT.math;
  let x = 0;
  const placed = marks.map((m) => {
    const dx = x - m.box[0];
    x += m.box[2] - m.box[0] + gap;
    return { m, dx, dy: -(stem ? STEM_TOP_PT : m.box[1]) };
  });
  return { placed, width: x - gap, height: stem ? 12 : 9.4 };
}
const LINES = ROWS.map(layRow);

/** One line of the real printed marks, as one drawing that fills the width it is given. */
function MarkRow({ line, now }: { line: (typeof LINES)[number]; now: number }) {
  const { placed, width, height } = line;
  return (
    <svg className="qr-row" viewBox={`0 0 ${width.toFixed(2)} ${height}`} aria-hidden="true">
      {placed.map(({ m, dx, dy }) => (
        <path
          key={m.id}
          d={m.d}
          fillRule="evenodd"
          className={`${m.id === "q" ? "is-q" : ""} ${ORDER.indexOf(m) <= now ? "is-said" : ""}`}
          transform={`translate(${dx.toFixed(2)} ${dy.toFixed(2)}) scale(${1 / UNIT})`}
        />
      ))}
    </svg>
  );
}

export function StoredRows() {
  const [now, setNow] = useState<number | null>(null);
  const box = useRef<HTMLDivElement>(null);
  // the warm glow at the screen edges goes out while this dark half holds the middle of the screen
  useEffect(() => {
    const html = document.documentElement;
    let dark = false;
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting === dark) return;
      dark = e.isIntersecting;
      html.classList.toggle("on-dark", dark);
    }, { rootMargin: "-50% 0px -50% 0px" });
    io.observe(box.current!);
    return () => { io.disconnect(); if (dark) html.classList.remove("on-dark"); };
  }, []);
  return (
    <div ref={box} className="qs-half qs-half-file">
      <p className="qs-h-s" aria-hidden="true">This is what the file says.</p>
      <div className="qr" data-playing={now !== null}>
        {LINES.map((l) => <MarkRow key={l.placed[0].m.id} line={l} now={now ?? ORDER.length} />)}
      </div>
      <PlayButton text={FILE_SAYS} label="Hear what the file says" tone="dark" testId="hear-file" onWord={(c) => setNow(c === null ? null : fileWordAt(c))} />
      <p className="qs-kicker-s">Question 16 · New York&rsquo;s 2023 grade 3 math test, page 9</p>
    </div>
  );
}

export function FixedRows() {
  const [group, setGroup] = useState(-1);
  return (
    <div className="qs-half qs-half-fixed">
      <p className="qs-h-s" aria-hidden="true">This is what it should say.</p>
      <Q16Page labels lit={group} className="qs-s-page" />
      <PlayButton text={FIXED_SAYS} label="Hear what it should say" tone="cobalt" testId="hear-fixed" onWord={(c) => setGroup(c === null ? -1 : fixedGroupAt(c))} />
    </div>
  );
}
