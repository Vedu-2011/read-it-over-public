// The math a teacher adds by hand: box geometry, the list of text lines, and plain words for why a PDF can't take a piece.
import { back, pageTurn, turnBox, turnItems } from "@/lib/turn";
import type { AddedMath, Look, Reading } from "@/lib/types";
import type { PageText, TextItem } from "@/lib/webcopy";
import type { PageInfo } from "./pages";
import { itemRect, type Rect } from "./script";

/** A box on the drawn page, in its own px at scale 1, from the top left: left, top, right, bottom. */
export type Spot = [number, number, number, number];

/** One added piece as the page keeps it. */
export interface Added extends AddedMath {
  /** the marks it took, tight around them */
  bbox: Rect;
  /** the letters and signs it took, so the web copy does not print them twice */
  text: string;
}

/** The "can't tell" pieces that wait for nobody: every one of their marks is in a piece added by hand. */
export function stoodInFor(added: Added[], readings: Reading[]): Set<string> {
  const held = new Set(added.flatMap((a) => (a.holds?.glyphs ?? []).map((i) => `${a.page}|${i}`)));
  return new Set(readings.filter((r) => r.status !== "ok" && r.glyphs.length > 0 && r.glyphs.every((g) => held.has(`${r.page}|${g.i}`))).map((r) => r.id));
}

/** What the engine needs of an added piece. */
export const forEngine = ({ id, page, box, words, holds }: Added): AddedMath => ({ id, page, box, words, holds });

export const MIN_SPOT = 8;
const TAP_W = 84;
const TAP_H = 44;
const KEY_STEP = 4;

const between = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** Corners in any order, kept on the page and never too small to see. */
export function tidySpot(info: PageInfo, [x0, y0, x1, y1]: Spot): Spot {
  const left = between(Math.min(x0, x1), 0, info.w - MIN_SPOT);
  const top = between(Math.min(y0, y1), 0, info.h - MIN_SPOT);
  return [left, top, between(Math.max(x0, x1), left + MIN_SPOT, info.w), between(Math.max(y0, y1), top + MIN_SPOT, info.h)];
}

/** The same box somewhere else. It stops at the edge of the page and keeps its size. */
export function shiftSpot(info: PageInfo, [x0, y0, x1, y1]: Spot, dx: number, dy: number): Spot {
  const [mx, my] = [between(dx, -x0, info.w - x1), between(dy, -y0, info.h - y1)];
  return [x0 + mx, y0 + my, x1 + mx, y1 + my];
}

/** A finger or a click with no drag: a box about the size of one fraction, around that point. */
export const spotAt = (info: PageInfo, x: number, y: number): Spot =>
  shiftSpot(info, [x - TAP_W / 2, y - TAP_H / 2, x + TAP_W / 2, y + TAP_H / 2], 0, 0);

/** Arrow keys move the box; with Shift they move its right and bottom edges. null = not a key for the box. */
export function keySpot(info: PageInfo, s: Spot, key: string, shift: boolean): Spot | null {
  const by: Record<string, [number, number]> = { ArrowLeft: [-KEY_STEP, 0], ArrowRight: [KEY_STEP, 0], ArrowUp: [0, -KEY_STEP], ArrowDown: [0, KEY_STEP] };
  const d = by[key];
  if (!d) return null;
  if (!shift) return shiftSpot(info, s, ...d);
  return tidySpot(info, [s[0], s[1], Math.max(s[0] + MIN_SPOT, s[2] + d[0]), Math.max(s[1] + MIN_SPOT, s[3] + d[1])]);
}

/** Drawn px → PDF points, on turned pages too. */
export function toPdf(info: PageInfo, [x0, y0, x1, y1]: Spot): Rect {
  const [a, b, c, d, e, f] = info.t;
  const det = a * d - b * c;
  const back = (x: number, y: number) => [(d * (x - e) - c * (y - f)) / det, (a * (y - f) - b * (x - e)) / det];
  const [p, q] = [back(x0, y0), back(x1, y1)];
  return [Math.min(p[0], q[0]), Math.min(p[1], q[1]), Math.max(p[0], q[0]), Math.max(p[1], q[1])].map((v) => Math.round(v * 1000) / 1000) as Rect;
}

