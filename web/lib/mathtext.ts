// Which letters of the page's own text belong to a piece of math, and which are just words beside it.
// A PDF often keeps both in one run of text ("Answer: 5 x 8 = 40."). The reader says exactly which marks it took
// (Reading.glyphs), so each run is cut there: no word next to the math is lost, and no math is printed twice.
import { back, byTurn, turnItems, turnReadings } from "./turn";
import type { TextItem } from "./webcopy";
import { hasNoPlace } from "./readings";
import type { Reading } from "./types";

/** A run of the page's text. `math` = the id of the reading that took these marks; without it these are the page's own words. */
export interface OwnedItem extends TextItem {
  math?: string;
  /** printed right up against the math before it, with no space ("40 hours" + ".") */
  glued?: boolean;
}

interface Mark {
  ch: string;
  x: number;
  w: number;
  y: number;
  id: string;
}

/** a mark its font has no name for: it still takes up its place in the line */
const NO_NAME = "\uFFFD";
const EDGE_PT = 1;
/** a mark belongs to a line of text when their middles are this close, as a share of the text height */
const SAME_LINE = 0.75;
const WRONG_LETTER = 0.5; // the same measure: prefer a line that has this letter in it
/** points a guess about places may be off before "the same letter further away" loses to "another letter right here" */
const OTHER_LETTER_PT = 14;
const NO_PLACE_PT = 40;

/** a full stop or comma kept as its own run, printed this close to the math, reads as part of the same line of words */
const CLOSING = /^[.,;:?!)]/;
const TOUCH_PT = 1.5;

