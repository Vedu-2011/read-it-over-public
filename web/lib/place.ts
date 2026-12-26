import type { Reading } from "./types";
import type { TextItem } from "./webcopy";

type Rect = Reading["bbox"];
/** How wide some letters are, in any unit: only their shares of the whole text count. */
export type Measure = (text: string, item: TextItem) => number;

const SAME_LINE_PT = 1; // two texts whose feet are this close stand on one line
const HALF_EM = 0.5; // what the reader takes a letter to be when the font does not say
const NEAR = 0.2; // this close, in letter sizes, is the same place
const IN_PLACE = 0.35; // moved less than this, in letter sizes: a fraction's bar still belongs to it
const FOOT = 0.25; // the reader's box around a letter starts this far under the line, in letter sizes
const FAR_APART = 4; // marks of one piece never stand this many letter sizes apart

interface Spot {
  ch: string;
  x0: number;
  x1: number;
  /** where the reader puts it when it counts half a letter size for each letter before it */
  counted: number;
}

function spotsOn(foot: number, items: TextItem[], measure: Measure): Spot[] {
  const out: Spot[] = [];
  for (const it of items) {
    if (Math.abs(it.y - foot) > SAME_LINE_PT || !it.str.trim() || it.w <= 0) continue;
    const letters = [...it.str];
    const all = measure(it.str, it);
    if (!(all > 0)) continue;
    let before = "";
    letters.forEach((ch, k) => {
      const x0 = it.x + (measure(before, it) / all) * it.w;
      before += ch;
      if (ch.trim()) out.push({ ch, x0, x1: it.x + (measure(before, it) / all) * it.w, counted: it.x + k * HALF_EM * it.h });
    });
  }
  return out.sort((a, b) => a.x0 - b.x0);
}

/** Where a piece really stands on the page. The reader has to guess how wide the letters are when the font does not say, so in
 *  a long sentence its box can land beside the math. The page library knows the real widths, so the piece is looked up in its text.
 *  null = it is not there, or it is there more than once and nothing tells which: then no frame is better than a wrong one. */
export function placeOf(r: Pick<Reading, "bbox" | "glyphs">, items: TextItem[], measure: Measure): Rect | null {
  const marks = r.glyphs.filter((g) => g.ch === null || g.ch.trim());
  if (!marks.length) return null;
  const rows: { foot: number; marks: typeof marks }[] = [];
  for (const g of marks) {
    const foot = g.bbox[1] + FOOT * g.size;
    const row = rows.find((l) => Math.abs(l.foot - foot) <= SAME_LINE_PT);
    if (row) row.marks.push(g);
    else rows.push({ foot, marks: [g] });
  }
  let [x0, x1, moved] = [Infinity, -Infinity, 0];
  for (const row of rows) {
    if (row.marks.some((g) => g.ch === null)) return null;
    row.marks.sort((a, b) => a.bbox[0] - b.bbox[0]);
    const want = row.marks.flatMap((g) => [...g.ch!]).filter((ch) => ch.trim());
    const size = row.marks[0].size;
    const spots = spotsOn(row.foot, items, measure);
    const found: Spot[][] = [];
    for (let k = 0; k + want.length <= spots.length; k++) {
      const run = spots.slice(k, k + want.length);
      if (run.every((s, i) => s.ch === want[i] && (!i || s.x0 - run[i - 1].x1 < FAR_APART * size))) found.push(run);
    }
    const from = row.marks[0].bbox[0];
    const near = found.filter(([s]) => Math.min(Math.abs(s.x0 - from), Math.abs(s.counted - from)) <= NEAR * size);
    const run = near.length === 1 ? near[0] : !near.length && found.length === 1 ? found[0] : null;
    if (!run) return null;
    const end = run[run.length - 1].x1;
    x0 = Math.min(x0, run[0].x0);
    x1 = Math.max(x1, end);
    moved = Math.max(moved, Math.abs(run[0].x0 - from) / size, Math.abs(end - row.marks[row.marks.length - 1].bbox[2]) / size);
  }
  if (moved <= IN_PLACE) [x0, x1] = [Math.min(x0, r.bbox[0]), Math.max(x1, r.bbox[2])];
  return [x0, r.bbox[1], x1, r.bbox[3]];
}
