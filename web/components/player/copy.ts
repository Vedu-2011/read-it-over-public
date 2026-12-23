/** Sentences that more than one part of the fixer uses. Each is written once, here, so a change lands everywhere. */
export const STAYS = "Your file stays on this computer.";
export const CANT_YET = "I can’t read graphs, tables or scanned pages yet.";

/** Files that came with reading tags of their own. The rule is changing in another job: these are its only sentences. */
export const TAGGED_FILE = "This PDF came with its own reading tags, and I don't write over those yet. So I can't put the math into this PDF.";
export const taggedPages = (list: string, one: boolean) =>
  `${list} came with ${one ? "its" : "their"} own reading tags, and I don't write over those yet. The math there is in the web copy only.`;
export const TAGGED_LIMIT = "PDFs with their own reading tags get a web copy.";
export const TAGGED_SHORT = "This PDF came with its own reading tags, so the math goes in a web copy, not in the PDF.";
export const TAGGED_NEED = "This page came with its own reading tags, so your words go in the web copy, not in the PDF.";
