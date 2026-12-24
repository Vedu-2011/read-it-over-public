"use client";
// Page geometry and drawing for the player: where a PDF box sits on the drawn page, and the page itself on a canvas.
import type { Rect } from "./script";

type PdfJs = typeof import("pdfjs-dist");
export type PdfDoc = Awaited<ReturnType<PdfJs["getDocument"]>["promise"]>;

export interface PageInfo {
  n: number;
  /** drawn size at scale 1, in CSS px */
  w: number;
  h: number;
  /** pdf.js viewport transform at scale 1: PDF points → drawn px */
  t: number[];
}

export interface Box {
  left: number;
  top: number;
  width: number;
  height: number;
}

/** The middle of a box is within another one. */
export function inside(b: Box, frame: Box): boolean {
  const [x, y] = [b.left + b.width / 2, b.top + b.height / 2];
  return x >= frame.left && x <= frame.left + frame.width && y >= frame.top && y <= frame.top + frame.height;
}

/** A PDF box as percentages of the drawn page, so the overlay stays glued at every page width. */
export function boxOf(info: PageInfo, r: Rect, padPt = 0): Box {
  const [a, b, c, d, e, f] = info.t;
  const pts: [number, number][] = [
    [r[0] - padPt, r[1] - padPt],
    [r[2] + padPt, r[3] + padPt],
    [r[0] - padPt, r[3] + padPt],
    [r[2] + padPt, r[1] - padPt],
  ];
  const xs = pts.map(([x, y]) => a * x + c * y + e);
  const ys = pts.map(([x, y]) => b * x + d * y + f);
  const x0 = Math.min(...xs);
  const y0 = Math.min(...ys);
  return {
    left: (x0 / info.w) * 100,
    top: (y0 / info.h) * 100,
    width: ((Math.max(...xs) - x0) / info.w) * 100,
    height: ((Math.max(...ys) - y0) / info.h) * 100,
  };
}

export function boxStyle(b: Box): React.CSSProperties {
  return { left: `${b.left}%`, top: `${b.top}%`, width: `${b.width}%`, height: `${b.height}%` };
}

/** WCAG 2.5.8: a tap area is never smaller than 24 px. It is not drawn: the box you see is a separate layer that hugs
 *  the print, so the area can grow and move a little without the box leaving its marks. */
export const MIN_TAP_PX = 24;
export function tapStyle(b: Box, minPx = MIN_TAP_PX, nudge: Nudge = NO_NUDGE): React.CSSProperties {
  const w = `max(${b.width}%, ${minPx}px)`;
  const h = `max(${b.height}%, ${minPx}px)`;
  return {
    left: `calc(${b.left + b.width / 2}% - ${w} / 2 + ${nudge.x}px)`,
    top: `calc(${b.top + b.height / 2}% - ${h} / 2 + ${nudge.y}px)`,
    width: w,
    height: h,
  };
}

/** How far a tap area moves, in px, so it does not lie on its neighbour. */
export interface Nudge {
  x: number;
  y: number;
}
const NO_NUDGE: Nudge = { x: 0, y: 0 };
const TAP_GAP_PX = 0.5;
const TAP_CLOSE_ENOUGH_PX = 0.2;
const TAP_PASSES = 400;
/** The middle of the marks always stays at least this far inside their own tap area. */
const TAP_KEEP_PX = 4;
/** And no area ever moves further than this. */
const TAP_MAX_MOVE_PX = 10;

/** Answer choices printed close together (A, B, C, D) get grown tap areas that lie on each other on a phone. This
 *  spreads them apart a little, inside `frame` (the part of the page that shows). `crowded` means the print is too
 *  tight for that, so the page gets its big buttons underneath instead. */
