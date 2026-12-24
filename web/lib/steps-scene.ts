import { BARS, CHOICES, ORDER, type Box, type OrderMark } from "./q16-order";

/** Where Question 16's printed marks stand at each of the four "how it works" steps, for any screen size.
 *  A piece is a word, a letter or a whole fraction: it moves as one. Every number a transform uses is in px. */
export interface Piece { id: string; box: Box; marks: OrderMark[]; bar?: Box; group: number }

const join = (a: Box, b: Box): Box => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])];

export const PIECES: Piece[] = (() => {
  const out: Piece[] = [];
  const fractions = new Map<number, Piece>();
  ORDER.forEach((m) => {
    if (m.group < 0) { out.push({ id: m.id, box: m.box, marks: [m], group: -1 }); return; }
    const known = fractions.get(m.group);
    if (known) { known.marks.push(m); known.box = join(known.box, m.box); return; }
    const bar = BARS[m.group];
    const piece: Piece = { id: `f${m.group}`, box: join(m.box, bar), marks: [m], bar, group: m.group };
    fractions.set(m.group, piece);
    out.push(piece);
  });
  return out;
})();

export interface PageShot { x: number; y: number; k: number; r: number }
export interface StepScene {
  /** CSS transform for each piece, in the order of PIECES. */
  at: string[];
  /** Page 9 itself: where its top left corner is, how big a point is, and its tilt. */
  page: PageShot;
  /** The words said for the one fraction of step three: left, middle and size, px. */
  words: { x: number; y: number; size: number };
  /** Where the "x, y" tag of the mark being read goes, px. */
  tag: { x: number; y: number };
}

const STEM_FOOT = 310.5;
const FRACTION_H = 25.2;
/** The fraction step three zooms into: 4 over 2, "four halves". */
export const ONE = 4;
export const ONE_WORDS = CHOICES[ONE - 1].words;
/** The question, wrapped so its printed marks are as big as the screen allows: rows of pieces. */
const ROWS_WIDE = [["w0", "w1", "w2"], ["w3", "w4", "f0", "q"]];
const ROWS_TALL = [["w0"], ["w1", "w2"], ["w3"], ["w4", "f0", "q"]];
const LINE_PT = 14.5;
const FRACTION_LINE_PT = 21.5; // the row holding the fraction needs more room above it
const BELOW_PT = 8.1; // how far the fraction hangs under the baseline
const CAP_PT = 8;
const PHONE_TAG_W = 124; // room for the widest "x, y" tag, px
/** How many marks the question has, "?" and both fours included. The first step reads these. */
export const QUESTION_MARKS = ORDER.filter((m) => m.stem || m.id === "q" || m.group === 0).length;

/** Printed, each number sits a little nearer to or further from its bar than the next one. Drawn this big that looks like a
 *  mistake, so steps two and three stand every number the same distance from its bar. How far this mark moves, in points. */
const BAR_GAP_PT = 3;
export function evenShift(m: OrderMark, bar: Box): number {
  return midY(m.box) < midY(bar) ? bar[1] - BAR_GAP_PT - m.box[3] : bar[3] + BAR_GAP_PT - m.box[1];
}

const css = (x: number, y: number, k: number, r = 0) => `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) rotate(${r}deg) scale(${k.toFixed(4)})`;
/** Put a point of the page (px, py) at a place on the screen. */
const pin = (px: number, py: number, x: number, y: number, k: number) => css(x - px * k, y - py * k, k);
const midX = (b: Box) => (b[0] + b[2]) / 2;
const midY = (b: Box) => (b[1] + b[3]) / 2;
const byId = (id: string) => PIECES.find((p) => p.id === id)!;

export function sceneAt(step: number, lit: number, W: number, H: number): StepScene {
  const tall = W < H;
  const side = tall ? 20 : W * 0.032;
  const page: PageShot = tall
    ? { k: W / 320, r: -3, x: 0, y: 0 }
    : { k: Math.min((W * 0.62) / 404, H / 300), r: -3.5, x: W * 0.41, y: 0 };
  if (tall) page.x = 0.045 * W - 54 * page.k;
  page.y = (tall ? 0.5 : 0.31) * H - 306 * page.k;

  // step one: the question's own printed marks, wrapped to fill the screen under the sentence
  const rows = tall ? ROWS_TALL : ROWS_WIDE;
  const widest = Math.max(...rows.map((r) => byId(r[r.length - 1]).box[2] - byId(r[0]).box[0]));
  const deep = CAP_PT + (rows.length - 2) * LINE_PT + FRACTION_LINE_PT + BELOW_PT;
  const top = (tall ? 0.41 : 0.42) * H;
  const k0 = Math.min((W - side * 2) / widest, (H * 0.95 - top) / deep);
  const spots = new Map<string, { left: number; foot: number; from: number }>();
  rows.forEach((row, r) => {
    const foot = top + (CAP_PT + r * LINE_PT + (r === rows.length - 1 ? FRACTION_LINE_PT - LINE_PT : 0)) * k0;
    row.forEach((id) => spots.set(id, { left: side, foot, from: byId(row[0]).box[0] }));
  });

  const wordsY = (tall ? 0.6 : 0.685) * H;
  const below = (p: Piece, i: number) => pin(midX(p.box), midY(p.box), W * (0.08 + 0.09 * i), H * 1.4, k0 * 0.8);

  const at = PIECES.map((p, i) => {
    if (step === 0) {
      const s = spots.get(p.id);
      return s ? pin(s.from, STEM_FOOT, s.left, s.foot, k0) : below(p, i);
    }
    if (step === 1) {
      if (p.group < 0) return below(p, i);
      if (!tall) return pin(midX(p.bar!), midY(p.bar!), W * (0.1 + 0.2 * p.group), H * 0.68, (0.48 * H) / FRACTION_H);
      const second = p.group > 2;
      return pin(midX(p.bar!), midY(p.bar!), W * (second ? 0.35 + 0.3 * (p.group - 3) : 0.2 + 0.3 * p.group), H * (second ? 0.83 : 0.53), (0.25 * H) / FRACTION_H);
    }
    if (step === 2) {
      if (p.group < 0) return below(p, i);
      const k = ((tall ? 0.36 : 0.52) * H) / FRACTION_H;
      return p.group === ONE ? pin(p.box[0], midY(p.bar!), side, wordsY, k) : pin(midX(p.box), midY(p.box), W * (-0.7 + p.group * 0.12), wordsY, k);
    }
    return css(page.x, page.y, page.k, page.r);
  });

  const last = ORDER[Math.max(1, Math.min(lit, QUESTION_MARKS)) - 1];
  const s = spots.get(PIECES.find((p) => p.marks.includes(last))!.id)!;
  return {
    at,
    page,
    words: tall
      ? { x: side + W * 0.36, y: wordsY, size: W * 0.165 }
      : { x: side + W * 0.17, y: wordsY, size: Math.min(W * 0.135, H * 0.27) },
    // the tag sits under the mark being read, in the gap before the next row
    // (on a phone that gap is thin, so in the last row it goes under the whole fraction instead)
    tag: tall
      ? { x: Math.min(s.left + (last.box[0] - s.from) * k0, W - PHONE_TAG_W), y: s.foot + (s.foot === spots.get("q")!.foot ? BELOW_PT + 1.4 : 2.3) * k0 }
      : { x: s.left + ((last.group === 0 ? byId("w4") : { box: last.box }).box[0] - s.from) * k0, y: s.foot + 2.8 * k0 },
  };
}
