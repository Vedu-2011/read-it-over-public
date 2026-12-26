// What the voice reads, piece by piece, with where each piece sits on the page.
// "today" = the file's own text in the order it is stored.
// "fixed" = top to bottom, left to right, with each math expression replaced by the engine's reading.
import type { Reading } from "@/lib/types";
import { back, byTurn, more, pageTurn, turnBox, turnItems, turnReadings, type Turn } from "@/lib/turn";
import { ownText } from "@/lib/mathtext";
import { hasNoPlace } from "@/lib/readings";
import { LINE_END, type PageText, type TextItem } from "@/lib/webcopy";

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
  /** which way its words run, when not left to right */
  turn?: Turn;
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
  const turn = it.turn ?? 0;
  const [x, y] = turnBox([it.x, it.y, it.x, it.y], turn);
  return turnBox([x, y, x + it.w, y + (it.h || 10)], back(turn));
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

type RawPiece = Omit<Piece, "start"> & { /** a full stop or comma right up against the math before it */ glued?: boolean };

/** `turn` = how the page was turned to put its lines together; the boxes are turned back here. */
function finishLine(page: number, turn: Turn, raw: RawPiece[]): Line {
  let text = "";
  const pieces: Piece[] = [];
  for (const { glued, turn: own = 0, ...p } of raw) {
    const t = p.text.replace(/\s+/g, " ").trim();
    if (!t) continue;
    if (text && !(glued && pieces[pieces.length - 1].mathId)) text += " ";
    const runs = more(turn, own);
    pieces.push({ ...p, rect: turnBox(p.rect, back(turn)), ...(runs ? { turn: runs } : {}), text: t, start: text.length });
    text += t;
  }
  return { page, text, pieces };
}

/** The words for one reading in the fixed file: the teacher's answer, the engine's speech, or the file's own text. */
export function fixedWords(r: Reading, answers: Record<string, string>, ownText: string): { text: string; unsure: boolean } {
  const answer = answers[r.id]?.trim();
  if (answer) return { text: answer, unsure: false };
  if (r.status === "ok") return { text: r.speech ?? "", unsure: false };
  return { text: ownText, unsure: true };
}

/** The file's text in stored order. Items that sit inside a found expression are joined into one math piece. */
export function todayScript(pages: PageText[], readings: Reading[]): Line[] {
  const lines: Line[] = [];
  for (const pg of pages) {
    const turn = pageTurn(pg.items);
    const rs = turnReadings(readings.filter((r) => r.page === pg.page), turn);
    let cur: RawPiece[] = [];
    let curY: number | null = null;
    let curH = 10;
    const flush = () => {
      if (cur.length) lines.push(finishLine(pg.page, turn, cur));
      cur = [];
      curY = null;
    };
    for (const it of ownText(turnItems(pg.items, turn), rs)) {
      if (!it.str.trim()) continue;
      const rect = itemRect(it);
      const r = it.math ? rs.find((x) => x.id === it.math) : undefined;
      const h = it.h || 10;
      const own = it.turn ?? 0;
      const y = turnItems([it], own)[0].y + h / 2;
      const last = cur[cur.length - 1];
      const sameLine = (last?.turn ?? 0) === own && curY !== null && Math.abs(curY - y) <= Math.max(curH, h) * LINE_TOLERANCE;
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
      cur.push({ text: it.str, page: pg.page, rect, mathId: r?.id, unsure: r ? r.status !== "ok" : undefined, turn: it.turn, glued: it.glued });
    }
    flush();
  }
  return lines;
}

