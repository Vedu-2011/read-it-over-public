"use client";
import { standsThere, type Measure } from "./place";
import { turnOf } from "./turn";
import type { Reading } from "./types";
import type { PageText } from "./webcopy";

type PdfJs = typeof import("pdfjs-dist");
type PdfDoc = Awaited<ReturnType<PdfJs["getDocument"]>["promise"]>;

const WORKER_URL = "/pdf.worker.min.mjs";
let lib: Promise<PdfJs> | null = null;
let worker: InstanceType<PdfJs["PDFWorker"]> | null = null;
function pdfjs(): Promise<PdfJs> {
  if (!lib) {
    lib = import("pdfjs-dist").then((m) => {
      m.GlobalWorkerOptions.workerSrc = WORKER_URL;
      return m;
    });
    lib.catch(() => {
      lib = null; // no internet just now: the next file tries again
    });
  }
  return lib;
}

export function looksLikePdf(bytes: Uint8Array): boolean {
  const head = new TextDecoder().decode(bytes.slice(0, 1024));
  return head.includes("%PDF-");
}

export async function openPdf(bytes: Uint8Array): Promise<PdfDoc> {
  // whatever goes wrong while the page library comes down is the connection, however this browser words it
  const lost = (err: unknown) => {
    throw new Error("Failed to fetch the page library", { cause: err });
  };
  const m = await pdfjs().catch(lost);
  // one worker for every file: a second worksheet opens faster, and still opens if the internet has gone away
  if (!worker || worker.destroyed) {
    // pdf.js never asks for its worker again after one failed try, so make sure the file can be had before it asks
    await fetch(WORKER_URL).then((res) => (res.ok ? res.arrayBuffer() : lost(res.status))).catch(lost);
    worker = new m.PDFWorker();
  }
  return m.getDocument({ data: bytes.slice(), worker }).promise;
}

// Text of one page in PDF points (bottom-left origin).
export async function pageText(doc: PdfDoc, n: number): Promise<PageText> {
  const page = await doc.getPage(n);
  const tc = await page.getTextContent();
  const items = [];
  for (const it of tc.items) {
    if (!("str" in it)) continue;
    const [, , , d, e, f] = it.transform as number[];
    const turn = turnOf(it.transform as number[]);
    items.push({ str: it.str, x: e, y: f, w: it.width, h: it.height || Math.abs(d), ...(turn ? { turn } : {}) });
  }
  return { page: n, items };
}

// Text of every page, for the scan check and the web copy.
export async function pageTexts(doc: PdfDoc): Promise<PageText[]> {
  const out: PageText[] = [];
  for (let n = 1; n <= doc.numPages; n++) out.push(await pageText(doc, n));
  return out;
}

const CROP_SCALE = 3;
const PAD_PT = 5;
const FRAME_PT = 3; // the frame stands this far off the marks
/** On the card one point of the page is this many screen pixels, so a fraction is about as tall as a thumb. */
const SHOW_PX_PER_PT = 4.4;
const MAX_CROP_PX = 12_000_000; // phones refuse much larger canvases
const WORD_GAP_PT = 2; // blank paper this wide is a space between words, not between letters
const INK = 215; // darker than this is a mark on the paper

export interface Crop {
  src: string;
  /** how wide it is meant to be shown, in screen pixels */
  width: number;
  height: number;
  /** where the marks that were read sit in the cut, in % of it. The card draws the frame, so it can change once answered. */
  frame?: { left: number; top: number; width: number; height: number };
}

/** What to cut out, in dots of the drawn page. Worked out after the page has been turned, so "both sides" means left and right
 *  as the teacher sees the page. On a turned page the lines may run up or down, so it shows as much on all four sides. `frame` is around the marks, inside the cut. */
