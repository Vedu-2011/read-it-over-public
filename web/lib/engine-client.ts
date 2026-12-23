"use client";
import type { FixReport, FractionStyle, Reading } from "./types";

export interface Progress {
  step: number;
  total: number;
  label: string;
}

type Pending = {
  resolve: (v: unknown) => void;
  reject: (e: Error) => void;
  onProgress?: (p: Progress) => void;
};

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
      p.onProgress?.({ step: msg.step, total: msg.total, label: msg.label });
      return;
    }
    pending.delete(msg.id);
    if (msg.type === "done") p.resolve(msg.result);
    else p.reject(new Error(msg.message));
  };
  worker.onerror = (event) => {
    for (const p of pending.values()) p.reject(new Error(event.message || "The engine stopped."));
    pending.clear();
    worker = null;
  };
  return worker;
}

function call<T>(payload: Record<string, unknown>, onProgress?: (p: Progress) => void, transfer: Transferable[] = []): Promise<T> {
  const id = nextId++;
  return new Promise<T>((resolve, reject) => {
    pending.set(id, { resolve: resolve as (v: unknown) => void, reject, onProgress });
    getWorker().postMessage({ id, ...payload }, transfer);
  });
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