/** The fixed reading: line by line, top to bottom, with each expression spoken where it sits. */
export function fixedScript(pages: PageText[], readings: Reading[], answers: Record<string, string> = {}): Line[] {
  const lines: Line[] = [];
  for (const pg of pages) {
    const turn = pageTurn(pg.items);
    const rs = turnReadings(readings.filter((r) => r.page === pg.page), turn);
    const own = new Map<string, string[]>();
    const way = new Map<string, Turn>(); // the way the letters of a piece of math run
    const raw: { text: string; rect: Rect; mathId?: string; unsure?: boolean; turn?: Turn; glued?: boolean }[] = [];
    const noPlace = new Set(rs.flatMap((r) => (hasNoPlace(r) ? r.id : [])));
    for (const it of ownText(turnItems(pg.items, turn), rs)) {
      if (!it.str.trim()) continue;
      const rect = itemRect(it);
      const r = it.math ? rs.find((x) => x.id === it.math) : undefined;
      if (r) {
        own.set(r.id, [...(own.get(r.id) ?? []), it.str]);
        way.set(r.id, it.turn ?? 0);
        continue;
      }
      raw.push({ text: it.str, rect, turn: it.turn, glued: it.glued });
    }
    for (const r of rs) {
      const w = fixedWords(r, answers, (own.get(r.id) ?? []).join(" "));
      if (w.text) raw.push({ text: w.text, rect: r.bbox, mathId: r.id, unsure: w.unsure, turn: way.get(r.id) });
    }
    for (const [own, some] of byTurn(raw, (p) => p.turn ?? 0)) {
      const box = new Map(some.map((p) => [p, turnBox(p.rect, own)]));
      const yOf = (p: (typeof raw)[number]) => center(box.get(p)!)[1];
      const hOf = (p: (typeof raw)[number]) => {
        const tall = box.get(p)![3] - box.get(p)![1];
        return p.mathId ? Math.max(4, tall / 2) : tall || 10;
      };
      const groups: { y: number; h: number; ps: typeof raw }[] = [];
      for (const p of [...some].sort((a, b) => yOf(b) - yOf(a))) {
        const g = groups.find((l) => Math.abs(l.y - yOf(p)) <= Math.max(l.h, hOf(p)) * LINE_TOLERANCE);
        if (g) g.ps.push(p);
        else groups.push({ y: yOf(p), h: hOf(p), ps: [p] });
      }
      const xOf = (p: (typeof raw)[number]) => box.get(p)![0] + (p.mathId && noPlace.has(p.mathId) ? LINE_END : 0);
      for (const g of groups) lines.push(finishLine(pg.page, turn, g.ps.sort((a, b) => xOf(a) - xOf(b)).map((p) => ({ ...p, page: pg.page }))));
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

/** One line of the page said both ways. `math` parts are the ones that changed, so they get a tile. */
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

/** One word of a line, or one whole piece of math. `key` is the same on both sides, whatever the math says there. */
interface Token {
  key: string;
  text: string;
  math: boolean;
}

const pieceKey = (p: Piece) => p.mathId ?? `${p.text}@${p.rect.join()}`;

function tokens(pieces: Piece[]): Token[] {
  return pieces.flatMap((p): Token | Token[] => {
    const key = pieceKey(p);
    return p.mathId ? { key, text: p.text, math: true } : p.text.split(" ").map((text, i) => ({ key: `${key}#${i}`, text, math: false }));
  });
}

/** The words of a long line worth showing: the math and what stands near it. */
function nearMath(line: Token[]): Set<string> {
  const maths = line.flatMap((t, i) => (t.math ? i : []));
  const keep = line.map((_, i) => maths.some((m) => Math.abs(m - i) <= SIDE_WORDS));
  for (let i = 0; i < line.length; i++) {
    if (keep[i]) continue;
    let end = i;
    while (end < line.length && !keep[end]) end++;
    if (end - i <= SPARE_WORDS) keep.fill(true, i, end);
    i = end;
  }
  return new Set(line.flatMap((t, i) => (keep[i] ? t.key : [])));
}

/** The kept words in this side's own order, with "…" wherever some were left out. */
function toParts(line: Token[], keep: Set<string>): Part[] {
  const parts: Part[] = [];
  const add = (text: string) => {
    const last = parts[parts.length - 1];
    if (last && !last.math) last.text += ` ${text}`;
    else parts.push({ text, math: false });
  };
  line.forEach((t, i) => {
    if (keep.has(t.key)) {
      if (t.math) parts.push({ text: t.text, math: true });
      else add(t.text);
    } else if (i === 0 || keep.has(line[i - 1].key)) add("…");
  });
  return parts;
}

/** A question number ("16", "3.") that the file stores after the question and reads
 *  before, so it would look like a change. It is left off both sides, so only the math moves. */
const QUESTION_NUMBER = /^\(?\d{1,3}[.)]?$/;
function dropEdgeNumbers(a: Token[], b: Token[]): [Token[], Token[]] {
  const isNum = (t?: Token) => !!t && !t.math && QUESTION_NUMBER.test(t.text);
  // only a number that moved: first on one side and last on the other ("… of 9" ending both sides stays)
  const pairs: [Token | undefined, Token | undefined][] = [
    [a[0], b[b.length - 1]],
    [a[a.length - 1], b[0]],
  ];
  const both = new Set(pairs.flatMap(([x, y]) => (isNum(x) && x!.key === y?.key ? x!.key : [])));
  // the voice may skip the line a number stands on, so only one side would have it: that is not a change either
  if (isNum(a[0]) && !b.some((t) => t.key === a[0].key)) both.add(a[0].key);
  const keep = (ts: Token[]) => ts.filter((t) => !both.has(t.key));
  return [keep(a), keep(b)];
}

/** The line that shows the fix best: the one the teacher just answered, or else the one that reads most like a sentence.
 *  Both sides hold the same words of the page: `said` in the order the file stores them, `says` the way it reads now.
 *  A line with a "Can't tell" still open is never used, and neither is a page in `skip`: its file already says something
 *  else than its printed text (it has its own reading tags), so I can't show what it said. */
export function pickExample(today: Line[], fixed: Line[], answered: string[] = [], skip: number[] = []): Example | null {
  let best: { score: number; page: number; now: Token[]; own: Token[]; keep: Set<string> } | null = null;
  for (const line of fixed) {
    const ids = line.pieces.flatMap((p) => p.mathId ?? []);
    if (!ids.length || skip.includes(line.page) || line.pieces.some((p) => p.unsure)) continue;
    // A lone mark at the front (the "?" printed on a blank) is not a word: it is left off both sides alike.
    const shown = line.pieces.slice(line.pieces.findIndex((p) => p.mathId || /[\p{L}\p{N}]/u.test(p.text)));
    const here = new Set(shown.map(pieceKey));
    const own = today.filter((l) => l.page === line.page).flatMap((l) => l.pieces.filter((p) => here.has(pieceKey(p))));
    const changed = own.some((p) => p.mathId && line.pieces.some((q) => q.mathId === p.mathId && q.text !== p.text));
    if (!changed) continue;
    const [now, ownTokens] = dropEdgeNumbers(tokens(shown), tokens(own));
    const keep = nearMath(now);
    const plain = line.pieces.filter((p) => !p.mathId).flatMap((p) => p.text.match(/[a-z]{2,}/gi) ?? []).length;
    const typed = Math.max(...ids.map((id) => answered.indexOf(id)));
    const cut = now.some((t) => !keep.has(t.key));
    const score = (typed + 1) * 100 + Math.min(plain, FULL_SENTENCE) - (ids.length > 2 ? 2 : 0) - (cut ? 3 : 0);
    if (!best || score > best.score) best = { score, page: line.page, now, own: ownTokens, keep };
  }
  return best && { page: best.page, said: toParts(best.own, best.keep), says: toParts(best.now, best.keep) };
}

/** A "?" that stands alone: "equivalent to ?", never "work?". */
const LONE_MARK = /(^|\s)\?$/;
/** A "?" the file reads out before the math it is printed after is out of place, so it gets a tile like the math does.
 *  The words stay the same, only the parts change. A "?" that also stands before the math in the fixed line is where it belongs. */
export function tileStray({ said, says }: Pick<Example, "said" | "says">): Part[] {
  const stands = (ps: Part[], i: number) => !ps[i].math && !!ps[i + 1]?.math && LONE_MARK.test(ps[i].text);
  if (says.some((_, i) => stands(says, i))) return said;
  return said.flatMap((p, i) => {
    if (!stands(said, i)) return p;
    const words = p.text.replace(LONE_MARK, "");
    return [...(words ? [{ text: words, math: false }] : []), { text: "?", math: true }];
  });
}

/** Where Play starts on a page: its first line with anything in the part of the page on show. A printer's code in the
 *  cut-away margin is never the first thing heard. Nothing on show = the page's own first line. */
export function firstInView(lines: Line[], first: number, shown: (r: Rect) => boolean): number {
  const seen = lines.findIndex((l, i) => i >= first && l.page === lines[first].page && l.pieces.some((p) => shown(p.rect)));
  return Math.max(first, seen);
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
  const turn = p.turn ?? 0;
  const [x0, y0, x1, y1] = turnBox(p.rect, turn);
  const w = x1 - x0;
  const a = Math.max(0, Math.min(1, measure(p.text.slice(0, from)) / total));
  const b = Math.max(a, Math.min(1, measure(p.text.slice(0, to)) / total));
  return turnBox([x0 + w * a, y0, x0 + w * b, y1], back(turn));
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