export function cropBox([ax, ay, bx, by]: number[], width: number, height: number, aroundPt = 0, turned = false, scale = CROP_SCALE) {
  const [x0, x1, y0, y1] = [Math.min(ax, bx), Math.max(ax, bx), Math.min(ay, by), Math.max(ay, by)];
  const padX = (PAD_PT + aroundPt) * scale;
  const padY = (PAD_PT + (turned ? aroundPt : aroundPt / 8)) * scale;
  const left = Math.max(0, Math.floor(x0 - padX));
  const top = Math.max(0, Math.floor(y0 - padY));
  const w = Math.min(width, Math.ceil(x1 + padX)) - left;
  const h = Math.min(height, Math.ceil(y1 + padY)) - top;
  const near = FRAME_PT * scale;
  const frame: [number, number, number, number] = [x0 - near - left, y0 - near - top, x1 - x0 + 2 * near, y1 - y0 + 2 * near];
  return { left, top, w, h, frame };
}

/** Where a cut should start and end so it holds whole words and no wide empty paper. `ink` says which rows (or columns) have
 *  marks, `from` and `to` are the frame. A word or a line sliced by the edge is left out when a gap parts it from the rest. */
export function trimCut(ink: boolean[], from: number, to: number, gap: number, pad: number): [number, number] {
  /** walks from the edge at `ink[0]` toward `stop` and gives the first place worth showing */
  const start = (marks: boolean[], stop: number) => {
    let at = 0;
    if (marks[0]) {
      let blank = 0;
      for (let i = 0; i < stop; i++) {
        blank = marks[i] ? 0 : blank + 1;
        if (blank >= gap) {
          at = i;
          break;
        }
      }
      if (!at) return 0; // it runs right up to the math without a gap, so all of it stays
    }
    while (at < stop && !marks[at]) at++;
    return Math.max(0, at - pad);
  };
  const last = ink.length;
  const lo = start(ink, Math.max(0, Math.floor(from)));
  const hi = last - start([...ink].reverse(), Math.max(0, Math.floor(last - to)));
  return [Math.min(lo, Math.max(0, Math.floor(from))), Math.max(hi, Math.min(last, Math.ceil(to)))];
}

function rowsAndColumns(ctx: CanvasRenderingContext2D, w: number, h: number) {
  const { data } = ctx.getImageData(0, 0, w, h);
  const dark = (x: number, y: number) => {
    const i = (y * w + x) * 4;
    return data[i + 3] > 40 && Math.min(data[i], data[i + 1], data[i + 2]) < INK;
  };
  return {
    rows: Array.from({ length: h }, (_, y) => {
      for (let x = 0; x < w; x++) if (dark(x, y)) return true;
      return false;
    }),
    columns: (y0: number, y1: number) =>
      Array.from({ length: w }, (_, x) => {
        for (let y = y0; y < y1; y++) if (dark(x, y)) return true;
        return false;
      }),
  };
}

/** The same letters the page library draws when a font brings none of its own. */
const LIKE: Record<string, string> = { serif: "Times, 'Times New Roman', serif", monospace: "Courier, 'Courier New', monospace" };

/** Tells whether the reader's boxes on one page are on their math, by the page's own text. */
async function checker(page: Awaited<ReturnType<PdfDoc["getPage"]>>) {
  const tc = await page.getTextContent();
  const ctx = document.createElement("canvas").getContext("2d");
  const family = new Map<object, string>();
  const items = tc.items.flatMap((it) => {
    if (!("str" in it)) return [];
    const [a, b, , d, x, y] = it.transform as number[];
    if (b || a <= 0 || d <= 0) return []; // turned or mirrored text: its letters don't run along the line
    const item = { str: it.str, x, y, w: it.width, h: d };
    family.set(item, LIKE[tc.styles[it.fontName]?.fontFamily] ?? "Helvetica, Arial, sans-serif");
    return [item];
  });
  const known = new Map<string, number>();
  const measure: Measure = (text, item) => {
    const font = `100px ${family.get(item)}`;
    let w = known.get(font + text);
    if (w === undefined && ctx) {
      ctx.font = font;
      known.set(font + text, (w = ctx.measureText(text).width));
    }
    return w ?? 0;
  };
  return (r: Pick<Reading, "glyphs">) => standsThere(r, items, measure);
}

