// A PDF that came with its own reading tags (the engine report's pages_already_tagged): the engine never writes over
// those yet, so the math on those pages can't go into the PDF. This file is the ONE place that decides what the
// extension then does, so the day branch `tagged` teaches the engine to write into tagged files, only this changes.
//
//   "web-copy" = the same as the website: say so plainly and offer the web copy, which has all the math.
//   "use-site" = say plainly to use the website for this file instead.
export const TAGGED_FILES = "web-copy";

// The website's address, for "use-site". Empty until the planner picks the production address.
export const SITE_URL = "";

const siteName = () => (SITE_URL ? `the Read It Over website (${SITE_URL.replace(/^https?:\/\//, "")})` : "the Read It Over website");

/** The note for a file where nothing could go into the PDF because of its own tags. `read`/`left` count pieces of math. */
export function allTaggedNote(read, left) {
  const start = "This PDF came with its own reading tags, and I don't write over those yet. So I can't put the math into this PDF.";
  if (TAGGED_FILES === "use-site") return `${start} Open it on ${siteName()} instead.`;
  if (left === 0) return `${start} The web copy has all of it.`;
  return `${start} The web copy has the ${read} that ${read === 1 ? "reads" : "read"} out loud, and marks the ${left} I can't tell.`;
}

/** The note for some tagged pages in a file whose other pages could be fixed. `list` = "Page 2" / "Pages 2 and 3". */
export function someTaggedNote(list, count) {
  const start = `${list} came with ${count === 1 ? "its" : "their"} own reading tags, and I don't write over those yet.`;
  if (TAGGED_FILES === "use-site") return `${start} For the math there, open this file on ${siteName()}.`;
  return `${start} The math there is in the web copy only.`;
}

/** Under a "Can't tell" card on a tagged page: where the typed words go. */
export const TAGGED_ANSWER_NOTE = "This page came with its own reading tags, so your words go in the web copy, not in the PDF.";

/** Whether to offer the web copy as the main download when nothing could go into the PDF. */
export const offerWebCopy = () => TAGGED_FILES === "web-copy";
