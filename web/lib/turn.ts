// Text can run up, down or upside down on a page, most often on a sideways page that is shown turned. Lines are put together
// as if the page were turned so the text runs from left to right, and every box is turned back before it is drawn.
import type { Reading } from "./types";
import type { TextItem } from "./webcopy";

export type Turn = 0 | 1 | 2 | 3; // quarter turns to the left

type Box = [number, number, number, number];
const less = (a: Turn, b: Turn) => ((a - b + 4) % 4) as Turn;
export const back = (t: Turn): Turn => less(0, t);
export const more = (a: Turn, b: Turn) => ((a + b) % 4) as Turn;

/** Which way a run of text goes, from the matrix it is drawn with. */
export function turnOf([a, b, , d]: number[]): Turn {
  if (Math.abs(b) > Math.abs(a)) return b > 0 ? 1 : 3;
  return a < 0 && d < 0 ? 2 : 0;
}

const point = (x: number, y: number, t: Turn): [number, number] => (t === 1 ? [y, -x] : t === 2 ? [-x, -y] : t === 3 ? [-y, x] : [x, y]);

/** A box as it is when the page is turned back so that text with this turn runs left to right. */
export function turnBox(box: Box, t: Turn): Box {
  if (!t) return box;
  const [x0, y0, x1, y1] = box;
  const [p, q] = [point(x0, y0, t), point(x1, y1, t)];
  return [Math.min(p[0], q[0]), Math.min(p[1], q[1]), Math.max(p[0], q[0]), Math.max(p[1], q[1])];
}

function turnItem(it: TextItem, t: Turn): TextItem {
  const [x, y] = point(it.x, it.y, t);
  return { ...it, x, y, turn: less(it.turn ?? 0, t) || undefined };
}

/** Which way most of a page's letters run. */
export function pageTurn(items: TextItem[]): Turn {
  const letters = [0, 0, 0, 0];
  for (const it of items) letters[it.turn ?? 0] += it.str.trim().length;
  return letters.indexOf(Math.max(...letters)) as Turn;
}

export const turnItems = (items: TextItem[], t: Turn): TextItem[] => (t ? items.map((it) => turnItem(it, t)) : items);

export const turnReadings = (readings: Reading[], t: Turn): Reading[] =>
  t ? readings.map((r) => ({ ...r, bbox: turnBox(r.bbox, t), glyphs: r.glyphs?.map((g) => ({ ...g, bbox: turnBox(g.bbox, t) })) })) : readings;
