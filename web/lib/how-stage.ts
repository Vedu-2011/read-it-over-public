import data from "@/data/how-story.json";
import shapes from "@/lib/how-shapes.json";

/* Where every printed mark of one real expression sits at each beat of the /how story. The outlines are the page's own
   (lib/how-shapes.json, traced by scripts/trace-marks.py); the order, scores and tree are the engine's (data/how-story.json). */

type Box4 = [number, number, number, number];
interface Shape { box: number[]; d: string }
interface TreeNode { t: string; v?: string; g?: number[]; c?: TreeNode[]; n?: TreeNode; d?: TreeNode }
interface Mark { i: number; ch: string; score: number | null; math: boolean }
export interface Story {
  source: string;
  marks: Mark[];
  finderCut: number;
  expr: { glyphs: number[]; tree: TreeNode; speech: string; stored: string; pdfiumText: string };
  check: { wrong: { problems: string[]; speech: string } };
  fixed: { alt: string; mcids: number[]; formulasOnPage: number; formulasInFile: number };
}
export const S = data.story as unknown as Story;

export type Beat = 0 | 1 | 2 | 3 | 4;
export const BEATS: Beat[] = [0, 1, 2, 3, 4];

const paths = shapes.story.marks as unknown as Record<string, Shape>;
const barShape = shapes.story.rest[0] as Shape;
const boxOf = (i: number) => paths[i].box as Box4;

/** The drawing's own units are hundredths of a PDF point. */
export const VIEW = { w: 6900, h: 2700 };
const ROW_W = 6560;
const ROW_GAP = 190;
const ROW_Y = 600;
const PHONE_ROWS_Y = [100, 3300];
const PHONE_PER_ROW = 4;
const PHONE_GAP = 420;
const SCORE_DROP = 660; // clear of the y's tail
const PHONE_SCORE_DROP = [1060, 660];
const WORD = { scale: 0.62, y: 2560, phoneY: 7100 };

const ids = [...S.expr.glyphs].sort((a, b) => a - b);
const byId = new Map(S.marks.map((m) => [m.i, m]));
const frac = (S.expr.tree.c ?? []).find((n) => n.t === "frac")!;
const top = frac.n!.g![0];
const bottom = frac.d!.g![0];
const isFrac = (i: number) => i === top || i === bottom;

const width = (b: Box4) => b[2] - b[0];
const midX = (b: Box4) => (b[0] + b[2]) / 2;
const midY = (b: Box4) => (b[1] + b[3]) / 2;
/** The line the main row stands on: the foot of its own digit. */
const lineOf = (() => {
  const digit = ids.find((i) => !isFrac(i) && /\d/.test(byId.get(i)!.ch))!;
  return boxOf(digit)[3];
})();
const footOf = (i: number) => (isFrac(i) ? boxOf(i)[3] : lineOf);

const whole = [...ids.map(boxOf), barShape.box as Box4].reduce<Box4>(
  (a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])],
  [Infinity, Infinity, -Infinity, -Infinity],
);
const HOME = { scale: ROW_W / width(whole), x: midX(whole), y: midY(whole) };

const put = (x: number, y: number, s: number) => `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${s.toFixed(4)})`;
/** Centre a mark's box on a spot; the vertical spot is where its printed line goes. */
const stand = (i: number, cx: number, line: number, s: number) => put(cx - midX(boxOf(i)) * s, line - footOf(i) * s, s);
const home = put(VIEW.w / 2 - HOME.x * HOME.scale, VIEW.h / 2 - HOME.y * HOME.scale, HOME.scale);

/* On a phone the equation stands on two lines, "− 5" under the first minus, so its marks can be bigger. */
const PHONE_MARGIN = 320;
const PHONE_FRACTION_Y = 2250;
const PHONE_TAIL_Y = 4950;
const leftToRight = [...ids].sort((a, b) => midX(boxOf(a)) - midX(boxOf(b)));
const tail = leftToRight.slice(-2);
const firstLine = leftToRight.slice(0, -2).map(boxOf);
const firstLeft = Math.min(...firstLine.map((b) => b[0]));
const PHONE_S = (VIEW.w - 2 * PHONE_MARGIN) / (Math.max(...firstLine.map((b) => b[2])) - firstLeft);
const minusLeft = boxOf(ids.find((i) => byId.get(i)!.ch === byId.get(tail[0])!.ch)!)[0];
const phoneX = (x: number) => PHONE_MARGIN + (x - firstLeft) * PHONE_S;
const homePhone = put(phoneX(0), PHONE_FRACTION_Y - HOME.y * PHONE_S, PHONE_S);
const tailPhone = put(phoneX(minusLeft) - boxOf(tail[0])[0] * PHONE_S, PHONE_TAIL_Y - HOME.y * PHONE_S, PHONE_S);

