// Getting the PDF behind a link, and saying plainly why it didn't work when it doesn't.
// Each problem is one sentence and one next step, in the same shape as the website's (components/player/reading.ts).
import { MAX_BYTES } from "./site/reading.js";

const SAVE_IT = "Open the PDF in a tab, save it to this computer, then choose or drop the saved file here.";

export const OFFLINE = {
  message: "You're offline, so I can't download this PDF.",
  hint: "Connect to the internet and try again. Or choose a PDF you already saved on this computer: that works offline.",
  retry: true,
};
export const WEB_PAGE = {
  message: "That link opens a web page, not a PDF.",
  hint: "Open the page, find the link to the PDF itself, and right-click that one. If the site wants you to sign in first, open the PDF in a tab, save it, and choose it here.",
};
export const REFUSED = { message: "That website wouldn't let me download the PDF.", hint: SAVE_IT };
export const GONE = { message: "That PDF isn't at this link anymore.", hint: "Ask for a new link, or choose a copy you saved." };
export const TOO_BIG = { message: "That file is bigger than 25 MB.", hint: "Try a smaller worksheet, or split the PDF." };
export const NOT_WEB = { message: "I can only open web addresses.", hint: "Choose the file from this computer instead." };
export const STOPPED = { message: "The download stopped part way.", hint: "Try again. If it keeps stopping, save the PDF and choose it here.", retry: true };
export const NO_DOWNLOAD = { message: "I couldn't download this PDF.", hint: SAVE_IT, retry: true };

/** A status the website answered with, in plain words. */
export function statusProblem(status) {
  if (status === 401 || status === 403) return REFUSED;
  if (status === 404 || status === 410) return GONE;
  return { message: "I couldn't download this PDF.", hint: `The website answered ${status}. ${SAVE_IT}`, retry: status >= 500 };
}

/** True when the first bytes are a web page, not a file. */
export function looksLikeHtml(bytes) {
  const head = new TextDecoder("latin1").decode(bytes.slice(0, 512)).trimStart().toLowerCase();
  return head.startsWith("<!doctype html") || head.startsWith("<html") || (head.startsWith("<") && head.includes("<body"));
}

/** The address as a URL, or null when it isn't a web address I can open. */
export function webAddress(text) {
  const url = URL.canParse(text) ? new URL(text) : null;
  return url && /^https?:$/.test(url.protocol) ? url : null;
}

/** The download carries nothing about the person: no cookies, no sign-in, not where it was asked from, and no copy is kept. */
const PLAIN = { credentials: "omit", referrerPolicy: "no-referrer", cache: "no-store" };

/** A website that sends nothing for this long has stopped. */
export const QUIET_MS = 60_000;

/**
 * Downloads `url`. Resolves { bytes } or { problem } or { blocked: true } (the browser stopped the request: either the
 * site doesn't allow it, or Chrome wants the visitor's OK for this site first). `mayRead(address, redirected)` gets the
 * address the file really came from, and false means it is not this download's to read. `signal` ends a download nobody
 * waits for. For the network check: `movedTo` is the last address a website passed the download on to, and `unseen` means
 * the request failed, so nobody can tell if it was passed on.
 */
export async function download(url, { onLine = navigator.onLine, fetchImpl = fetch, mayRead = async () => true, signal, quietMs = QUIET_MS } = {}) {
  if (!webAddress(url)) return { problem: NOT_WEB };
  if (!onLine) return { problem: OFFLINE };
  if (signal?.aborted) return { blocked: true }; // ended before it began: nothing is asked for
  const stop = new AbortController();
  signal?.addEventListener("abort", () => stop.abort(), { once: true });
  let quiet;
  let tooQuiet = false;
  const heard = () => {
    clearTimeout(quiet);
    quiet = setTimeout(() => { tooQuiet = true; stop.abort(); }, quietMs);
  };
  heard();
  try {
    return await get(url, fetchImpl, mayRead, stop, heard, () => tooQuiet);
  } finally {
    clearTimeout(quiet);
  }
}

async function get(url, fetchImpl, mayRead, stop, heard, tooQuiet) {
  let res;
  try {
    res = await fetchImpl(url, { ...PLAIN, signal: stop.signal });
  } catch {
    if (navigator.onLine === false) return { problem: OFFLINE, unseen: true };
    return { ...(tooQuiet() ? { problem: STOPPED } : { blocked: true }), unseen: true };
  }
  heard();
  return { ...(await read(res, res.url || url, mayRead, stop, heard)), movedTo: res.redirected ? res.url : null };
}

async function read(res, from, mayRead, stop, heard) {
  if (!(await mayRead(from, res.redirected))) {
    stop.abort();
    return { blocked: true };
  }
  if (!res.ok) return { problem: statusProblem(res.status) };
  const type = (res.headers.get("content-type") || "").toLowerCase();
  if (type.includes("text/html")) {
    stop.abort();
    return { problem: WEB_PAGE };
  }
  // A big file is turned away before it is downloaded, when the website says its size up front.
  const size = Number(res.headers.get("content-length") || 0);
  if (size > MAX_BYTES) {
    stop.abort();
    return { problem: TOO_BIG };
  }
  let bytes;
  try {
    bytes = await readCapped(res, stop, heard);
  } catch {
    return { problem: navigator.onLine === false ? OFFLINE : STOPPED }; // the connection dropped part way
  }
  if (!bytes) return { problem: TOO_BIG };
  if (looksLikeHtml(bytes)) return { problem: WEB_PAGE };
  return { bytes };
}

/** Reads the body, stopping at 25 MB, so a file whose size wasn't announced is never downloaded whole. */
async function readCapped(res, stop, heard) {
  if (!res.body) {
    const all = new Uint8Array(await res.arrayBuffer());
    return all.length > MAX_BYTES ? null : all;
  }
  const reader = res.body.getReader();
  const parts = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    heard();
    total += value.length;
    if (total > MAX_BYTES) {
      stop.abort();
      return null;
    }
    parts.push(value);
  }
  const out = new Uint8Array(total);
  let at = 0;
  for (const p of parts) {
    out.set(p, at);
    at += p.length;
  }
  return out;
}
