// What the voice reads, piece by piece, with where each piece sits on the page.
// "today" = the file's own text in the order it is stored (what a screen reader gets from the file now).
// "fixed" = top to bottom, left to right, with each math expression replaced by the engine's reading.
import type { Reading } from "@/lib/types";
import type { PageText, TextItem } from "@/lib/webcopy";

export type Mode = "today" | "fixed";
export type Rect = [number, number, number, number]; // PDF points, origin bottom-left

export interface Piece {
  text: string;
  page: number;
  rect: Rect;
  /** set when this piece is a math expression the engine found */
  mathId?: string;
  /** true when the math is a "Can't tell" nobody has answered yet: the file keeps its own text there */
  unsure?: boolean;
  /** character offset of this piece inside its line's spoken text */
  start: number;
}

export interface Line {
  page: number;
  text: string;
  pieces: Piece[];
  /** my own words about the page (it is a picture, I could not read it), not words from the file */
  note?: boolean;
}

const LINE_TOLERANCE = 0.6; // share of the text height two items can differ by and still be one line

export function itemRect(it: TextItem): Rect {
  return [it.x, it.y, it.x + it.w, it.y + (it.h || 10)];
}

function center(r: Rect): [number, number] {
  return [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2];
}

export function insideBox(r: Rect, b: Rect): boolean {
  const [cx, cy] = center(r);
  return cx >= b[0] - 1 && cx <= b[2] + 1 && cy >= b[1] - 1 && cy <= b[3] + 1;
}

export function union(a: Rect, b: Rect): Rect {
  return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])];
}

function finishLine(page: number, raw: Omit<Piece, "start">[]): Line {
  let text = "";
  const pieces: Piece[] = [];
  for (const p of raw) {
    const t = p.text.replace(/\s+/g, " ").trim();
    if (!t) continue;
    if (text) text += " ";
    pieces.push({ ...p, text: t, start: text.length });
    text += t;
  }
  return { page, text, pieces };
}

/** The words for one reading in the fixed file: the teacher's answer, the engine's speech, or the file's own text. */
export function fixedWords(r: Reading, answers: Record<string, string>, ownText: string): { text: string; unsure: boolean } {
  const answer = answers[r.id]?.trim();
  if (answer) return { text: answer, unsure: false };
  if (r.status === "ok") return { text: r.speech, unsure: false };
  return { text: ownText, unsure: true };
}

/** The file's text in stored order. Items that sit inside a found expression are joined into one math piece. */
export function todayScript(pages: PageText[], readings: Reading[]): Line[] {
  const lines: Line[] = [];
  for (const pg of pages) {
    const rs = readings.filter((r) => r.page === pg.page);
    let cur: Omit<Piece, "start">[] = [];
    let curY: number | null = null;
    let curH = 10;
    const flush = () => {
      if (cur.length) lines.push(finishLine(pg.page, cur));
      cur = [];
      curY = null;
    };
    for (const it of pg.items) {
      if (!it.str.trim()) continue;
      const rect = itemRect(it);
      const r = rs.find((x) => insideBox(rect, x.bbox));
      const y = it.y + (it.h || 10) / 2;
      const h = it.h || 10;
      const sameLine = curY !== null && Math.abs(curY - y) <= Math.max(curH, h) * LINE_TOLERANCE;
      const last = cur[cur.length - 1];
      if (r && last?.mathId === r.id) {
        last.text += " " + it.str;
        last.rect = union(last.rect, rect);
        continue;
      }
      if (!sameLine && !(r && last?.mathId)) flush();
      if (curY === null) {
        curY = y;
        curH = h;
      }
      cur.push({ text: it.str, page: pg.page, rect, mathId: r?.id, unsure: r ? r.status !== "ok" : undefined });
    }
    flush();
  }
  return lines;
}