const NARROW = /[ilj.,:;'|!]/;
const SLIM = /[ /()ftrI[\]-]/;
const WIDE = /[mwMW]/;
const BROAD = /[A-Z×÷=+–−<>]/;
/** About how wide a letter is next to the others. PDF.js gives the width of a run, not of its letters. */
const share = (c: string) => (NARROW.test(c) ? 0.26 : SLIM.test(c) ? 0.32 : WIDE.test(c) ? 0.85 : BROAD.test(c) ? 0.64 : 0.54);

const DASHES = /[\u2010-\u2015\u2212]/g;
const plain = (c: string) => c.normalize("NFKC").replace(DASHES, "-");
const same = (a: string, b: string) => a === b || plain(a) === plain(b);

/** The place of every letter in a run, guessed from its letters and scaled to the run's real width. */
function places(item: TextItem): { ch: string; x: number; mid: number; end: number }[] {
  const chars = [...item.str];
  const total = chars.reduce((n, c) => n + share(c), 0) || 1;
  let x = item.x;
  return chars.map((ch) => {
    const w = (share(ch) / total) * item.w;
    const at = { ch, x, mid: x + w / 2, end: x + w };
    x += w;
    return at;
  });
}

/** For each mark (left to right) the letter of the run it is. Order is kept, and gaps between marks count more than places. */
function match(letters: ReturnType<typeof places>, marks: Mark[]): (number | null)[] {
  const spots = letters.flatMap((l, k) => (l.ch.trim() ? [{ ...l, k }] : []));
  type Cell = { cost: number; from: number };
  // rows[m][s] = the cheapest way to have mark m sit on spot s, or (last column) on no letter at all
  const none = spots.length;
  const rows: Cell[][] = [];
  const middle = (m: Mark) => m.x + m.w / 2;
  marks.forEach((m, mi) => {
    const row: Cell[] = [];
    for (let s = 0; s <= none; s++) {
      const place = s === none ? NO_PLACE_PT : (same(spots[s].ch, m.ch) ? 0 : OTHER_LETTER_PT) + Math.abs(spots[s].mid - middle(m)) * 0.25;
      let best: Cell = mi === 0 ? { cost: place, from: -1 } : { cost: Infinity, from: -1 };
      if (mi > 0)
        for (let p = 0; p <= none; p++) {
          const before = rows[mi - 1][p];
          // once a mark has no letter its place in the order is gone, so the next one is judged by its place alone
          if (s !== none && p !== none && p >= s) continue;
          const gap = s === none || p === none ? 0 : Math.abs(spots[s].mid - spots[p].mid - (middle(m) - middle(marks[mi - 1])));
          const cost = before.cost + place + gap;
          if (cost < best.cost) best = { cost, from: p };
        }
      row.push(best);
    }
    rows.push(row);
  });
  const out: (number | null)[] = marks.map(() => null);
  let at = rows[rows.length - 1].reduce((b, c, i, all) => (c.cost < all[b].cost ? i : b), 0);
  for (let mi = marks.length - 1; mi >= 0; mi--) {
    out[mi] = at === none ? null : spots[at].k;
    at = rows[mi][at].from;
  }
  // two marks on one letter can only come from a mark in between that had no letter: the later one gives way
  const used = new Set<number>();
  return out.map((k) => (k === null || used.has(k) ? null : (used.add(k), k)));
}

function middleInside(it: TextItem, b: Reading["bbox"]): boolean {
  const [cx, cy] = [it.x + it.w / 2, it.y + (it.h || 10) / 2];
  return cx >= b[0] - EDGE_PT && cx <= b[2] + EDGE_PT && cy >= b[1] - EDGE_PT && cy <= b[3] + EDGE_PT;
}

/** The page's text with every run cut where math starts and ends. `readings` = the ones on this page.
 *  A piece whose place nobody knows takes no text: it could be the wrong words. */
export function ownText(items: TextItem[], onPage: Reading[]): OwnedItem[] {
  const out = new Map<TextItem, OwnedItem[]>();
  // text that stands sideways is looked at as if the page were turned to it: its place is where it starts and the way it runs
  for (const [t, some] of byTurn(items, (it) => it.turn ?? 0)) {
    const found = ownStraight(turnItems(some, t), turnReadings(onPage, t));
    some.forEach((it, k) => out.set(it, turnItems(found[k], back(t))));
  }
  return items.flatMap((it) => out.get(it)!);
}

function ownStraight(items: TextItem[], onPage: Reading[]): OwnedItem[][] {
  const readings = onPage.filter((r) => !hasNoPlace(r));
  if (!readings.length) return items.map((it) => [it]);
  const real = items.filter((it) => it.str.trim());
  const marksOf = new Map<TextItem, Mark[]>();
  for (const r of readings)
    for (const g of r.glyphs ?? []) {
      const chars = [...(g.ch ?? NO_NAME)].filter((c) => c.trim());
      const w = (g.bbox[2] - g.bbox[0]) / (chars.length || 1);
      const [x, y] = [(g.bbox[0] + g.bbox[2]) / 2, (g.bbox[1] + g.bbox[3]) / 2];
      let home: TextItem | null = null;
      let least = SAME_LINE + WRONG_LETTER;
      for (const it of real) {
        if (x < it.x - EDGE_PT || x > it.x + it.w + EDGE_PT) continue;
        const h = it.h || 10;
        const off = Math.abs(y - (it.y + h / 2)) / h;
        if (off > SAME_LINE) continue;
        const cost = off + (chars.some((c) => [...it.str].some((o) => same(o, c))) ? 0 : WRONG_LETTER);
        if (cost < least) [home, least] = [it, cost];
      }
      if (home && chars.length) marksOf.set(home, [...(marksOf.get(home) ?? []), ...chars.map((ch, k) => ({ ch, x: g.bbox[0] + k * w, w, y, id: r.id }))]);
    }
  return items.map((it) => (it.str.trim() ? cut(it, marksOf.get(it), readings) : []));
}

function cut(it: TextItem, marks: Mark[] | undefined, readings: Reading[]): OwnedItem[] {
  if (!marks) {
    // math a person boxed by hand comes without its marks: its text was cut free already (components/player/add.ts)
    const boxed = readings.find((r) => !r.glyphs?.length && middleInside(it, r.bbox));
    if (boxed) return [{ ...it, math: boxed.id }];
    const touches = CLOSING.test(it.str) && readings.some((r) => Math.abs(it.x - r.bbox[2]) <= TOUCH_PT && it.y < r.bbox[3] && it.y + (it.h || 10) > r.bbox[1]);
    return [touches ? { ...it, glued: true } : it];
  }
  const ids = new Set(marks.map((m) => m.id));
  const letters = places(it);
  const count = letters.filter((l) => l.ch.trim()).length;
  // the everyday case: the whole run is one piece of math
  if (ids.size === 1 && marks.length >= count) return [{ ...it, math: marks[0].id }];
  const sorted = [...marks].sort((a, b) => a.x - b.x);
  const owner: (Mark | null)[] = letters.map(() => null);
  match(letters, sorted).forEach((k, m) => {
    if (k !== null) owner[k] = sorted[m];
  });
  const runs: { from: number; to: number; id?: string }[] = [];
  letters.forEach((l, k) => {
    const last = runs[runs.length - 1];
    const id = owner[k]?.id;
    if (last && (last.id === id || !l.ch.trim())) last.to = k + 1;
    else runs.push({ from: k, to: k + 1, id });
  });
  const start = (run: (typeof runs)[number]) => (run.id ? owner[run.from]!.x : letters[run.from].x);
  return runs.flatMap((run, n) => {
    const str = letters.slice(run.from, run.to).map((l) => l.ch).join("");
    if (!str.trim()) return [];
    const before = runs[n - 1];
    const lastMark = (r: typeof run) => owner.slice(r.from, r.to).reduce<Mark | null>((m, o) => o ?? m, null)!;
    const x = run.id ? start(run) : before?.id ? lastMark(before).x + lastMark(before).w : letters[run.from].x;
    const next = runs[n + 1];
    const end = run.id ? lastMark(run).x + lastMark(run).w : next ? start(next) : it.x + it.w;
    const glued = !run.id && !!before?.id && !!letters[run.from - 1]?.ch.trim() && !!str[0].trim();
    return [{ ...it, str, x, w: Math.max(0.1, end - x), ...(run.id ? { math: run.id } : {}), ...(glued ? { glued } : {}) }];
  });
}
