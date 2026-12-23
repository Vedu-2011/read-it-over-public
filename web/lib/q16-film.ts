import { BARS, ORDER, PAGE_W, UNIT, type OrderMark } from "./q16-order";
import { cubicOut, mix, smooth, span } from "./motion/env";

/** The Question 16 film: one function from scroll progress (0..1) to a finished frame. The page is a DOM sheet and the
 *  marks are drawn on a canvas above it; both use the same camera, so a mark at home sits exactly on the page. */

/** Where each part of the film starts and ends, as shares of the whole scroll. */
export const CUT = {
  zoom: [0, 0.085], // the camera goes from the whole page into Question 16
  fall: [0.092, 0.128], // the printed page drops away and only the marks are left
  line: [0.12, 0.165], // the marks take their places in the stored order
  strip: [0.18, 0.67], // the stored order slides past
  gather: [0.68, 0.72], // it shrinks until the whole stored line is on screen
  home: [0.735, 0.785], // every mark swings home
  bar: [0.775, 0.797], // the fraction bars draw
  rise: [0.79, 0.83], // the page comes back under them
  words: [0.815, 0.85], // "four fourths"
  back: [0.885, 0.95], // the camera pulls back to the whole question
} as const;
export const AT_FIXED = 0.975;

const INK = [43, 37, 34];
const CREAM = [250, 246, 239];
const DIM = [96, 66, 52];
const PERSIMMON = [255, 91, 46];
const COBALT = [35, 64, 224];
type Rgb = readonly number[];
const rgb = (a: Rgb, b: Rgb = a, t = 0) => `rgb(${a.map((v, i) => Math.round(mix(v, b[i], t))).join(" ")})`;

/** Where the voice is: a mark lights up as its middle crosses this share of the screen width. */
const READ_LINE = 0.5;
const STEM_CAP_PT = 9.15;
const DIGIT_PT = 8.7;
const LIT_SCALE = 0.16;
const GATHERED_WIDTH = 0.93;
const WORDS_GROW = 0.2;
/** The gathered line stands in three rows, still in the stored order: the words, then the marks that start each row. */
const ROW_STARTS = ["q", "B2b"];
const ROW_DIGIT_H = 0.25;
/** On a tall screen every choice gets its own row. */
const TALL_ROW_STARTS = ["w3", "q", "A", "B", "C", "D"];
const TALL_ROW_Y = [0.1, 0.19, 0.29, 0.43, 0.57, 0.71, 0.85];
const TALL_ROW_DIGIT_H = 0.105;
/** "four fourths" in two lines, right of the printed "?", in points. */
const BIG_WORDS = { x: 272.4, y: 306.4, size: 7.4, width: 28 };
/** On a tall screen they stand under the fraction instead; y is their top edge. */
const TALL_BIG_WORDS = { x: 248, y: 321, size: 6 };
const TALL_WORDS_GROW = 0.7;

interface Cam { x: number; y: number; s: number; r: number; ax: number }
interface Slot { x: number; y: number; s: number }
export interface Frame {
  /** CSS transform for the page sheet, whose layout width is `sheetW`. */
  sheet: string;
  sheetShown: boolean;
  /** Screen y of the falling / rising page's top edge: above it is night, below it is paper. */
  edge: number;
  night: boolean;
  /** How much of the question printed above has been wiped off the page, so it never shows through the falling marks. */
  wiped: number;
  /** CSS transform for the big "four fourths", which stays beside the fraction as the camera pulls back. */
  bigWords: string;
  /** How far the strip has slid, px. */
  slid: number;
  /** How many of the stored words have passed the reading line. */
  saidWords: number;
}

export interface Film {
  sheetW: number;
  /** "four fourths" beside the fraction: font size in px at full zoom. */
  bigWordsPx: number;
  /** `glow` holds 0..1 for each of the five fractions: how strongly it is lit while its words are spoken. */
  draw: (ctx: CanvasRenderingContext2D, dpr: number, p: number, glow: readonly number[]) => Frame;
  /** The progress at which stored word k is on the reading line. */
  progressAtWord: (k: number) => number;
}