export function fromPdf(info: PageInfo, r: Rect): Spot {
  const [a, b, c, d, e, f] = info.t;
  const at = (x: number, y: number) => [a * x + c * y + e, b * x + d * y + f];
  const [p, q] = [at(r[0], r[1]), at(r[2], r[3])];
  return [Math.min(p[0], q[0]), Math.min(p[1], q[1]), Math.max(p[0], q[0]), Math.max(p[1], q[1])];
}

export interface TextLine {
  label: string;
  spot: Spot;
}

const LINE_CHARS = 60;

/** The printed lines of a page from top to bottom as it is seen, for a list a keyboard can pick from. */
export function textLines(info: PageInfo, items: TextItem[]): TextLine[] {
  const found: { mid: number; h: number; parts: { x: number; str: string; spot: Spot }[] }[] = [];
  const parts = items.filter((it) => it.str.trim()).map((it) => ({ str: it.str.trim(), spot: fromPdf(info, itemRect(it)) }));
  for (const p of parts.sort((m, n) => m.spot[1] + m.spot[3] - n.spot[1] - n.spot[3])) {
    const [mid, h] = [(p.spot[1] + p.spot[3]) / 2, p.spot[3] - p.spot[1]];
    const line = found.find((l) => Math.abs(l.mid - mid) <= Math.max(l.h, h) * 0.5);
    if (line) line.parts.push({ x: p.spot[0], ...p });
    else found.push({ mid, h, parts: [{ x: p.spot[0], ...p }] });
  }
  return found.map((l) => {
    const across = l.parts.sort((m, n) => m.x - n.x);
    const all = across.map((p) => p.str).join(" ").replace(/\s+/g, " ");
    return {
      label: all.length > LINE_CHARS ? `${all.slice(0, LINE_CHARS).trim()}…` : all,
      spot: across.reduce<Spot>((s, p) => [Math.min(s[0], p.spot[0]), Math.min(s[1], p.spot[1]), Math.max(s[2], p.spot[2]), Math.max(s[3], p.spot[3])], across[0].spot),
    };
  });
}

/** The longest run of letters both have in common that touches [from, to) of `long`, as places in `long`. */
function commonRun(long: string, short: string, from: number, to: number): [number, number] | null {
  let best: [number, number] | null = null;
  for (let i = 0; i < long.length; i++)
    for (let j = 0; j < short.length; j++) {
      let n = 0;
      while (i + n < long.length && j + n < short.length && long[i + n] === short[j + n]) n++;
      if (!n || i >= to || i + n <= from) continue;
      const off = (s: number, e: number) => Math.abs((s + e) / 2 - (from + to) / 2);
      if (!best || n > best[1] - best[0] || (n === best[1] - best[0] && off(i, i + n) < off(...best))) best = [i, i + n];
    }
  return best;
}

/** One text item in pieces, so the part an added box took stands alone and the words beside it stay. */
function cutItem(it: TextItem, a: Added): TextItem[] {
  const r = itemRect(it);
  const mid = (r[1] + r[3]) / 2;
  if (mid < a.bbox[1] || mid > a.bbox[3] || r[2] <= a.bbox[0] || r[0] >= a.bbox[2] || !it.w) return [it];
  if (r[0] >= a.bbox[0] - 1 && r[2] <= a.bbox[2] + 1) return [it];
  if (it.turn) return [it]; // it runs another way than its page: its letters are not side by side here
  const places = [...it.str].flatMap((ch, k) => (ch.trim() ? [{ ch, k }] : []));
  const share = (x: number) => ((x - r[0]) / it.w) * places.length;
  const run = commonRun(places.map((p) => p.ch).join(""), a.text.replace(/\s+/g, ""), Math.max(0, share(a.bbox[0])), Math.min(places.length, share(a.bbox[2])));
  if (!run) return [it];
  const chars = [...it.str];
  const [from, to] = [places[run[0]].k, places[run[1] - 1].k + 1];
  const part = (s: number, e: number, x: number, w: number): TextItem => ({ ...it, str: chars.slice(s, e).join(""), x, w });
  const left = Math.max(r[0], a.bbox[0]);
  const right = Math.min(r[2], a.bbox[2]);
  return [part(0, from, r[0], left - r[0]), part(from, to, left, right - left), part(to, chars.length, right, r[2] - right)].filter((p) => p.str.trim());
}

