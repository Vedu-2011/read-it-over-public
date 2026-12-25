// A worksheet is read one page at a time. These are the small, pure parts of that: what is known about each page,
// how far the reading has come, and the plain sentence for a file I can't read.
import type { PageFacts } from "@/lib/engine-client";
import type { Reading } from "@/lib/types";
import type { PageText } from "@/lib/webcopy";
import { fixedScript, todayScript, type Line, type Mode } from "./script";
import type { PageInfo } from "./pages";

/** One page the reader is done with. */
export interface PageRead {
  readings: Reading[];
  facts: PageFacts;
  /** the reader stopped on this page: nothing on it was read, and it is said so */
  failed: boolean;
}

export const NO_FACTS: PageFacts = { picture: false, blank: false, tagged: false, broken: false, drawings: [], unread: [] };
export const FAILED_PAGE: PageRead = { readings: [], facts: NO_FACTS, failed: true };

export interface Problem {
  message: string;
  hint?: string;
  /** the file can't be used: offer the New York page. Not when the connection is what failed. */
  offerSample: boolean;
}

export const MAX_BYTES = 25 * 1024 * 1024;

const ZIP = [0x50, 0x4b]; // .docx, .pptx, .pages: all zip files
const OLE = [0xd0, 0xcf, 0x11, 0xe0]; // .doc
const startsWith = (bytes: Uint8Array, sig: number[]) => sig.every((b, i) => bytes[i] === b);

/** The plain sentence for a file that is not a PDF I can open, from its first bytes. Null = looks like a PDF. */
export function fileProblem(bytes: Uint8Array, size = bytes.length): Problem | null {
  if (size === 0) return { message: "That file is empty.", hint: "It has nothing inside. Download or save the worksheet again, then drop it here.", offerSample: true };
  if (size > MAX_BYTES) return { message: "That file is bigger than 25 MB.", hint: "Try a smaller worksheet, or split the PDF.", offerSample: true };
  if (new TextDecoder("latin1").decode(bytes.slice(0, 1024)).includes("%PDF-")) return null;
  const office = startsWith(bytes, OLE) || startsWith(bytes, ZIP);
  if (office) {
    return {
      message: "That's a Word or Office file, not a PDF.",
      hint: "Renaming it doesn't change what is inside. Open it, choose Save as PDF, and drop the new file here.",
      offerSample: true,
    };
  }
  return { message: "That file isn't a PDF.", hint: "Save the worksheet as a PDF first, then drop it here.", offerSample: true };
}

export const SCAN: Problem = {
  message: "I can't find any text in this file, so I can't read it.",
  hint: "It is most likely a scan, where each page is a picture. If you have the original (Word, Google Docs), save that as a PDF and drop it here.",
  offerSample: true,
};
export const LOCKED: Problem = {
  message: "This PDF is locked with a password.",
  hint: "Open it with the password, save a copy without one, and drop the copy here.",
  offerSample: true,
};
export const DAMAGED: Problem = {
  message: "I couldn't open this PDF.",
  hint: "It may be damaged. Save it again from the program that made it, then drop it here.",
  offerSample: true,
};
export const TRIPPED: Problem = {
  message: "Something in this PDF tripped me up.",
  hint: "The file may use a layout I don't handle yet. Save it again from the program that made it, or try the New York page.",
  offerSample: true,
};
export const NO_READER: Problem = {
  message: "I couldn't download the math reader.",
  hint: "Check your internet connection and try again. Your file was not sent anywhere.",
  offerSample: false,
};

/** Why a PDF did not open. When the page library itself did not come down, the file is fine and the connection is not. */
export function openProblem(raw: string): Problem {
  if (/Password/.test(raw)) return LOCKED;
  // openPdf says "Failed to fetch the page library" for every lost download; the rest are the browsers' own words
  if (/ChunkLoad|fake worker|dynamically imported|Importing a module script failed|Failed to fetch|Load failed|NetworkError/i.test(raw)) return NO_READER;
  return DAMAGED;
}

/** The reader's own error, turned into something a teacher can act on. The page library opened this file before the reader
 *  got it, so it needs no password: a lock here is always the kind that opens for anyone and only stops changes. */
export function engineProblem(raw: string): Problem {
  if (/fetch|network|import|Failed to load|Load failed|Could not load|NetworkError/i.test(raw) && !/ImportError|ModuleNotFound/.test(raw)) return NO_READER;
  if (/password|decrypt|cryptography|PyCryptodome|AES|encrypt/i.test(raw)) {
    return {
      message: "This PDF is protected against changes, so I can't fix it.",
      hint: "Open it, print it to a new PDF, and drop the new file here.",
      offerSample: true,
    };
  }
  return TRIPPED;
}

/** How many pages, from the front, are ready to hear: read by the engine and with their text in hand. */
export function readyPages(pages: (PageRead | null)[], texts: PageText[]): number {
  let n = 0;
  while (n < pages.length && pages[n] && texts[n]) n++;
  return n;
}

/** "Pages 4, 7 and 9" */
export function pageList(ns: number[]): string {
  if (ns.length === 1) return `Page ${ns[0]}`;
  return `Pages ${ns.slice(0, -1).join(", ")} and ${ns[ns.length - 1]}`;
}

export const pictureWords = (n: number) => `Page ${n} is a picture. I could not read it.`;
export const failedWords = (n: number) => `I could not read page ${n}.`;

/** The player's own line for a page it can't read, so the voice never passes one in silence. */
function noteLine(info: PageInfo, text: string): Line {
  return { page: info.n, text, note: true, pieces: [{ text, page: info.n, rect: [0, 0, info.w, info.h], start: 0 }] };
}

const cache = new WeakMap<PageText, Map<Mode, { page: PageRead; answers: string; lines: Line[] }>>();

/** What the voice reads on one page. Kept until that page's reading or answers change, so a new page costs one page of work. */
export function pageLines(mode: Mode, info: PageInfo, text: PageText, page: PageRead, answers: Record<string, string>): Line[] {
  if (page.failed || page.facts.picture) {
    const note = noteLine(info, page.failed ? failedWords(info.n) : pictureWords(info.n));
    // the math a person added to it is all I can say about a page like this
    return mode === "fixed" && page.readings.length ? [note, ...fixedScript([{ ...text, items: [] }], page.readings, answers)] : [note];
  }
  const mine = mode === "fixed" ? JSON.stringify(page.readings.map((r) => answers[r.id] ?? null)) : "";
  const kept = cache.get(text) ?? new Map();
  cache.set(text, kept);
  const old = kept.get(mode);
  if (old && old.page === page && old.answers === mine) return old.lines;
  const lines = mode === "today" ? todayScript([text], page.readings) : fixedScript([text], page.readings, answers);
  kept.set(mode, { page, answers: mine, lines });
  return lines;
}
