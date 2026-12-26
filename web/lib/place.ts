import type { Reading } from "./types";
import type { TextItem } from "./webcopy";

/** How wide some letters are, in any unit: only their shares of the whole text count. */
export type Measure = (text: string, item: TextItem) => number;

const SAME_LINE_PT = 1; // two texts whose feet are this close stand on one line
const NEAR = 0.6; // this close, in letter sizes, is the same place
const DRIFT = 0.04; // where a letter stands inside a long text is worked out, so it can be off by this share of the way to its end
const FOOT = 0.25; // the reader's box around a letter starts this far under the line, in letter sizes
const UP = 0.35; // and the line it was worked out from can be this much higher, because every font says for itself how far its letters hang down
const FAR_APART = 4; // marks of one piece never stand this many letter sizes apart

interface Spot {
  ch: string;
  x0: number;
  x1: number;
  /** how far off this place can be */
  slack: number;
}

/** The same letter in every style: a slanted 𝑥 is an x, and every kind of minus is one sign. */
const plain = (s: string) => [...s.normalize("NFKC").replace(/[\u2212\u2010-\u2014]/g, "-")].filter((ch) => ch.trim());

function spotsOn(foot: number, items: TextItem[], measure: Measure): Spot[] {
  const out: Spot[] = [];
  for (const it of items) {
    if (Math.abs(it.y - foot) > SAME_LINE_PT || !it.str.trim() || it.w <= 0) continue;
    const widths = [...it.str].map((ch) => ({ ch, w: measure(ch, it) }));
    const all = widths.reduce((sum, l) => sum + l.w, 0);
    if (!(all > 0)) continue;
    let x0 = it.x;
    for (const { ch, w } of widths) {
      const x1 = x0 + (w / all) * it.w;
      for (const one of plain(ch)) out.push({ ch: one, x0, x1, slack: DRIFT * Math.min(x0 - it.x, it.x + it.w - x0) });
      x0 = x1;
    }
  }
  return out.sort((a, b) => a.x0 - b.x0);
}

/** Is the reader's box on the math? The reader and the page library each work out where the letters stand. When the library has
 *  the letters of this piece somewhere else on the line and other letters in the box, the two don't agree, and then no frame is
 *  better than a wrong one. Letters the library can't name say nothing either way. */
export function standsThere(r: Pick<Reading, "glyphs">, items: TextItem[], measure: Measure): boolean {
  const rows: { foot: number; marks: { ch: string; mid: number; size: number }[] }[] = [];
  for (const g of r.glyphs) {
    const letters = plain(g.ch ?? "");
    if (!letters.length) continue;
    const foot = g.bbox[1] + FOOT * g.size;
    let row = rows.find((l) => Math.abs(l.foot - foot) <= SAME_LINE_PT);
    if (!row) rows.push((row = { foot, marks: [] }));
    const w = (g.bbox[2] - g.bbox[0]) / letters.length;
    letters.forEach((ch, k) => row.marks.push({ ch, mid: g.bbox[0] + (k + 0.5) * w, size: g.size }));
  }
  return rows.every(({ foot, marks }) => {
    const spots = spotsOn(foot, items, measure);
    const size = Math.max(...marks.map((m) => m.size));
    const lines = [...new Set(items.map((it) => it.y))].filter((y) => y > foot - FOOT * size - SAME_LINE_PT && y < foot + UP * size);
    const near = lines.flatMap((y) => spotsOn(y, items, measure));
    const here = marks.filter((m) => near.some((s) => s.ch === m.ch && Math.abs((s.x0 + s.x1) / 2 - m.mid) <= NEAR * m.size + s.slack));
    if (2 * here.length >= marks.length) return true;
    const want = [...marks].sort((a, b) => a.mid - b.mid);
    return !spots.some((_, k) => want.every((m, i) => spots[k + i]?.ch === m.ch && (!i || spots[k + i].x0 - spots[k + i - 1].x1 < FAR_APART * m.size)));
  });
}