/** The page's text with the added spots cut free, so the voice and the web copy say each one once and lose no words. */
export function cutText(text: PageText, added: Added[]): PageText {
  const here = added.filter((a) => a.page === text.page && a.text);
  if (!here.length) return text;
  const turn = pageTurn(text.items);
  const cut = here.reduce((items, a) => items.flatMap((it) => cutItem(it, { ...a, bbox: turnBox(a.bbox, turn) })), turnItems(text.items, turn));
  return { ...text, items: turnItems(cut, back(turn)) };
}

/** An added piece in the shape of a reading, so the page, the voice and the web copy treat it like any other math. */
export function asReading(a: Added): Reading {
  return { doc: "", id: a.id, page: a.page, bbox: a.bbox, status: "ok", speech: a.words, mathml: "", tree: null, glyphs: [], why: null, confidence: 1 };
}

export const isAdded = (id: string) => /^p\d+-a\d+$/.test(id);

export function nextId(added: Added[], page: number): string {
  const used = added.map((a) => Number(a.id.split("-a")[1]));
  return `p${page}-a${Math.max(0, ...used) + 1}`;
}

const KINDS = ["glyphs", "lines", "groups"] as const;

/** A piece being changed whose box now sits on other marks: its words move there. */
export const moved = (piece: Added | null, look: Look | null): boolean =>
  !!piece?.holds && !!look && !look.why && KINDS.some((k) => piece.holds![k].length > 0) && !KINDS.some((k) => look.holds[k].some((i) => piece.holds![k].includes(i)));

/** The whole PDF could not be written, so it is not about this spot. */
export const NOT_WRITTEN = "not_written";

/** What was found under a box when the page shows other letters there: nothing is taken, and the words go in the web copy. */
export const notSure = (look: Look): Look => ({
  ...look, kind: "nothing", bbox: null, why: "letters_not_sure", taken: [], text: "", guess: null, parts: [], whole: null, left: [], marks: [],
  holds: { glyphs: [-1], lines: [], groups: [] },
});

/** Why the PDF can't take words at a spot, in one plain sentence. */
export const whyNot = (why: string) => (why === NOT_WRITTEN ? "I couldn't write the PDF this time." : why === "nothing_here" ? "I see no marks in this box." : `This PDF can't take words here: ${reason(why)}`);

function reason(why: string): string {
  switch (why) {
    case "part_of_a_picture":
      return "this is part of a bigger picture.";
    case "part_of_a_drawing":
      return "this is part of a bigger drawing. A box around all of it may work.";
    case "inside_form_xobject":
      return "this spot sits inside a drawing I can't open safely.";
    case "letters_not_sure":
      return "I can't be sure which letters stand here.";
    case "page_commands_broken":
      return "the page is damaged, or I could not read it, so I leave it as it is.";
    case "already_spoken":
    case "already_in_a_formula_tag":
    case "tag_has_its_own_words":
      return "the file already has its own words for this spot, and I leave those.";
    case "would_push_out_another_piece":
      return "it would push out math that is already in words.";
    case "already_read":
      return "these marks already have words.";
    case "math_marked_as_decoration":
      return "the file marks this spot as decoration.";
    case "math_crosses_two_tags":
      return "the box covers two parts of the file's own reading tags. A smaller box may work.";
    default:
      return "I found no safe place for it in this file.";
  }
}

/** The added box holds nearly all of a drawing I did not read, so a person has now taken care of it. */
export function overDrawing(a: Added, [x0, y0, x1, y1]: Rect): boolean {
  const w = Math.min(x1, a.bbox[2]) - Math.max(x0, a.bbox[0]);
  const h = Math.min(y1, a.bbox[3]) - Math.max(y0, a.bbox[1]);
  return w > 0 && h > 0 && w * h >= 0.8 * (x1 - x0) * (y1 - y0);
}
