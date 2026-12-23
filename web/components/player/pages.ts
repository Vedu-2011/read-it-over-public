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

/** WCAG 2.5.8: on a phone the tap area is never smaller than 24 px, grown evenly around the marks so it stays
 *  centred on them. On a big screen the marks are far enough apart that the box can hug the print (minPx 0). */
export const MIN_TAP_PX = 24;
export function tapStyle(b: Box, minPx = MIN_TAP_PX): React.CSSProperties {
  const w = `max(${b.width}%, ${minPx}px)`;
  const h = `max(${b.height}%, ${minPx}px)`;
  return {
    left: `calc(${b.left + b.width / 2}% - ${w} / 2)`,
    top: `calc(${b.top + b.height / 2}% - ${h} / 2)`,
    width: w,
    height: h,
  };
}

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
