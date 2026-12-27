/** Sentences that more than one part of the fixer uses. Each is written once, here, so a change lands everywhere. */
export const STAYS = "Your file stays on this computer.";
export const CANT_YET = "I can’t read graphs, tables or scanned pages yet.";

/** Files that came with reading tags of their own. The engine keeps those tags and adds the math where it can show that is
    safe; whatever it leaves out is in the web copy. The extension uses these same sentences (extension/src/tagged.js). */
export const TAGGED_KEEP = "If a PDF already has reading tags, I keep them and add math where it’s safe.";
export const TAGGED_FILE = "This PDF came with its own reading tags, and I found no safe place in them for the math. So I put no new words in this PDF.";
export const TAGGED_SHORT = "This PDF came with its own reading tags, and I found no safe place in them for the math, so it goes in a web copy.";
export const TAGGED_NEED = "I found no safe place for this in the page's own reading tags, so your words go in the web copy, not in the PDF.";
export const taggedPage = (page: number, pieces: number) =>
  `Page ${page} came with its own reading tags. I found no safe place in them for ${pieces} ${pieces === 1 ? "piece" : "pieces"} of math, so ${pieces === 1 ? "it is" : "they are"} in the web copy only.`;
/** the file's own tags already had words for the math: nothing of it was changed */
export const spokenBefore = (n: number, all: boolean, open = 0) =>
  (all
    ? "This PDF already had words for the math I found, so I left it as it was. I did not check those words."
    : `This PDF already had words for ${n} of these pieces. I left ${n === 1 ? "that one as it was" : "those as they were"} and did not check the words.`) +
  (open ? ` That counts ${open === 1 ? "one" : open} I can't tell. If you answer ${open === 1 ? "it" : "those"}, your words go in the web copy only.` : "");
/** the same, for pieces the teacher answered: a file I fixed before keeps the words it got then */
export const keptBefore = (n: number) =>
  `This PDF already had words for ${n === 1 ? "one piece" : `${n} pieces`} you answered, and I left the old words in. Yours are in the web copy only. To put yours in a PDF, start from the original file.`;
export const KEPT_NEED = "This PDF already had words here, and I left them in. Yours go in the web copy only. To put yours in a PDF, start from the original file.";

/** Why a PDF with its own reading tags gets the web copy only. `added`: pieces a person added that did fit in the PDF.
 *  `unread`: spots I can't read, so "all of it" would be too much to say. */
export const taggedWords = (read: number, left: number, added = 0, unread = 0) =>
  `${added ? TAGGED_FILE.replace("I put no new words", "the math I found got no new words") : TAGGED_FILE} ${left === 0 ? (unread ? `The web copy has the ${read === 1 ? "one piece" : `${read} pieces`} I could read.` : "The web copy has all of it.") : `The web copy has the ${read} I read, and marks the ${left} I can't tell.`}`;