/** The fixed reading: line by line, top to bottom, with each expression spoken where it sits. */
export function fixedScript(pages: PageText[], readings: Reading[], answers: Record<string, string> = {}): Line[] {
  const lines: Line[] = [];
  for (const pg of pages) {
    const rs = readings.filter((r) => r.page === pg.page);
    const own = new Map<string, string[]>();
    const raw: { text: string; rect: Rect; mathId?: string; unsure?: boolean }[] = [];
    for (const it of pg.items) {
      if (!it.str.trim()) continue;
      const rect = itemRect(it);
      const r = rs.find((x) => insideBox(rect, x.bbox));
      if (r) {
        own.set(r.id, [...(own.get(r.id) ?? []), it.str]);
        continue;
      }
      raw.push({ text: it.str, rect });
    }
    for (const r of rs) {
      const w = fixedWords(r, answers, (own.get(r.id) ?? []).join(" "));
      if (w.text) raw.push({ text: w.text, rect: r.bbox, mathId: r.id, unsure: w.unsure });
    }
    const yOf = (p: { rect: Rect }) => center(p.rect)[1];
    const hOf = (p: { rect: Rect; mathId?: string }) => (p.mathId ? Math.max(4, (p.rect[3] - p.rect[1]) / 2) : p.rect[3] - p.rect[1] || 10);
    const groups: { y: number; h: number; ps: typeof raw }[] = [];
    for (const p of [...raw].sort((a, b) => yOf(b) - yOf(a))) {
      const g = groups.find((l) => Math.abs(l.y - yOf(p)) <= Math.max(l.h, hOf(p)) * LINE_TOLERANCE);
      if (g) g.ps.push(p);
      else groups.push({ y: yOf(p), h: hOf(p), ps: [p] });
    }
    for (const g of groups) {
      const sorted = g.ps.sort((a, b) => a.rect[0] - b.rect[0]);
      lines.push(finishLine(pg.page, sorted.map((p) => ({ ...p, page: pg.page }))));
    }
  }
  return lines.filter((l) => l.pieces.length);
}

export interface Spot {
  line: number;
  piece: number;
}

/** Where to carry on in the other script after the switch: the piece nearest the same place on the page. */
export function matchSpot(from: Line[], spot: Spot, to: Line[]): Spot {
  const p = from[spot.line]?.pieces[spot.piece];
  if (!p || !to.length) return { line: 0, piece: 0 };
  if (p.mathId) {
    for (let li = 0; li < to.length; li++) {
      const pi = to[li].pieces.findIndex((q) => q.mathId === p.mathId);
      if (pi >= 0) return { line: li, piece: pi };
    }
  }
  const [px, py] = center(p.rect);
  let best: Spot = { line: 0, piece: 0 };
  let bestD = Infinity;
  to.forEach((l, li) =>
    l.pieces.forEach((q, pi) => {
      const [qx, qy] = center(q.rect);
      const d = (q.page !== p.page ? 1e6 : 0) + Math.abs(qy - py) * 4 + Math.abs(qx - px);
      if (d < bestD) {
        bestD = d;
        best = { line: li, piece: pi };
      }
    }),
  );
  return best;
}

/** One line of the page said both ways. `math` parts are the ones that changed. */
export interface Example {
  page: number;
  said: Part[];
  says: Part[];
}
export interface Part {
  text: string;
  math: boolean;
}

const SIDE_WORDS = 8; // a long line keeps this many words on each side of its math
const SPARE_WORDS = 3; // and is not cut just to save this many
const FULL_SENTENCE = 6; // plain words that make a line read like a sentence

function trimParts(pieces: Piece[]): Part[] {
  const parts: Part[] = [];
  for (const p of pieces) {
    // A lone mark at the front (the "?" printed on a blank) is not a word: it is left off both sides alike.
    if (!parts.length && !p.mathId && !/[\p{L}\p{N}]/u.test(p.text)) continue;
    const last = parts[parts.length - 1];
    if (last && !last.math && !p.mathId) last.text += ` ${p.text}`;
    else parts.push({ text: p.text, math: !!p.mathId });
  }
  return parts.map((p, i) => {
    const words = p.text.split(" ");
    if (p.math || words.length <= SIDE_WORDS + SPARE_WORDS) return p;
    if (i === 0) return { ...p, text: `… ${words.slice(-SIDE_WORDS).join(" ")}` };
    if (i === parts.length - 1) return { ...p, text: `${words.slice(0, SIDE_WORDS).join(" ")} …` };
    return p;
  });
}

