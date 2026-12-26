import type { Reading } from "./types";

// "Can't tell" first (the teacher's choices), then page order, then top to bottom, left to right.
export function orderForReview(readings: Reading[]): Reading[] {
  return [...readings].sort((a, b) => {
    if (a.status !== b.status) return a.status === "cant_tell" ? -1 : 1;
    if (a.page !== b.page) return a.page - b.page;
    if (Math.abs(a.bbox[3] - b.bbox[3]) > 2) return b.bbox[3] - a.bbox[3];
    return a.bbox[0] - b.bbox[0];
  });
}

// The character a file gives when it can't say what a mark is, and the private ones a font makes up for itself.
const BROKEN = /[\uFFFD\uE000-\uF8FF]/;

/** Nobody can say where this piece's letters stand (session.py), so its box can't point at the page's own text. */
export const hasNoPlace = (r: Reading): boolean => r.why === "letters_not_sure";

/** My guess at a "Can't tell". A guess that holds a broken character is no guess: nobody can say it or check it. */
export function guessOf(r: Reading): string {
  const words = r.speech ?? "";
  return BROKEN.test(words) ? "" : words.trim();
}

// Plain-English reason for a "Can't tell", from the engine's `why` code.
export function whyText(r: Reading): string {
  switch (r.why) {
    case "low_confidence":
      return "I'm not sure how these marks fit together.";
    case "glyph_unused":
      return "Some marks were left over, so my reading may be missing a piece.";
    case "layout_mismatch":
      return "My reading doesn't line up with where the marks sit on the page.";
    case "unknown_symbol":
      return "There's a symbol here I don't know yet.";
    case "picture_only":
      return "This part is a picture, not text, so I can't read it.";
    case "page_commands_broken":
      return "The drawing commands on this page are damaged, so I'm not sure I saw every mark.";
    case "letters_not_sure":
      return "This file doesn't say how wide its letters are, so I can't be sure which ones stand here.";
    default: {
      // the engine's own note is shown only when it is a sentence, never when it looks like code
      const note = r.problems?.[0] ?? "";
      return /^[A-Za-z][A-Za-z0-9 ,.']* [A-Za-z0-9 ,.']+$/.test(note) ? note : "I'm not sure about this one.";
    }
  }
}
