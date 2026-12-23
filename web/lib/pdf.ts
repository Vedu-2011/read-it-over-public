"use client";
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
  const m = await pdfjs();
  // one worker for every file: a second worksheet opens faster, and still opens if the internet has gone away
  if (!worker || worker.destroyed) {
    // pdf.js never asks for its worker again after one failed try, so make sure the file can be had before it asks
    const res = await fetch(WORKER_URL);
    if (!res.ok) throw new Error(`Failed to fetch the page library: ${res.status}`);
    await res.arrayBuffer();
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
    items.push({ str: it.str, x: e, y: f, w: it.width, h: it.height || Math.abs(d) });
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

/** What to cut out, in dots of the drawn page. Worked out after the page has been turned, so "both sides" means left and right
 *  as the teacher sees the page. On a turned page the lines may run up or down, so it shows as much on all four sides. `frame` is around the marks, inside the cut. */
export function cropBox([ax, ay, bx, by]: number[], width: number, height: number, aroundPt = 0, turned = false) {
  const scale = CROP_SCALE;
  const [x0, x1, y0, y1] = [Math.min(ax, bx), Math.max(ax, bx), Math.min(ay, by), Math.max(ay, by)];
  const padX = (PAD_PT + aroundPt) * scale;
  const padY = (PAD_PT + (turned ? aroundPt : aroundPt / 8)) * scale;
  const left = Math.max(0, Math.floor(x0 - padX));
  const top = Math.max(0, Math.floor(y0 - padY));
  const w = Math.min(width, Math.ceil(x1 + padX)) - left;
  const h = Math.min(height, Math.ceil(y1 + padY)) - top;
  const near = 3 * scale;
  const frame: [number, number, number, number] = [x0 - near - left, y0 - near - top, x1 - x0 + 2 * near, y1 - y0 + 2 * near];
  return { left, top, w, h, frame };
}

// One picture per expression, cut from the page as drawn (so the teacher sees exactly what was read).
// `aroundPt` also shows that much of the page on both sides, with a frame around the marks that were read. Someone who has
// to say the math needs what is printed next to it, like the blank in "__?__ x 3/6 = 15 x 1/6".
export async function cropReadings(doc: PdfDoc, readings: Reading[], aroundPt = 0): Promise<Record<string, string>> {
  const crops: Record<string, string> = {};
  const pages = [...new Set(readings.map((r) => r.page))];
  for (const n of pages) {
    if (n < 1 || n > doc.numPages) continue;
    const page = await doc.getPage(n);
    const viewport = page.getViewport({ scale: CROP_SCALE });
    const canvas = document.createElement("canvas");
    canvas.width = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);
    const ctx = canvas.getContext("2d");
    if (!ctx) continue;
    await page.render({ canvas, canvasContext: ctx, viewport }).promise;
    for (const r of readings.filter((x) => x.page === n)) {
      const [x0, y0, x1, y1] = r.bbox;
      const marks = [...viewport.convertToViewportPoint(x0, y0), ...viewport.convertToViewportPoint(x1, y1)] as number[];
      const { left, top, w, h, frame } = cropBox(marks, canvas.width, canvas.height, aroundPt, viewport.rotation % 360 !== 0);
      if (w <= 0 || h <= 0) continue;
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const cut = c.getContext("2d");
      cut?.drawImage(canvas, left, top, w, h, 0, 0, w, h);
      if (cut && aroundPt) {
        cut.strokeStyle = "#ff5a1f";
        cut.lineWidth = 1.2 * CROP_SCALE;
        cut.strokeRect(...frame);
      }
      crops[r.id] = c.toDataURL("image/png");
    }
    page.cleanup();
  }
  return crops;
}