/** The line that shows the fix best: the one the teacher just answered, or else the one that reads most like a sentence.
 *  Both sides hold the same marks of the page: `said` in the order the file stores them, `says` the way it reads now.
 *  A line with a "Can't tell" still open is never used. */
export function pickExample(today: Line[], fixed: Line[], answered: string[] = []): Example | null {
  const same = (p: Piece) => p.mathId ?? `${p.text}@${p.rect.join()}`;
  let best: { score: number; line: Line; own: Piece[] } | null = null;
  for (const line of fixed) {
    const ids = line.pieces.flatMap((p) => p.mathId ?? []);
    if (!ids.length || line.pieces.some((p) => p.unsure)) continue;
    const here = new Set(line.pieces.map(same));
    const own = today.filter((l) => l.page === line.page).flatMap((l) => l.pieces.filter((p) => here.has(same(p))));
    const changed = own.some((p) => p.mathId && line.pieces.some((q) => q.mathId === p.mathId && q.text !== p.text));
    if (!changed) continue;
    const plain = line.pieces.filter((p) => !p.mathId).flatMap((p) => p.text.match(/[a-z]{2,}/gi) ?? []).length;
    const typed = Math.max(...ids.map((id) => answered.indexOf(id)));
    const score = (typed + 1) * 100 + Math.min(plain, FULL_SENTENCE) - (ids.length > 2 ? 2 : 0);
    if (!best || score > best.score) best = { score, line, own };
  }
  return best && { page: best.line.page, said: trimParts(best.own), says: trimParts(best.line.pieces) };
}

/** Which piece of a line holds a character offset. */
export function pieceAt(line: Line, char: number): number {
  for (let i = line.pieces.length - 1; i >= 0; i--) if (char >= line.pieces[i].start) return i;
  return 0;
}

/** Width of a run of text in any unit; only ratios matter. Counting characters is the fallback. */
export type Measure = (s: string) => number;
const countChars: Measure = (s) => s.length;

/** The part of a text piece's box that holds one word, from the width of the text before it.
 *  Pass a real text measurer so a narrow "i" and a wide "m" land where they are printed. */
export function wordRect(p: Piece, from: number, to: number, measure: Measure = countChars): Rect {
  if (p.mathId || !p.text.length) return p.rect;
  const total = measure(p.text) || p.text.length;
  const w = p.rect[2] - p.rect[0];
  const a = Math.max(0, Math.min(1, measure(p.text.slice(0, from)) / total));
  const b = Math.max(a, Math.min(1, measure(p.text.slice(0, to)) / total));
  return [p.rect[0] + w * a, p.rect[1], p.rect[0] + w * b, p.rect[3]];
}

/** How much room (PDF points) the "Press to hear" cue needs to the right of the math. */
export const CUE_ROOM_PT = 150;

/** The first readable piece of math with nothing to its right on its line, so the cue never covers other marks.
 *  Falls back to null: no cue is better than a cue sitting on top of an answer choice. */
export function cueTarget(pages: PageText[], readings: Reading[]): string | null {
  for (const r of readings) {
    if (r.status !== "ok") continue;
    const b = r.bbox as Rect;
    const blocks = (o: Rect) => o[1] < b[3] && o[3] > b[1] && o[0] >= b[2] - 1 && o[0] < b[2] + CUE_ROOM_PT;
    // a closing "?" or "." right after the math is small enough for the cue to sit over
    const items = (pages.find((p) => p.page === r.page)?.items ?? []).filter((it) => it.str.trim() && !/^[\s?.,;:!)]+$/.test(it.str)).map(itemRect);
    const others = readings.filter((o) => o.id !== r.id && o.page === r.page).map((o) => o.bbox as Rect);
    // text that belongs to this piece of math (its own glyphs) is not in the way
    if (![...items.filter((it) => !insideBox(it, b)), ...others].some(blocks)) return r.id;
  }
  return null;
}
