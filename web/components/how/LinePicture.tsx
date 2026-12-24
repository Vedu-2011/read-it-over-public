import story from "@/data/how-story.json";
import shapes from "@/lib/how-shapes.json";

/* Still pictures of one printed line (New York 2023 grade 8, Question 20, choice A), drawn with its own outlines from the PDF.
   Coordinates are the page's, in hundredths of a point. */

interface Mark { i: number; ch: string; score: number; math: boolean }
interface Shape { d: string; box: number[] }

const S = story.story;
const MARKS = (S.marks as Mark[]).filter((m) => m.math);
const SHAPES = shapes.story.marks as unknown as Record<string, Shape>;
const BAR = shapes.story.rest[0] as unknown as Shape;
const box = (i: number) => SHAPES[String(i)].box;

const FRACTION = S.expr.tree.c.find((c) => c.t === "frac") as unknown as { n: { g: number[] }; d: { g: number[] } };
const TOP = FRACTION.n.g[0];
const BOTTOM = FRACTION.d.g[0];
const inFraction = (i: number) => i === TOP || i === BOTTOM;
/** The x of "x-intercept", in the sentence above this line. */
const WORD_X = (S.marks as Mark[]).find((m) => m.ch === "x" && !m.math)!;

export const CUT = S.finderCut;
export const WORD_X_SCORE = WORD_X.score.toFixed(2);
export const COPIED = S.expr.pdfiumText.replace(/\s+/g, " ").trim();
export const SPEECH = S.fixed.alt;

/* the 5 at the end of the line stands on the same printed line as the y, so its foot is the foot of a row */
const LINE = box(MARKS.find((m) => m.ch === "5" && !inFraction(m.i))!.i)[3];
const GAP = 620;

const place = (m: Mark, k: number) => {
  const b = box(m.i);
  const left = MARKS.slice(0, k).reduce((w, n) => w + box(n.i)[2] - box(n.i)[0] + GAP, 0);
  const wide = b[2] - b[0];
  return { ...m, d: SHAPES[String(m.i)].d, dx: left - b[0], dy: inFraction(m.i) ? LINE - b[3] : 0, mid: left + wide / 2, end: left + wide };
};
const ROW = MARKS.map(place);

/** The marks one after another in the order the file stores them, with or without the finder's scores. */
export function StoredRow({ scores }: { scores?: boolean }) {
  return (
    <svg viewBox={`-160 ${LINE - 900} ${ROW[ROW.length - 1].end + 320} ${scores ? 1750 : 1280}`} aria-hidden="true">
      {ROW.map((m) => (
        <g key={m.i}>
          <path d={m.d} transform={`translate(${m.dx} ${m.dy})`} className={scores ? "ln-found" : inFraction(m.i) ? "ln-broken" : undefined} />
          {scores && <text x={m.mid} y={LINE + 780} textAnchor="middle">{m.score.toFixed(2)}</text>}
        </g>
      ))}
    </svg>
  );
}

/** The line as the page prints it. `swapped` puts the 9 and the 5 in each other's place. */
export function PrintedLine({ swapped }: { swapped?: boolean }) {
  const shift = box(BOTTOM)[3] - box(TOP)[3];
  const dy = (i: number) => (!swapped ? 0 : i === TOP ? shift : i === BOTTOM ? -shift : 0);
  const [x0, x1] = [Math.min(...MARKS.map((m) => box(m.i)[0])), Math.max(...MARKS.map((m) => box(m.i)[2]))];
  const [y0, y1] = [box(TOP)[1], box(BOTTOM)[3]];
  const look = swapped ? "ln-broken" : "ln-found";
  return (
    <svg viewBox={`${x0 - 60} ${y0 - 60} ${x1 - x0 + 120} ${y1 - y0 + 120}`} aria-hidden="true">
      {MARKS.map((m) => (
        <path key={m.i} d={SHAPES[String(m.i)].d} transform={`translate(0 ${dy(m.i)})`} className={inFraction(m.i) ? look : undefined} />
      ))}
      <path d={BAR.d} className={look} />
    </svg>
  );
}