const center = (m: OrderMark) => [(m.box[0] + m.box[2]) / 2, (m.box[1] + m.box[3]) / 2] as const;

export function makeFilm(W: number, H: number, tall = false): Film {
  const paths = ORDER.map((m) => new Path2D(m.d));

  // --- the strip: every mark's place when the marks stand in one line, in px from the strip's own left end
  const U = tall ? Math.min(0.95 * H, 1.75 * W) : H; // what the strip is sized by: one and a half digits fill a phone
  const stemS = (0.17 * U) / STEM_CAP_PT;
  const digitS = (0.5 * U) / DIGIT_PT;
  const slots: Slot[] = [];
  let x = 0.036 * W;
  ORDER.forEach((m, i) => {
    const s = m.stem ? stemS : digitS;
    const w = (m.box[2] - m.box[0]) * s;
    if (i > 0) x += U * (m.stem ? 0.075 : ORDER[i - 1].stem ? 0.2 : /^[A-D]$/.test(m.id) ? 0.27 : 0.13);
    const y = m.stem
      ? (tall ? 0.52 : 0.735) * H - (310.5 - center(m)[1]) * s // stand the stem words on one baseline
      : (tall ? 0.4 : 0.45) * H;
    slots.push({ x: x + w / 2, y, s });
    x += w;
  });
  const travel = x - 0.72 * W;

  // --- gathered: the whole stored line at once, in rows that each fill the width
  const rowOf = (() => { let r = 0; const starts = tall ? TALL_ROW_STARTS : ROW_STARTS; return ORDER.map((m) => (starts.includes(m.id) ? ++r : r)); })();
  const gathered: Slot[] = ORDER.map((m, i) => {
    const row = ORDER.filter((_, k) => rowOf[k] === rowOf[i]);
    const pts = row.map((q) => q.box[2] - q.box[0]);
    const inkPt = pts.reduce((a, b) => a + b, 0);
    const wide = GATHERED_WIDTH * W;
    const s = m.stem ? wide / (inkPt + 4.6 * (row.length - 1)) : Math.min(((tall ? TALL_ROW_DIGIT_H : ROW_DIGIT_H) * H) / DIGIT_PT, (wide * 0.8) / inkPt);
    const gap = (wide - inkPt * s) / (row.length - 1);
    const k = row.indexOf(m);
    const left = (W - wide) / 2 + pts.slice(0, k).reduce((a, b) => a + b * s + gap, 0);
    const rowY = (tall ? TALL_ROW_Y[rowOf[i]] : [0.25, 0.45, 0.745][rowOf[i]]) * H;
    const y = m.stem ? rowY - (310.5 - center(m)[1]) * s : rowY;
    return { x: left + (pts[k] * s) / 2, y, s };
  });
  const slideAt = (p: number) => span(p, CUT.strip[0], CUT.strip[1]) * travel;

  // --- the cameras
  const sheet3 = Math.min((0.64 * W) / 311, (0.8 * H) / 200);
  const s1 = Math.min((0.88 * W) / 194, (0.84 * H) / 179);
  const tallOne = Math.min((0.8 * W) / 21, (0.45 * H) / 25.2);
  const tallAll = Math.min((0.93 * W) / 214, (0.4 * H) / 185);
  const words = tall ? TALL_BIG_WORDS : BIG_WORDS;
  const wordsGrow = tall ? TALL_WORDS_GROW : WORDS_GROW;
  const CAMS: Record<"far" | "close" | "one" | "all", Cam> = tall ? {
    far: { x: 215, y: 0.13 * (H / ((1.5 * W) / PAGE_W)), s: (1.5 * W) / PAGE_W, r: -0.07, ax: 0.5 },
    close: { x: 171, y: 383, s: (0.9 * W) / 194, r: 0, ax: 0.5 },
    one: { x: 259.6, y: 306.4 + (0.16 * H) / tallOne, s: tallOne, r: 0, ax: 0.5 },
    all: { x: 181, y: 383 - (0.115 * H) / tallAll, s: tallAll, r: 0, ax: 0.5 },
  } : {
    far: { x: 300, y: 0.4 * (H / ((0.66 * W) / PAGE_W)), s: (0.66 * W) / PAGE_W, r: -0.07, ax: 0.7 },
    close: { x: Math.max(171, W / 2 / s1 + 2), y: 383, s: s1, r: 0, ax: 0.5 },
    one: { x: 254.9, y: 306.4, s: Math.min((0.78 * H) / 25.2, (0.8 * W) / (BIG_WORDS.x + BIG_WORDS.width - 254.9)), r: 0, ax: 0.15 },
    all: { x: 0, y: 383, s: sheet3, r: 0, ax: 0.345 },
  };
  /** Zoom on a log scale (a steady push) while one point of the page holds still on screen. */
  const between = (a: Cam, b: Cam, t: number): Cam => {
    const s = a.s * (b.s / a.s) ** t;
    const k = (1 / s - 1 / a.s) / (1 / b.s - 1 / a.s);
    const mid = (c: Cam) => c.x + ((0.5 - c.ax) * W) / c.s;
    return { x: mix(mid(a), mid(b), k), y: mix(a.y, b.y, k), s, r: mix(a.r, b.r, t), ax: 0.5 };
  };
  const camAt = (p: number): Cam => {
    if (p < CUT.strip[0]) return between(CAMS.far, CAMS.close, smooth(span(p, ...CUT.zoom)));
    return between(CAMS.one, CAMS.all, smooth(span(p, ...CUT.back)));
  };
  const project = (c: Cam, px: number, py: number) => {
    const dx = (px - c.x) * c.s, dy = (py - c.y) * c.s;
    const cos = Math.cos(c.r), sin = Math.sin(c.r);
    return [W * c.ax + dx * cos - dy * sin, H / 2 + dx * sin + dy * cos] as const;
  };

  const frame = (p: number): Frame => {
    const c = camAt(p);
    const top = H / 2 - c.y * c.s;
    const fall = span(p, ...CUT.fall);
    const rise = span(p, ...CUT.rise);
    let edge = top;
    let drop = 0;
    if (p >= CUT.fall[0] && p < CUT.home[0]) { edge = mix(top, H + 40, fall ** 1.7); drop = edge - top; }
    else if (p >= CUT.home[0] && rise < 1) { edge = mix(H + 40, -40, smooth(rise)); drop = edge > 0 ? edge - top : 0; }
    else if (p >= CUT.home[0]) edge = -40;
    const slid = slideAt(p);
    const read = slid + READ_LINE * W;
    const [wx, wy] = project(c, words.x, words.y);
    return {
      bigWords: `translate(${wx}px, ${wy}px) rotate(${c.r}rad) scale(${(c.s / CAMS.one.s) * (1 + wordsGrow * span(p, ...CUT.back))}) translateY(${tall ? 0 : -50}%)`,
      sheet: `translate(${W * c.ax}px, ${H / 2 + drop}px) rotate(${c.r}rad) scale(${(c.s * PAGE_W) / sheetW}) translate(${(-c.x / PAGE_W) * sheetW}px, ${(-c.y / PAGE_W) * sheetW}px)`,
      wiped: smooth(span(p, CUT.zoom[1] - 0.02, CUT.fall[0])),
      sheetShown: edge < H + 30,
      edge: Math.min(edge, H),
      night: p > CUT.fall[0] && p < CUT.rise[1] && edge > 2,
      slid,
      saidWords: p < CUT.line[1] - 0.02 ? 0 : slots.filter((s) => s.x <= read).length,
    };
  };

  const sheetW = CAMS.all.s * PAGE_W;

  const draw = (ctx: CanvasRenderingContext2D, dpr: number, p: number, glow: readonly number[]): Frame => {
    const f = frame(p);
    const c = camAt(p);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const out = span(p, ...CUT.line);
    const back = span(p, ...CUT.home);
    const gather = smooth(span(p, ...CUT.gather));
    const n = ORDER.length;
    const placed = ORDER.map((m, i) => {
      const [mx, my] = center(m);
      // each mark leaves a moment after the one before it, and comes home the same way
      const tOut = smooth(span(out, (i / n) * 0.45, (i / n) * 0.45 + 0.55));
      const tHome = smooth(span(back, (i / n) * 0.3, (i / n) * 0.3 + 0.7));
      const t = back > 0 ? 1 - tHome : tOut;
      const [hx, hy] = project(c, mx, my);
      const slot = slots[i];
      const sx = slot.x - f.slid;
      const nx = (sx - W / 2) / W;
      const wave = Math.max(-1.2, Math.min(1.2, nx));
      const sy = slot.y + (m.stem ? 0 : wave * wave * 0.07 * H * (i % 2 ? 1 : -1));
      const gx = mix(sx, gathered[i].x, gather);
      const gy = mix(sy, gathered[i].y, gather);
      const gs = mix(slot.s, gathered[i].s, gather);
      const arc = Math.sin(t * Math.PI) * 0.12 * H * (i % 2 ? 1 : -1);
      const lit = 1 + (m.group >= 0 && t === 0 ? glow[m.group] * LIT_SCALE : 0);
      return {
        m, i,
        x: mix(hx, gx, t), y: mix(hy, gy, t) + arc,
        s: c.s * (gs / c.s) ** t * lit,
        r: mix(c.r, m.stem ? 0 : wave * 0.16 * (1 - gather), t) + Math.sin(t * Math.PI) * 0.5 * (i % 2 ? 1 : -1),
        said: gather > 0 ? 1 : cubicOut(span(f.slid + (READ_LINE + 0.05) * W - slot.x, 0, 0.1 * W)),
        t,
      };
    });
    const paint = (dark: boolean) => {
      for (const q of placed) {
        const half = Math.max(q.m.box[2] - q.m.box[0], q.m.box[3] - q.m.box[1]) * q.s;
        if (q.x + half < 0 || q.x - half > W || q.y + half < 0 || q.y - half > H) continue;
        const [mx, my] = center(q.m);
        ctx.save();
        ctx.translate(q.x, q.y);
        ctx.rotate(q.r);
        ctx.scale(q.s / UNIT, q.s / UNIT);
        ctx.translate(-mx * UNIT, -my * UNIT);
        if (dark) ctx.fillStyle = q.m.id === "q" ? rgb(PERSIMMON) : back > 0 ? rgb(CREAM) : rgb(CREAM, DIM, q.t * (1 - q.said) * (q.m.stem ? 0.6 : 1));
        else ctx.fillStyle = p > CUT.home[0] && q.m.group >= 0 ? rgb(COBALT) : rgb(INK);
        ctx.fill(paths[q.i], "evenodd");
        ctx.restore();
      }
      const grow = p < CUT.home[0] ? 1 - smooth(span(p, CUT.line[0], CUT.line[0] + 0.02)) : cubicOut(span(p, ...CUT.bar));
      if (grow <= 0) return;
      BARS.forEach((b, i) => {
        const [bx, by] = project(c, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2);
        const lit = 1 + glow[i] * LIT_SCALE;
        ctx.save();
        ctx.translate(bx, by);
        ctx.rotate(c.r);
        ctx.scale(c.s * grow * lit, c.s * lit);
        ctx.fillStyle = dark ? rgb(CREAM) : p > CUT.home[0] ? rgb(COBALT) : rgb(INK);
        ctx.fillRect((b[0] - b[2]) / 2, (b[1] - b[3]) / 2, b[2] - b[0], b[3] - b[1]);
        ctx.restore();
      });
    };
    const edge = Math.max(0, Math.min(H, f.edge));
    if (edge > 0) { ctx.save(); ctx.beginPath(); ctx.rect(0, 0, W, edge); ctx.clip(); paint(true); ctx.restore(); }
    if (edge < H) { ctx.save(); ctx.beginPath(); ctx.rect(0, edge, W, H - edge); ctx.clip(); paint(false); ctx.restore(); }
    return f;
  };

  const progressAtWord = (k: number) => {
    const slot = slots[Math.max(0, Math.min(slots.length - 1, k))];
    const t = Math.max(0, Math.min(1, (slot.x + 6 - READ_LINE * W) / travel));
    return mix(CUT.strip[0] + 0.005, CUT.strip[1] - 0.006, t);
  };

  return { sheetW, bigWordsPx: words.size * CAMS.one.s, draw, progressAtWord };
}