/** One row, in stored order, packed to an exact width. Returns the centre of each mark. */
function pack(row: number[], gap: number) {
  const ink = row.reduce((n, i) => n + width(boxOf(i)), 0);
  const scale = (ROW_W - gap * (row.length - 1)) / ink;
  let x = (VIEW.w - ROW_W) / 2;
  const at = row.map((i) => {
    const c = x + (width(boxOf(i)) * scale) / 2;
    x += width(boxOf(i)) * scale + gap;
    return c;
  });
  return { scale, at };
}
const oneRow = pack(ids, ROW_GAP);
const phoneRows = [ids.slice(0, PHONE_PER_ROW), ids.slice(PHONE_PER_ROW)].map((r) => pack(r, PHONE_GAP));
const phoneScale = Math.min(...phoneRows.map((r) => r.scale), 1.95);

const TALLEST = 800; // a printed digit, foot to top
export interface StageMark { i: number; ch: string; d: string; frac: boolean; row: string; rowPhone: string; home: string; homePhone: string; swapped: string; swappedPhone: string; score: string; scoreAt: string; scoreAtPhone: string }
export const MARKS: StageMark[] = ids.map((i, k) => {
  const r = Math.floor(k / PHONE_PER_ROW);
  const spotX = VIEW.w / 2 + (k % PHONE_PER_ROW - (PHONE_PER_ROW - 1) / 2) * (VIEW.w / PHONE_PER_ROW) * 0.94;
  const line = ROW_Y + (TALLEST * oneRow.scale) / 2;
  const phoneLine = PHONE_ROWS_Y[r] + (TALLEST * phoneScale) / 2;
  const other = i === top ? bottom : top;
  const m = byId.get(i)!;
  return {
    i, ch: m.ch, d: paths[i].d, frac: isFrac(i),
    row: stand(i, oneRow.at[k], line, oneRow.scale),
    rowPhone: stand(i, spotX, phoneLine, phoneScale),
    home,
    homePhone: tail.includes(i) ? tailPhone : homePhone,
    swapped: isFrac(i)
      ? put(VIEW.w / 2 + (midX(boxOf(other)) - HOME.x - midX(boxOf(i))) * HOME.scale, VIEW.h / 2 + (midY(boxOf(other)) - HOME.y - midY(boxOf(i))) * HOME.scale, HOME.scale)
      : home,
    swappedPhone: isFrac(i)
      ? put(phoneX(midX(boxOf(other))) - midX(boxOf(i)) * PHONE_S, PHONE_FRACTION_Y + (midY(boxOf(other)) - HOME.y - midY(boxOf(i))) * PHONE_S, PHONE_S)
      : tail.includes(i) ? tailPhone : homePhone,
    score: m.score == null ? "" : m.score.toFixed(2),
    scoreAt: put(oneRow.at[k], line + SCORE_DROP, 1),
    scoreAtPhone: put(spotX, phoneLine + PHONE_SCORE_DROP[r], 1.35),
  };
});
export const BAR = { d: barShape.d, home, homePhone };

/** "x-intercept", from the question itself: its x scores low, so it stays part of a word. */
export const wordX = S.marks.find((m) => m.ch === "x" && !m.math)!;
const wordIds = [wordX.i, ...S.marks.filter((m) => !m.math && m.i > ids[0] - 60).map((m) => m.i)].filter((i, k, all) => all.indexOf(i) === k)
  .filter((i) => {
    const b = boxOf(i);
    const x = boxOf(wordX.i);
    return Math.abs(b[3] - x[3]) < 280 && b[0] >= x[0] && b[0] < x[0] + 5600;
  });
const wordBox = wordIds.map(boxOf);
const wordLeft = Math.min(...wordBox.map((b) => b[0]));
const wordFoot = boxOf(wordX.i)[3];
export const WORD_MARKS = wordIds.map((i) => ({ i, ch: byId.get(i)!.ch, d: paths[i].d }));
const wordPut = (y: number, s: number) => put(170 - wordLeft * s, y - wordFoot * s, s);
export const WORD_AT = { wide: wordPut(WORD.y, WORD.scale), phone: wordPut(WORD.phoneY, 1) };

/** Rounded down, so "or more" stays true. */
export const lowestInExpr = Math.floor(Math.min(...ids.map((i) => byId.get(i)!.score ?? 0)) * 100) / 100;
export const storedMarks = ids.map((i) => byId.get(i)!.ch).join(" ");
export const copiedText = S.expr.pdfiumText.replace(/\s+/g, " ").trim();
export const problems = S.check.wrong.problems.map((p) => p.replace(/^layout_mismatch: /, ""));
export const gaps = problems.map((p) => ({ part: /top/.test(p) ? "Top" : "Bottom", gap: (p.match(/gap (-?[\d.]+ pt)/)?.[1] ?? "").replace("-", "−") }));