export function spreadTaps(boxes: Box[], sheetW: number, sheetH: number, frame: Box = { left: 0, top: 0, width: 100, height: 100 }, minPx = MIN_TAP_PX): { nudges: Nudge[]; crowded: boolean } {
  const [fx0, fy0] = [(frame.left / 100) * sheetW, (frame.top / 100) * sheetH];
  const [fx1, fy1] = [fx0 + (frame.width / 100) * sheetW, fy0 + (frame.height / 100) * sheetH];
  const taps = boxes.map((b) => {
    const w = Math.max((b.width / 100) * sheetW, minPx);
    const h = Math.max((b.height / 100) * sheetH, minPx);
    const cx = ((b.left + b.width / 2) / 100) * sheetW;
    const cy = ((b.top + b.height / 2) / 100) * sheetH;
    const range = (c: number, size: number, lo: number, hi: number): [number, number] => {
      const room = Math.min(TAP_MAX_MOVE_PX, size / 2 - TAP_KEEP_PX);
      const min = Math.min(room, Math.max(-room, lo + size / 2 - c));
      return [min, Math.max(min, Math.min(room, hi - size / 2 - c))];
    };
    const t = { cx, cy, w, h, rx: range(cx, w, fx0, fx1), ry: range(cy, h, fy0, fy1), x: 0, y: 0 };
    t.x = hold(0, t.rx);
    t.y = hold(0, t.ry);
    return t;
  });
  let crowded = true;
  for (let pass = 0; pass < TAP_PASSES && crowded; pass++) {
    crowded = false;
    for (let i = 0; i < taps.length; i++) {
      for (let j = i + 1; j < taps.length; j++) {
        const [a, b] = [taps[i], taps[j]];
        const dx = b.cx + b.x - a.cx - a.x;
        const dy = b.cy + b.y - a.cy - a.y;
        const overX = (a.w + b.w) / 2 + TAP_GAP_PX - Math.abs(dx);
        const overY = (a.h + b.h) / 2 + TAP_GAP_PX - Math.abs(dy);
        if (overX <= TAP_CLOSE_ENOUGH_PX || overY <= TAP_CLOSE_ENOUGH_PX) continue;
        crowded = true;
        if (overY <= overX) {
          const push = ((dy < 0 ? -1 : 1) * overY) / 2;
          a.y = hold(a.y - push, a.ry);
          b.y = hold(b.y + push, b.ry);
        } else {
          const push = ((dx < 0 ? -1 : 1) * overX) / 2;
          a.x = hold(a.x - push, a.rx);
          b.x = hold(b.x + push, b.rx);
        }
      }
    }
  }
  return { nudges: taps.map(({ x, y }) => ({ x: Math.round(x * 100) / 100, y: Math.round(y * 100) / 100 })), crowded };
}

/** The math nearest to a tap, if the tap is close to any. Boxes that lie on each other: the one whose middle is nearer. x and y are % of the page. */
export function nearestTap(boxes: Box[], x: number, y: number, sheetW: number, sheetH: number, within = MIN_TAP_PX): number {
  let best = -1;
  let bestD = within;
  let bestMid = Infinity;
  boxes.forEach((b, k) => {
    const dx = (Math.max(b.left - x, 0, x - b.left - b.width) / 100) * sheetW;
    const dy = (Math.max(b.top - y, 0, y - b.top - b.height) / 100) * sheetH;
    const d = Math.hypot(dx, dy);
    const mid = Math.hypot(((b.left + b.width / 2 - x) / 100) * sheetW, ((b.top + b.height / 2 - y) / 100) * sheetH);
    if (d < bestD || (best >= 0 && d === bestD && mid < bestMid)) [best, bestD, bestMid] = [k, d, mid];
  });
  return best;
}

const hold = (v: number, [lo, hi]: [number, number]) => Math.max(lo, Math.min(hi, v));

/** Where the page camera sits: a translate in % of the frame, then a scale, with the origin at the top left. */
export interface Camera {
  x: number;
  y: number;
  s: number;
}
export const CAMERA_REST: Camera = { x: 0, y: 0, s: 1 };
/** The share of the frame width the line being read should fill. */
const CAMERA_FILL_PCT = 94;
/** Where the line sits from the top of the frame, in %. */
const CAMERA_EYE_PCT = 40;

