// The fix report as the shipped engine writes it (docs/CONTRACTS.md), wider than lib/types FixReport.
import type { FixReport, Reading } from "@/lib/types";
import type { PageRead } from "./reading";
import type { Rect } from "./script";

export interface FullReport extends FixReport {
  pages_picture_only?: number[];
  /** formulas = the ids of the readings that could not be tagged */
  pages_not_fixed?: { page: number; formulas: string[]; why?: string }[];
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

/** Everything the finish says, counted from what was really read and really written. */
export interface Standing {
  found: number;
  /** readings with words: the engine was sure, or the teacher answered */
  read: number;
  left: number;
  /** of `read`, how many are in the fixed PDF (the report's own count once the PDF is written) */
  inPdf: number;
  /** nothing went into the PDF, and the only reason is tags that came with the file */
  allTagged: boolean;
  /** pages with math whose tags came with the file: the engine never writes over them */
  tagged: number[];
  picture: number[];
  failed: number[];
  drawings: { page: number; kinds: string[] }[];
  /** pages where the PDF writer gave up on some math, and how many pieces */
  notFixed: { page: number; pieces: number }[];
}

export function standing(pages: (PageRead | null)[], answers: Record<string, string>, report: FullReport | null): Standing {
  const s: Standing = { found: 0, read: 0, left: 0, inPdf: 0, allTagged: false, tagged: [], picture: [], failed: [], drawings: [], notFixed: [] };
  let readOnTagged = 0;
  pages.forEach((p, i) => {
    if (!p) return;
    const page = i + 1;
    const read = p.readings.filter((r) => r.status === "ok" || answers[r.id]).length;
    s.found += p.readings.length;
    s.read += read;
    if (p.failed) s.failed.push(page);
    if (p.facts.picture) s.picture.push(page);
    if (p.facts.tagged && p.readings.length) s.tagged.push(page);
    if (p.facts.tagged) readOnTagged += read;
    if (!p.facts.tagged && !p.facts.broken) s.inPdf += read;
    if (p.facts.drawings.length) s.drawings.push({ page, kinds: p.facts.drawings.map((d) => d.kind) });
  });
  s.left = s.found - s.read;
  if (report?.formulas_written) s.inPdf = report.formulas_written.length;
  s.allTagged = s.read > 0 && s.inPdf === 0 && readOnTagged === s.read;
  s.notFixed = (report?.pages_not_fixed ?? [])
    .filter((n) => !s.tagged.includes(n.page) && n.formulas.length > 0)
    .map((n) => ({ page: n.page, pieces: n.formulas.length }));
  return s;
}
