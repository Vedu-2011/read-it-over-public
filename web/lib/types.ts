// The Reading shape from docs/CONTRACTS.md (plus fh1's added fields from docs/PROGRESS.md). Never rename a field.
/** How fractions are said (docs/CONTRACTS.md "Spoken style"): "teacher" = "four fourths" (default), "over" = "four over four". */
export type FractionStyle = "teacher" | "over";

export type Why =
  | null
  | "low_confidence"
  | "glyph_unused"
  | "layout_mismatch"
  | "unknown_symbol"
  | "page_commands_broken"
  | "picture_only";

export interface Glyph {
  i: number;
  ch: string;
  bbox: [number, number, number, number];
  size: number;
  font: string;
}

export interface Reading {
  doc: string;
  page: number; // 1-based
  id: string;
  bbox: [number, number, number, number]; // PDF points, origin bottom-left
  glyphs: Glyph[];
  tree: unknown;
  speech: string;
  mathml: string;
  status: "ok" | "cant_tell";
  why: Why;
  confidence: number; // NOT calibrated (fh1): never show it as a percentage
  problems?: string[];
  mode?: string;
}

export interface FixReport {
  version?: string;
  formulas_written?: string[];
  formulas_skipped?: { id: string; why: string }[];
  pages_already_tagged?: number[];
}