/** Are these marks drawn where the reader says they are? Only a clear no counts. */
export async function drawnThere(doc: PdfDoc, n: number, glyphs: Reading["glyphs"]): Promise<boolean> {
  if (!glyphs.length) return true;
  return checker(await doc.getPage(n)).then((isThere) => isThere({ glyphs }), () => true);
}

// One picture per expression, cut from the page as drawn (so the teacher sees exactly what was read).
// `aroundPt` also shows that much of the page on both sides, and says where the marks that were read are, for a frame. Someone who has
// to say the math needs what is printed next to it, like the blank in "__?__ x 3/6 = 15 x 1/6".
// A piece whose box is not on its math gets no picture at all.
export async function cropReadings(doc: PdfDoc, readings: Reading[], aroundPt = 0): Promise<Record<string, Crop>> {
  const crops: Record<string, Crop> = {};
  const pages = [...new Set(readings.map((r) => r.page))];
  const sharp = SHOW_PX_PER_PT * Math.min(2, window.devicePixelRatio || 1);
  for (const n of pages) {
    if (n < 1 || n > doc.numPages) continue;
    const page = await doc.getPage(n);
    const isThere = await checker(page).catch(() => null);
    for (const r of readings.filter((x) => x.page === n)) {
      if (r.glyphs.length && isThere && !isThere(r)) continue;
      const cutAt = (scale: number) => {
        const viewport = page.getViewport({ scale });
        const [x0, y0, x1, y1] = r.bbox;
        const marks = [...viewport.convertToViewportPoint(x0, y0), ...viewport.convertToViewportPoint(x1, y1)] as number[];
        return { viewport, box: cropBox(marks, Math.ceil(viewport.width), Math.ceil(viewport.height), aroundPt, viewport.rotation % 360 !== 0, scale) };
      };
      const first = cutAt(sharp).box;
      const scale = sharp * Math.min(1, Math.sqrt(MAX_CROP_PX / Math.max(1, first.w * first.h)));
      const { viewport, box } = cutAt(scale);
      const { left, top, w, h, frame } = box;
      if (w <= 0 || h <= 0) continue;
      // only the cut is drawn, never the whole page at this size
      const drawn = document.createElement("canvas");
      drawn.width = w;
      drawn.height = h;
      const ctx = drawn.getContext("2d", { willReadFrequently: true });
      if (!ctx) continue;
      await page.render({ canvas: drawn, canvasContext: ctx, viewport, transform: [1, 0, 0, 1, -left, -top] }).promise;
      let [x0, x1, y0, y1] = [0, w, 0, h];
      if (aroundPt) {
        const { rows, columns } = rowsAndColumns(ctx, w, h);
        const [gap, pad] = [Math.round(WORD_GAP_PT * scale), Math.round(PAD_PT * scale)];
        [y0, y1] = trimCut(rows, frame[1], frame[1] + frame[3], gap, pad);
        [x0, x1] = trimCut(columns(y0, y1), frame[0], frame[0] + frame[2], gap, pad);
      }
      const c = document.createElement("canvas");
      c.width = x1 - x0;
      c.height = y1 - y0;
      const cut = c.getContext("2d");
      if (!cut) continue;
      cut.drawImage(drawn, -x0, -y0);
      const show = SHOW_PX_PER_PT / scale;
      crops[r.id] = { src: c.toDataURL("image/png"), width: Math.round(c.width * show), height: Math.round(c.height * show) };
      if (aroundPt) {
        const [across, down] = [100 / c.width, 100 / c.height];
        crops[r.id].frame = { left: (frame[0] - x0) * across, top: (frame[1] - y0) * down, width: frame[2] * across, height: frame[3] * down };
      }
    }
    page.cleanup();
  }
  return crops;
}
