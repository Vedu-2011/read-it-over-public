// The fix report as the shipped engine writes it (docs/CONTRACTS.md), wider than lib/types FixReport.
import type { FixReport, Reading } from "@/lib/types";
import { stoodInFor, type Added } from "./add";
import type { PageRead } from "./reading";
import type { Rect } from "./script";

export interface FullReport extends FixReport {
  pages_picture_only?: number[];
  /** formulas = the ids of the readings that could not be tagged */
  pages_not_fixed?: { page: number; formulas: string[]; why?: string }[];
  /** one row for each page that came with its own tags: how many pieces went in, were already spoken, or were left out */
  pages_written_into_tags?: { page: number; written: number; already_spoken: number; left: number }[];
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
  /** pieces I could not tell that a person has put into words by hand (they count as neither read nor left) */
  replaced: number;
  /** math a person added by hand: how many, and how many of those are in the fixed PDF. Never part of the counts above. */
  added: number;
  addedInPdf: number;
  /** readings with words: the engine was sure, or the teacher answered */
  read: number;
  left: number;
  /** of `read`, how many the engine put into the fixed PDF */
  inPdf: number;
  /** of `read`, how many the file came with words for, so the engine left them. Nobody checked that those words are the right ones. */
  spoken: number;
  /** pieces nobody has answered that the file came with words for all the same (a file I fixed before): an answer to one goes in the web copy only */
  openSpoken: number;
  /** the same for pieces a person answered: the file keeps its old words, so theirs are not in the PDF. Also in `tagLeft`. */
  kept: string[];
  /** the PDF is not written yet and some of its math sits in tags that came with the file: only the writer knows if it fits */
  pending: boolean;
  /** nothing went into the PDF, and the only reason is tags that came with the file */
  allTagged: boolean;
  /** pages with math whose tags came with the file: I never claim what those said before */
  tagged: number[];
  /** pages with their own tags where the engine left math out, how many pieces, and which ones */
  tagLeft: { page: number; pieces: number; ids: string[] }[];
  picture: number[];
  failed: number[];
  drawings: { page: number; kinds: string[] }[];
  /** pages with spots I can't read and nobody has put into words yet */
  unread: { page: number; spots: number }[];
  /** pages where the PDF writer gave up on some math, and how many pieces */
  notFixed: { page: number; pieces: number }[];
}

export function standing(pages: (PageRead | null)[], answers: Record<string, string>, report: FullReport | null, added: Added[] = []): Standing {
  const s: Standing = { found: 0, replaced: 0, added: added.length, addedInPdf: 0, read: 0, left: 0, inPdf: 0, spoken: 0, openSpoken: 0, kept: [], pending: false, allTagged: false, tagged: [], tagLeft: [], picture: [], failed: [], drawings: [], unread: [], notFixed: [] };
  const written = new Set(report?.formulas_written ?? []);
  const skipped = report?.formulas_skipped ?? [];
  const spoken = new Set(skipped.filter((f) => f.why === "page_already_tagged" && f.tag_why === "already_spoken").map((f) => f.id));
  const hasWords = new Set(skipped.filter((f) => f.tag_why === "already_spoken").map((f) => f.id));
  const stoodIn = stoodInFor(added, pages.flatMap((p) => p?.readings ?? []));
  pages.forEach((p, i) => {
    if (!p) return;
    const page = i + 1;
    const read = p.readings.filter((r) => r.status === "ok" || answers[r.id]);
    s.found += p.readings.length;
    s.read += read.length;
    if (p.failed) s.failed.push(page);
    if (p.facts.picture) s.picture.push(page);
    if (p.facts.tagged && p.readings.length) s.tagged.push(page);
    if (!p.facts.broken) s.inPdf += read.length; // until the PDF is written; then the report's own count, below
    if (p.facts.tagged && !p.facts.broken && !report && read.length) s.pending = true;
    if (p.facts.tagged && !p.facts.broken && report) {
      s.openSpoken += p.readings.filter((r) => r.status !== "ok" && !answers[r.id] && !stoodIn.has(r.id) && hasWords.has(r.id)).length;
      const had = read.filter((r) => !written.has(r.id) && spoken.has(r.id));
      s.kept.push(...had.filter((r) => answers[r.id]).map((r) => r.id));
      s.spoken += had.filter((r) => !answers[r.id]).length;
      const ids = read.filter((r) => !written.has(r.id) && (!spoken.has(r.id) || answers[r.id])).map((r) => r.id);
      if (ids.length) s.tagLeft.push({ page, pieces: ids.length, ids });
    }
    if (p.facts.drawings.length) s.drawings.push({ page, kinds: p.facts.drawings.map((d) => d.kind) });
    if (p.facts.unread.length) s.unread.push({ page, spots: p.facts.unread.length });
  });
  s.replaced = [...stoodIn].filter((id) => !answers[id]).length;
  s.left = s.found - s.read - s.replaced;
  // until the PDF is written I count on every piece going in; then the report says which ones did
  s.addedInPdf = added.length - (report?.added_skipped ?? []).filter((x) => added.some((a) => a.id === x.id)).length;
  if (report?.formulas_written) s.inPdf = report.formulas_written.length;
  s.allTagged = s.read > 0 && s.inPdf === 0 && !s.kept.length && s.tagLeft.reduce((n, t) => n + t.pieces, 0) === s.read;
  s.notFixed = (report?.pages_not_fixed ?? [])
    .filter((n) => n.formulas.length > 0)
    .map((n) => ({ page: n.page, pieces: n.formulas.length }));
  return s;
}
