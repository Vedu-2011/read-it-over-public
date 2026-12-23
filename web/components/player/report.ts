// The fix report as the shipped engine writes it (docs/CONTRACTS.md), wider than lib/types FixReport.
import type { FixReport, Reading } from "@/lib/types";
import type { Rect } from "./script";

export interface FullReport extends FixReport {
  pages_picture_only?: number[];
  pages_not_fixed?: { page: number; formulas: number; why?: string }[];
  pages_with_unread_drawings?: { page: number; drawings: { bbox: Rect; kind: string; marks?: number }[] }[];
}

export interface Baked {
  engine: string;
  readings: { teacher: Reading[]; over: Reading[] };
  report: FullReport;
}

/** Same readings = same ids, same words, same status, same MathML. Used to check the shipped result against the live reader. */
export function sameReadings(a: Reading[], b: Reading[]): boolean {
  if (a.length !== b.length) return false;
  const byId = new Map(b.map((r) => [r.id, r]));
  return a.every((r) => {
    const o = byId.get(r.id);
    return !!o && o.speech === r.speech && o.status === r.status && o.mathml === r.mathml;
  });
}

/** Pages with no text at all are pictures, whatever else is known. Merged with the engine's own list. */
export function picturePages(report: FullReport | null, textCounts: number[]): number[] {
  const set = new Set(report?.pages_picture_only ?? []);
  textCounts.forEach((n, i) => {
    if (n === 0) set.add(i + 1);
  });
  return [...set].sort((x, y) => x - y);
}
