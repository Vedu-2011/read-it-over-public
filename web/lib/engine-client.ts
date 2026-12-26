"use client";
import type { AddedMath, FixReport, FractionStyle, Look, Reading } from "./types";

export interface Progress {
  step: number;
  total: number;
  label: string;
  /** how much of the reader has come down, once some of it has */
  percent?: number;
}

type Pending = {
  resolve: (v: unknown) => void;
  reject: (e: Error) => void;
  onProgress?: (p: Progress) => void;
  timer?: ReturnType<typeof setTimeout>;
  /** work on one page or one fix: it can hang, so a newer file does not wait for it forever */
  canHang: boolean;
};

/** The reader took too long or stopped, and was shut down. Open the file again to carry on. */
export const OLD_WORK = "The reader was stuck on older work.";

export class EngineStopped extends Error {
  name = "EngineStopped";
}

/** After one of these, the Python runtime answers nothing any more, so it has to start again. */
const FATAL = /fatally failed|out of memory|memory access out of bounds|call stack|unreachable/i;
/** The worker could not start, because a download was lost. Half a start can still be running in it, so the next try gets a new worker. */
const NOT_STARTED = /^Could not load /;

let worker: Worker | null = null;
let nextId = 1;
const pending = new Map<number, Pending>();

function getWorker(): Worker {
  if (worker) return worker;
  worker = new Worker("/engine-worker.js", { type: "module" });
  worker.onmessage = (event: MessageEvent) => {
    const msg = event.data;
    const p = pending.get(msg.id);
    if (!p) return;
    if (msg.type === "progress") {
      p.onProgress?.({ step: msg.step, total: msg.total, label: msg.label, percent: msg.percent });
      return;
    }
    pending.delete(msg.id);
    clearTimeout(p.timer);
    if (msg.type === "done") return p.resolve(msg.result);
    if (FATAL.test(msg.message) || NOT_STARTED.test(msg.message)) {
      shutDown(msg.message);
      return p.reject(new EngineStopped(msg.message));
    }
    p.reject(new Error(msg.message));
  };
  // an error with no words: the worker's own file did not come down
  worker.onerror = (event) => shutDown(event.message || "Could not load the reader.");
  return worker;
}

/** Ends the worker for good, so a page that hangs can never hang the rest. The next call starts a new one. */
function shutDown(why: string) {
  worker?.terminate();
  worker = null;
  const waiting = [...pending.values()];
  pending.clear();
  for (const p of waiting) {
    clearTimeout(p.timer);
    p.reject(new EngineStopped(why));
  }
}

function call<T>(payload: Record<string, unknown>, onProgress?: (p: Progress) => void, transfer: Transferable[] = [], timeoutMs = 0): Promise<T> {
  const id = nextId++;
  return new Promise<T>((resolve, reject) => {
    const timer = timeoutMs ? setTimeout(() => shutDown("The reader took too long."), timeoutMs) : undefined;
    pending.set(id, { resolve: resolve as (v: unknown) => void, reject, onProgress, timer, canHang: timeoutMs > 0 });
    getWorker().postMessage({ id, ...payload }, transfer);
  });
}

/** A newer file (or a new reading of this one) is waiting behind old work. The old work gets a moment to end on its own,
 *  which is much faster than starting the reader again; if it is stuck, the reader starts again. */
export function hurryOldWork(graceMs: number) {
  for (const p of pending.values()) {
    if (!p.canHang) continue;
    clearTimeout(p.timer);
    p.timer = setTimeout(() => shutDown(OLD_WORK), graceMs);
  }
}

export function loadEngine(onProgress?: (p: Progress) => void) {
  return call<{ engineSha: string }>({ cmd: "load" }, onProgress);
}

export function readPdf(bytes: Uint8Array, name: string, style: FractionStyle, onProgress?: (p: Progress) => void) {
  const copy = bytes.slice(); // the worker gets its own copy; the page keeps the original for crops and fix
  return call<{ readings: Reading[]; engineSha: string }>({ cmd: "read", bytes: copy, name, style }, onProgress, [copy.buffer]);
}

export function fixPdf(bytes: Uint8Array, readings: Reading[], answers: Record<string, string>) {
  const copy = bytes.slice();
  return call<{ bytes: Uint8Array; report: FixReport; engineSha: string }>(
    { cmd: "fix", bytes: copy, readings, answers },
    undefined,
    [copy.buffer],
  );
}

/** What the reader knows about one page besides its math. */
export interface PageFacts {
  /** nothing on it is text: a scan or a pasted picture */
  picture: boolean;
  /** nothing on it at all */
  blank: boolean;
  /** someone already put reading tags on it; the engine keeps those and adds the math where that is safe */
  tagged: boolean;
  /** its drawing commands are damaged, so the engine leaves it alone */
  broken: boolean;
  drawings: { bbox: [number, number, number, number]; kind: string }[];
  /** pieces whose place on the page nobody knows: a font there is not one of the standard ones and does not say how wide its letters are */
  lost?: string[];
  /** spots that look like math or words but hold no letters, so the reader can't read them */
  unread: { bbox: [number, number, number, number]; kind: "drawn" | "picture" }[];
}

/** Opens a file in the reader. `skip` = pages that stopped the reader before. */
export function openInEngine(doc: number, bytes: Uint8Array, name: string, skip: number[], onProgress?: (p: Progress) => void) {
  const copy = bytes.slice();
  return call<{ pages: number; engineSha: string }>({ cmd: "open", doc, bytes: copy, name, skip }, onProgress, [copy.buffer]);
}

export function readPage(doc: number, page: number, style: FractionStyle, timeoutMs: number) {
  return call<{ page: number; readings: Reading[]; facts: PageFacts; engineSha: string }>({ cmd: "readPage", doc, page, style }, undefined, [], timeoutMs);
}

/** `skip` = every page I told the teacher I did not read. Nothing on those is changed. */
export function fixOpen(doc: number, readings: Reading[], answers: Record<string, string>, skip: number[], timeoutMs: number, added: AddedMath[] = []) {
  return call<{ bytes: Uint8Array; report: FixReport; engineSha: string }>({ cmd: "fixOpen", doc, readings, answers, skip, added }, undefined, [], timeoutMs);
}

/** What is under a box the teacher put on a page, in PDF points. */
export function lookAt(
  doc: number, page: number, box: AddedMath["box"], readings: Reading[], answers: Record<string, string>, added: AddedMath[],
  style: FractionStyle, timeoutMs: number,
) {
  return call<Look>({ cmd: "look", doc, page, box, readings, answers, added, style }, undefined, [], timeoutMs);
}

export type PhraseKind = "fraction" | "power" | "root" | "mixed";

/** A fraction, power, root or mixed number in the app's own wording, from its parts. "" = the parts need words of their own. */
export function phraseFor(doc: number, kind: PhraseKind, parts: string[], style: FractionStyle, timeoutMs: number) {
  return call<{ words: string }>({ cmd: "phrase", doc, kind, parts, style }, undefined, [], timeoutMs);
}