/** Moves and scales the page so the line being read fills the frame, never showing past the page edge.
 *  `f` is the line's box on the full page; `crop` is the part of the page the frame shows, if any. */
export function cameraOn(f: Box, crop: Box | null, maxScale: number): Camera {
  const c = crop ?? { left: 0, top: 0, width: 100, height: 100 };
  const fl = ((f.left - c.left) / c.width) * 100;
  const ft = ((f.top - c.top) / c.height) * 100;
  const fw = (f.width / c.width) * 100;
  const fh = (f.height / c.height) * 100;
  const s = Math.max(1, Math.min(maxScale, CAMERA_FILL_PCT / Math.max(fw, 1)));
  const clamp = (v: number) => Math.min(0, Math.max(100 - 100 * s, v));
  return { x: clamp(50 - s * (fl + fw / 2)), y: clamp(CAMERA_EYE_PCT - s * (ft + fh / 2)), s };
}

export async function pageInfo(pdf: PdfDoc, n: number): Promise<PageInfo> {
  const page = await pdf.getPage(n);
  const vp = page.getViewport({ scale: 1 });
  return { n, w: vp.width, h: vp.height, t: [...vp.transform] };
}

const MAX_DPR = 2.5;

/** The widest canvas I draw, so a zoomed page stays sharp without eating memory. */
const MAX_CANVAS_PX = 4096;

/** Draws one page into a canvas at the size it is shown (sharp on retina screens). Returns false if it was called off. */
export async function drawPage(pdf: PdfDoc, n: number, canvas: HTMLCanvasElement, cssWidth: number, zoom: number, signal: AbortSignal): Promise<boolean> {
  const page = await pdf.getPage(n);
  if (signal.aborted) return false;
  const base = page.getViewport({ scale: 1 });
  const dpr = Math.min(MAX_DPR, window.devicePixelRatio || 1);
  const px = Math.min(MAX_CANVAS_PX, cssWidth * dpr * zoom);
  const viewport = page.getViewport({ scale: px / base.width });
  const off = document.createElement("canvas");
  off.width = Math.ceil(viewport.width);
  off.height = Math.ceil(viewport.height);
  const ctx = off.getContext("2d");
  if (!ctx) return false;
  const task = page.render({ canvas: off, canvasContext: ctx, viewport });
  const cancel = () => task.cancel();
  signal.addEventListener("abort", cancel, { once: true });
  try {
    await task.promise;
  } catch (err) {
    if (signal.aborted) return false;
    throw err;
  } finally {
    signal.removeEventListener("abort", cancel);
  }
  if (signal.aborted) return false;
  // swap in one go, so a resize never shows a blank page
  canvas.width = off.width;
  canvas.height = off.height;
  canvas.getContext("2d")?.drawImage(off, 0, 0);
  off.width = off.height = 0; // hand the memory back now, not when the browser gets to it
  return true;
}

/** A picture of the marks inside one box, cut from the drawn page, so the marks themselves can lift. */
export function cropBox(canvas: HTMLCanvasElement, b: Box): string | null {
  const x = Math.max(0, Math.floor((b.left / 100) * canvas.width));
  const y = Math.max(0, Math.floor((b.top / 100) * canvas.height));
  const w = Math.min(canvas.width - x, Math.ceil((b.width / 100) * canvas.width));
  const h = Math.min(canvas.height - y, Math.ceil((b.height / 100) * canvas.height));
  if (w <= 0 || h <= 0) return null;
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  c.getContext("2d")?.drawImage(canvas, x, y, w, h, 0, 0, w, h);
  return c.toDataURL("image/png");
}

export interface DrawingTag {
  /** how many drawings this tag speaks for; 0 = this one is covered by a neighbour's tag */
  count: number;
  /** hangs from the right edge of the drawing, so it never runs off the page */
  fromRight: boolean;
  /** where the tag could sit, best first: above the drawings, below them, beside them, a little higher, or inside the top edge */
  spots: Spot[];
}

