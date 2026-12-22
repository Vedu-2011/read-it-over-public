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
    default:
      return r.problems?.[0] || "I'm not sure about this one.";
  }
}
