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
      const [ax, ay] = viewport.convertToViewportPoint(x0 - PAD_PT - aroundPt, y0 - PAD_PT - aroundPt / 8) as number[];
      const [bx, by] = viewport.convertToViewportPoint(x1 + PAD_PT + aroundPt, y1 + PAD_PT + aroundPt / 8) as number[];
      const rect = [ax, ay, bx, by];
      const left = Math.max(0, Math.floor(Math.min(rect[0], rect[2])));
      const top = Math.max(0, Math.floor(Math.min(rect[1], rect[3])));
      const w = Math.min(canvas.width - left, Math.ceil(Math.abs(rect[2] - rect[0])));
      const h = Math.min(canvas.height - top, Math.ceil(Math.abs(rect[3] - rect[1])));
      if (w <= 0 || h <= 0) continue;
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const cut = c.getContext("2d");
      cut?.drawImage(canvas, left, top, w, h, 0, 0, w, h);
      if (cut && aroundPt) {
        const [px, py] = viewport.convertToViewportPoint(x0 - 3, y0 - 3) as number[];
        const [qx, qy] = viewport.convertToViewportPoint(x1 + 3, y1 + 3) as number[];
        cut.strokeStyle = "#ff5a1f";
        cut.lineWidth = 1.2 * CROP_SCALE;
        cut.strokeRect(Math.min(px, qx) - left, Math.min(py, qy) - top, Math.abs(qx - px), Math.abs(qy - py));
      }
      crops[r.id] = c.toDataURL("image/png");
    }
    page.cleanup();
  }
  return crops;
}