/** A place for a tag. `end` = the tag hangs from the spot's right edge: its words end there, so a tag left of a drawing
 *  touches the drawing however short the words are. */
export interface Spot extends Box {
  end: boolean;
}

/** Drawings in one crowd (a picture made of parts, answer choices in a grid) share the first one's tag, so tags never pile
 *  up on each other or cover a neighbour. `room` is the size of a tag and `view` the part of the page on show, both in % of the page. */
export function drawingTags(boxes: Box[], room: { width: number; height: number }, view: Box): DrawingTag[] {
  const over = (a: Box, b: Box) => a.left < b.left + b.width && b.left < a.left + a.width && a.top < b.top + b.height && b.top < a.top + a.height;
  const crowds: { tag: DrawingTag; covers: Box[]; drawings: Box[] }[] = [];
  const tags = boxes.map((b) => {
    const fromRight = b.left + room.width > view.left + view.width;
    const top = b.top - room.height < view.top ? b.top : b.top - room.height;
    const at: Spot = { left: fromRight ? b.left + b.width - room.width : b.left, top, ...room, end: fromRight };
    const crowd = crowds.find((c) => c.covers.some((x) => over(at, x)));
    if (crowd) {
      crowd.tag.count++;
      crowd.covers.push(b);
      crowd.drawings.push(b);
      return { count: 0, fromRight, spots: [] };
    }
    const tag: DrawingTag = { count: 1, fromRight, spots: [at] };
    crowds.push({ tag, covers: [at, b], drawings: [b] });
    return tag;
  });
  for (const { tag, drawings } of crowds) {
    const [first] = drawings;
    const [at] = tag.spots;
    const left = Math.min(...drawings.map((d) => d.left));
    const right = Math.max(...drawings.map((d) => d.left + d.width));
    const bottom = Math.max(...drawings.map((d) => d.top + d.height));
    const inside = { ...at, top: first.top };
    const inView = (s: Box) => s.left >= view.left && s.left + s.width <= view.left + view.width && s.top >= view.top && s.top + s.height <= view.top + view.height;
    const free = (s: Box) => inView(s) && !boxes.some((x) => over(s, x));
    const farEdge: Spot = { ...at, left: right - room.width, end: true };
    const around: Spot[] = [
      at,
      { ...at, top: bottom },
      { ...farEdge, top: bottom },
      { ...at, left: right, top: first.top, end: false },
      { ...at, left: left - room.width, top: first.top, end: true },
      farEdge,
      ...[1, 2].flatMap((up) => [at, farEdge, { ...farEdge, left: farEdge.left + room.width / 4 }].map((s) => ({ ...s, top: at.top - room.height * up }))),
    ].filter(free);
    tag.spots = [...around, inside];
  }
  return tags;
}

const DARK = 150; // a pixel this dark or darker is ink, not paper or a light tint

/** How much print there is in one part of a drawn page, 0 to 1. */
export function inkIn(c: HTMLCanvasElement, b: Box): number {
  const x = Math.max(0, Math.floor((b.left / 100) * c.width));
  const y = Math.max(0, Math.floor((b.top / 100) * c.height));
  const w = Math.min(c.width - x, Math.ceil((b.width / 100) * c.width));
  const h = Math.min(c.height - y, Math.ceil((b.height / 100) * c.height));
  const ctx = w > 0 && h > 0 ? c.getContext("2d") : null;
  if (!ctx) return 0;
  const { data } = ctx.getImageData(x, y, w, h);
  let dark = 0;
  for (let i = 0; i < data.length; i += 4) if (data[i + 3] > 127 && (data[i] + data[i + 1] + data[i + 2]) / 3 < DARK) dark++;
  return dark / (w * h);
}

const CLEAR = 0.001; // a speck or the tip of a letter does not count
/** The first spot with no print under it, or else the one that hides the least. */
export function clearest(ink: number[]): number {
  const least = Math.min(...ink);
  return Math.max(0, ink.findIndex((n) => n <= Math.max(least, CLEAR)));
}
