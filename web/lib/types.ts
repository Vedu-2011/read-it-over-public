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
  | "letters_not_sure" // web/public/py/session.py: the file does not say how wide its letters are
  | "picture_only";

export interface Glyph {
  i: number;
  ch: string | null; // null = the font does not say what this mark is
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
  speech: string | null; // null = the engine has no words for it, not even a guess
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
  /** tag_why: on a page with its own tags, why a piece was left out ("already_spoken" = the file already had words for it) */
  formulas_skipped?: { id: string; why: string; tag_why?: string }[];
  pages_already_tagged?: number[];
  /** math the teacher added by hand: ids that are in the PDF, and the ones that could not go in, with why */
  added_written?: string[];
  added_skipped?: { id: string; why: string }[];
}

/** Math the app missed, pointed at and put into words by the teacher (engine/added.py). `box` is in PDF points. */
export interface AddedMath {
  id: string;
  page: number;
  box: [number, number, number, number];
  words: string;
  /** the marks it took when it was looked at: it keeps these, whatever is added or removed around it */
  holds?: Holds;
}

/** Places on the page as the engine counts them: letters and signs, drawn lines, pictures. */
export interface Holds {
  glyphs: number[];
  lines: number[];
  groups: number[];
}

/** What engine/added.py finds under a box. */
export interface Look {
  /** marks = letters and signs; hidden = a scan's hidden text; drawing = lines, shapes or a picture; nothing = no way to put it in the PDF */
  kind: "marks" | "hidden" | "drawing" | "nothing";
  /** tight around what is under the box; null when there is nothing */
  bbox: [number, number, number, number] | null;
  why: string;
  /** math already read that the box touches: its marks are never used twice */
  taken: { id: string; words: string }[];
  text: string;
  holds: Holds;
  /** the box covers a part of one drawing or picture that can have words as a whole: the box around all of it */
  whole: [number, number, number, number] | null;
  /** plain words the box only touches: their letters were left out */
  left: string[];
  /** my own reading of the marks, never a sure one; null = none */
  guess: string | null;
  /** what is in the box, word by word, when some of it is plain English; else empty */
  parts: { text: string; bbox: [number, number, number, number] }[];
  /** the letters and signs it took, where they are printed */
  marks: Reading["glyphs"];
}
