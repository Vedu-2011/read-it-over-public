// The extension's fix page: get the PDF (a link, a chosen or dropped file, or the sample), read it with the engine in a
// worker, show the finish line the website shows, let the teacher settle "Can't tell" items, and save the fixed copy.
// The reader starts loading the moment this page opens, so it is usually ready by the time a file is chosen.
import * as pdfjs from "./vendor/pdfjs/pdf.min.mjs";
import { DAMAGED, engineProblem, fileProblem, LOCKED, NO_READER, pictureWords, SCAN } from "./site/reading.js";
import { fixedScript, pickExample, todayScript } from "./site/script.js";
import { buildWebCopy } from "./site/webcopy.js";
import { orderForReview } from "./site/readings.js";
import { standing } from "./site/report.js";
import { download as downloadUrl, NO_DOWNLOAD, NOT_WEB, webAddress } from "./get-pdf.js";
import { el, finishModel, notes, renderCount, renderDownloads, renderMap, renderNeeds, renderNotes, renderPages, renderPair, renderSay } from "./fix-view.js";
import { askChrome, forgetSites, watchSites } from "./site-ok.js";
import { baseName, fileNameFromUrl, networkSummary } from "./util.js";

pdfjs.GlobalWorkerOptions.workerSrc = "vendor/pdfjs/pdf.worker.min.mjs";

const $ = (id) => document.getElementById(id);
const src = new URLSearchParams(location.search).get("src");
const SAMPLE = "samples/ny2023-grade3-page9.pdf";
const READER_FAILED = {
  message: "The math reader didn't start.",
  hint: "Close this tab and open it again. If it keeps happening, reload Read It Over on chrome://extensions.",
  offerSample: false, // the sample needs the same reader
};
const UNREADABLE = { message: "I couldn't open that file.", hint: "Check that it is still there, then choose it again." };
const VIEWS = ["start", "permission", "loading", "error", "results"];

const state = {
  name: "", bytes: null, texts: [], picture: [], readings: [], crops: {}, picks: {}, style: "teacher",
  runId: 0, reading: false, report: null, fixed: null, fixing: null, fixError: null, sample: false,
  stop: null, fromLink: false,
};
// What Chrome's own list of requests leaves out, kept as long as this page is open (the network check at the end).
const trail = { movedTo: [], unseen: false };

/** Another file is on its way: a download nobody waits for anymore ends here. */
function newRun() {
  state.stop?.abort();
  state.stop = null;
  state.fromLink = false;
  return ++state.runId;
}

// ---------- the engine worker: started now, so Python loads while the visitor finds a file ----------
const worker = new Worker("engine-worker.js", { type: "module" });
let nextId = 1;
const pending = new Map();
worker.onmessage = (e) => {
  const m = e.data;
  const p = pending.get(m.id);
  if (!p) return;
  if (m.type === "progress") return p.onProgress?.(m);
  pending.delete(m.id);
  m.type === "done" ? p.resolve(m.result) : p.reject(new Error(m.message));
};
// If the worker can't load or Chrome stops it, every waiting call fails (and later ones fail at once) instead of
// leaving the page on the loading screen.
let workerStopped = null;
function stopAll(why) {
  workerStopped = new Error(why);
  for (const p of pending.values()) p.reject(workerStopped);
  pending.clear();
}
worker.onerror = (e) => { e.preventDefault?.(); stopAll("The reader stopped."); };
worker.onmessageerror = () => stopAll("The reader sent a message I couldn't read.");
function call(payload, onProgress) {
  if (workerStopped) return Promise.reject(workerStopped);
  const id = nextId++;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject, onProgress });
    worker.postMessage({ id, ...payload });
  });
}

const boot = { step: 0, total: 3, label: "Starting", done: false, failed: false };
function showBoot() {
  for (const bars of document.querySelectorAll(".pl-boot")) {
    bars.hidden = boot.done; // as on the site: the three bars are only the reader getting ready, never the file
    [...bars.children].forEach((b, i) => {
      b.toggleAttribute("data-done", boot.done || i < boot.step - 1);
      b.toggleAttribute("data-now", !boot.done && !boot.failed && i === boot.step - 1);
    });
  }
  $("warm-label").textContent = boot.failed ? READER_FAILED.message
    : boot.done ? "The reader is ready. Choose a PDF and it starts at once."
    : `Getting the reader ready on this computer: step ${Math.max(1, boot.step)} of ${boot.total}.`;
  if (!$("loading").hidden && state.reading) $("load-label").textContent = loadingWords();
}
const booted = call({ cmd: "boot" }, (p) => { Object.assign(boot, { step: p.step, total: p.total, label: p.label }); showBoot(); })
  .then(() => { boot.done = true; showBoot(); })
  .catch((err) => { console.error("Read It Over reader did not start", err); boot.failed = true; showBoot(); throw err; });
booted.catch(() => {});
showBoot();

function loadingWords() {
  if (!boot.done) return `Starting the math reader, step ${Math.max(1, boot.step)} of ${boot.total}: ${boot.label}.`;
  const n = state.texts.length;
  return `Reading the math on ${n === 1 ? "this page" : `${n} pages`}.`;
}

// ---------- views ----------
function say(text) { $("status").textContent = text; }
function view(name) { for (const v of VIEWS) $(v).hidden = v !== name; }

function fail(problem) {
  view("error");
  $("error-msg").textContent = problem.message;
  $("error-hint").textContent = problem.hint || "";
  $("retry").hidden = !(problem.retry && src);
  $("error-sample").hidden = problem.offerSample === false;
  $("error-sample").className = `${$("retry").hidden ? "pl-btn" : "pl-btn-quiet"} pl-btn-big`; // one main button at a time
  $("error").focus();
  say(`${problem.message} ${problem.hint || ""}`);
}

/** fail(), but only while this file is still the one on screen (an older file's error never covers a newer one). */
function failFor(id, problem) {
  if (id === state.runId) fail(problem);
}

function startOver() {
  newRun();
  Object.assign(state, { reading: false, bytes: null, readings: [], picks: {}, report: null, fixed: null, fixing: null, fixError: null });
  history.replaceState(null, "", "fix.html");
  view("start");
  $("choose").focus();
  say("Ready for another worksheet.");
}

// ---------- getting the PDF ----------
// A download only uses an OK this tab was given for it (site-ok.js). `ok` is that OK, and ends with the download.
const tidy = forgetSites(); // sites left over from a tab closed too early
async function fromUrl(url, ok = null) {
  const id = newRun();
  const address = webAddress(url);
  if (!address) return fail(NOT_WEB);
  const name = fileNameFromUrl(url);
  showLoading(name, `Downloading ${name} from ${address.host}.`);
  const stop = state.stop = new AbortController();
  await tidy;
  let got, askAgain, sites;
  try {
    sites = await watchSites(ok?.site);
    got = await downloadUrl(url, { signal: stop.signal, mayRead: async (...from) => !(await sites.borrowed(...from)) });
    // the OK can be gone before the download began, when another tab gave the same site back: then ask again
    askAgain = got.blocked && !(await ok?.stillHeld());
  } catch (err) {
    console.error("download failed", err);
    got = { problem: NO_DOWNLOAD, unseen: true };
  } finally {
    sites?.stop();
    await ok?.done();
  }
  if (got.movedTo) trail.movedTo.push(got.movedTo);
  if (got.unseen) trail.unseen = true;
  if (id !== state.runId) return;
  if (got.problem) return fail(got.problem);
  if (got.blocked) return askAgain ? askPermission(url) : fail(NO_DOWNLOAD);
  state.fromLink = true;
  return readFile(id, name, got.bytes);
}

/** My own question, every time. Chrome's box comes after it, but Chrome may skip its box for a site it was told yes for before. */
function askPermission(url) {
  const id = state.runId;
  view("permission");
  $("perm-host").textContent = new URL(url).host;
  $("perm-h").focus();
  say("Chrome needs your OK to download this file.");
  $("allow").onclick = async () => {
    $("allow").onclick = null; // one press, one question
    const ok = await askChrome(url);
    if (id === state.runId && ok.yes) return fromUrl(url, ok);
    await ok.done();
    if (id !== state.runId) return; // another file was chosen while Chrome was asking
    fail({ message: "No problem. I didn't open that file.", hint: "You can save the PDF yourself and choose the file instead." });
  };
}

async function fromFile(file) {
  if (!file) return;
  const id = newRun();
  state.sample = false;
  showLoading(file.name, "Opening the PDF.");
  // a file over the limit is turned away before it is read into memory
  if (file.size > 25 * 1024 * 1024) return fail(fileProblem(new Uint8Array(0), file.size));
  let bytes;
  try { bytes = new Uint8Array(await file.arrayBuffer()); } catch { return failFor(id, UNREADABLE); }
  return readFile(id, file.name, bytes);
}

async function fromSample() {
  const id = newRun();
  showLoading("ny2023-grade3-page9.pdf", "Opening the New York page.");
  let bytes;
  try { bytes = new Uint8Array(await (await fetch(SAMPLE)).arrayBuffer()); } catch { return failFor(id, READER_FAILED); }
  state.sample = true;
  return readFile(id, "ny2023-grade3-page9.pdf", bytes);
}

const pickFile = () => $("file").click();
for (const b of ["choose", "error-choose", "perm-choose"]) $(b).addEventListener("click", pickFile);
for (const b of ["sample", "error-sample"]) $(b).addEventListener("click", fromSample);
$("retry").addEventListener("click", () => src && fromUrl(src));
$("again").addEventListener("click", startOver);
$("file").addEventListener("change", (e) => {
  const file = e.target.files?.[0];
  e.target.value = "";
  fromFile(file);
});
document.addEventListener("dragover", (e) => { e.preventDefault(); document.body.dataset.drop = ""; });
document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) delete document.body.dataset.drop; });
document.addEventListener("drop", (e) => {
  e.preventDefault();
  delete document.body.dataset.drop;
  fromFile(e.dataTransfer?.files?.[0]);
});

// ---------- reading ----------
function showLoading(name, label) {
  view("loading");
  $("loading-name").textContent = name;
  $("load-label").textContent = label;
  $("preview").hidden = true;
  showBoot();
}

/** Text of one page in PDF points, bottom-left origin (the same as the website's lib/pdf.ts pageText). */
async function pageText(pdf, n) {
  const tc = await (await pdf.getPage(n)).getTextContent();
  const items = [];
  for (const it of tc.items) {
    if (!("str" in it)) continue;
    const [, , , d, e, f] = it.transform;
    items.push({ str: it.str, x: e, y: f, w: it.width, h: it.height || Math.abs(d) });
  }
  return { page: n, items };
}

async function openPdf(bytes) {
  try {
    return { pdf: await pdfjs.getDocument({ data: bytes.slice(), isEvalSupported: false }).promise };
  } catch (err) {
    return { problem: String(err?.name).includes("Password") ? LOCKED : DAMAGED };
  }
}

async function readFile(id, name, bytes) {
  state.reading = true;
  const bad = fileProblem(bytes);
  if (bad) return failFor(id, bad);
  const { pdf, problem } = await openPdf(bytes);
  if (problem) return failFor(id, problem);
  const texts = [];
  try {
    for (let n = 1; n <= pdf.numPages; n++) texts.push(await pageText(pdf, n));
  } catch (err) {
    console.error("page text failed", err);
    return failFor(id, DAMAGED);
  }
  if (id !== state.runId) return;
  if (texts.every((t) => !t.items.some((i) => i.str.trim()))) return fail(SCAN);
  state.texts = texts;
  $("load-label").textContent = loadingWords();
  void showPreview(pdf, texts).catch((err) => console.error("preview failed", err));
  say("Reading the math in this PDF.");

  let readings;
  try {
    await booted;
    readings = (await call({ cmd: "read", bytes: bytes.slice(), name, style: state.style })).readings;
  } catch (err) {
    console.error("Read It Over engine error", err);
    if (id !== state.runId) return;
    const p = workerStopped ? NO_READER : engineProblem(String(err?.message || err));
    return fail(p === NO_READER ? READER_FAILED : p);
  }
  if (id !== state.runId) return;
  Object.assign(state, { name, bytes, readings, picks: {}, report: null, fixed: null, fixError: null, reading: false });
  state.picture = texts.filter((t) => !t.items.some((i) => i.str.trim())).map((t) => t.page);
  try { state.crops = await cropReadings(pdf, readings); } catch (err) { console.error("crop failed", err); state.crops = {}; }
  void pdf.cleanup();
  if (id !== state.runId) return;
  // The first fixed PDF is written before the results show, so the finish line never says more than the file holds
  // (a PDF that came with its own reading tags may have no safe place for some of the math).
  $("load-label").textContent = "Writing the math into the PDF.";
  await writeFix();
  if (id !== state.runId) return;
  view("results");
  render();
  $("results-h").focus();
  say(`Done. ${$("results-h").textContent} ${$("can-miss").textContent}`);
  void showNetwork();
}

/** While the reader works: page 1 and its first lines, exactly as the file says them today. */
async function showPreview(pdf, texts) {
  const words = todayScript([texts[0]], []).slice(0, 4).map((l) => l.text).join(" ");
  $("preview-text").textContent = words || "Page 1 has no words I can pick out.";
  $("preview-pages").textContent = texts.length === 1 ? "1 page" : `${texts.length} pages`;
  $("preview").hidden = false;
  const page = await pdf.getPage(1);
  const viewport = page.getViewport({ scale: 1.2 });
  const canvas = $("preview-canvas");
  canvas.width = Math.ceil(viewport.width);
  canvas.height = Math.ceil(viewport.height);
  await page.render({ canvas, canvasContext: canvas.getContext("2d"), viewport }).promise;
}

/** Where the marks stand in their crop, in percent of it, never past its edges. */
function frameIn([ax, ay, bx, by], { left, top, w, h }) {
  const across = (x) => (100 * Math.min(Math.max(x - left, 0), w)) / w;
  const down = (y) => (100 * Math.min(Math.max(y - top, 0), h)) / h;
  const [x0, x1, y0, y1] = [across(Math.min(ax, bx)), across(Math.max(ax, bx)), down(Math.min(ay, by)), down(Math.max(ay, by))];
  return { left: x0, top: y0, width: x1 - x0, height: y1 - y0 };
}

const CROP_SCALE = 3;
const SHOW_SCALE = 2; // shown at half size, so the crop stays sharp on a high-density screen
const PAD_PT = 5;
const FRAME_PT = 3; // the frame around the marks I can't tell stands this far off them
const NEED_PAD_PT = { x: 36, y: 12 }; // a "Can't tell" crop shows what is printed next to the marks too
async function cropReadings(pdf, readings) {
  const crops = {};
  for (const n of [...new Set(readings.map((r) => r.page))]) {
    if (n < 1 || n > pdf.numPages) continue;
    const page = await pdf.getPage(n);
    const viewport = page.getViewport({ scale: CROP_SCALE });
    const canvas = document.createElement("canvas");
    canvas.width = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);
    await page.render({ canvas, canvasContext: canvas.getContext("2d"), viewport }).promise;
    for (const r of readings.filter((x) => x.page === n)) {
      const pad = r.status === "ok" ? { x: PAD_PT, y: PAD_PT } : NEED_PAD_PT;
      const [x0, y0, x1, y1] = r.bbox;
      const [ax, ay] = viewport.convertToViewportPoint(x0 - pad.x, y0 - pad.y);
      const [bx, by] = viewport.convertToViewportPoint(x1 + pad.x, y1 + pad.y);
      const left = Math.max(0, Math.floor(Math.min(ax, bx)));
      const top = Math.max(0, Math.floor(Math.min(ay, by)));
      const w = Math.min(canvas.width - left, Math.ceil(Math.abs(bx - ax)));
      const h = Math.min(canvas.height - top, Math.ceil(Math.abs(by - ay)));
      if (w <= 0 || h <= 0) continue;
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      c.getContext("2d").drawImage(canvas, left, top, w, h, 0, 0, w, h);
      crops[r.id] = { src: c.toDataURL("image/png"), width: Math.round(w / SHOW_SCALE), height: Math.round(h / SHOW_SCALE) };
      if (r.status !== "ok") {
        const corners = [viewport.convertToViewportPoint(x0 - FRAME_PT, y0 - FRAME_PT), viewport.convertToViewportPoint(x1 + FRAME_PT, y1 + FRAME_PT)];
        crops[r.id].frame = frameIn(corners.flat(), { left, top, w, h });
      }
    }
    page.cleanup();
  }
  return crops;
}

// ---------- what is decided ----------
/** The teacher's answers. My own guess, taken as it is, still follows the fraction setting. */
function answers() {
  const speech = new Map(state.readings.map((r) => [r.id, r.speech]));
  return Object.fromEntries(Object.entries(state.picks).map(([id, p]) => [id, (p.guess && speech.get(id)) || p.text]));
}

const inReadingOrder = (a, b) => a.page - b.page || (Math.abs(a.bbox[3] - b.bbox[3]) > 2 ? b.bbox[3] - a.bbox[3] : a.bbox[0] - b.bbox[0]);

/** Pages in the website's shape (PageRead), with what the engine's report says about each. */
function pageReads() {
  const rep = state.report;
  return state.texts.map(({ page }) => ({
    readings: state.readings.filter((r) => r.page === page).sort(inReadingOrder),
    facts: {
      picture: rep ? (rep.pages_picture_only || []).includes(page) : state.picture.includes(page),
      blank: false,
      tagged: !!rep && (rep.pages_written_into_tags || []).some((t) => t.page === page), // one row per page with its own tags
      broken: false,
      drawings: (rep?.pages_with_unread_drawings || []).find((d) => d.page === page)?.drawings || [],
      unread: [], // only the website looks for math that is drawn, not typed (web/public/py/unread.py)
    },
    failed: false,
  }));
}

function example(now) {
  const a = answers();
  const typed = Object.entries(state.picks).flatMap(([id, p]) => (p.guess ? [] : id));
  return pickExample(todayScript(state.texts, state.readings), fixedScript(state.texts, state.readings, a), typed, now.tagged);
}

// ---------- drawing the results ----------
/**
 * Redraws the results. The cards are rebuilt, so two things are carried across by id: words typed in a box but not
 * used yet, and focus. A control that is turned off while the file is re-read (the style choice, the download) gets
 * focus back as soon as it is on again.
 */
let refocus = null;
function render() {
  const active = document.activeElement;
  const had = active?.id || (!active || active === document.body ? refocus : null); // never pull focus from where you went
  const typed = [...document.querySelectorAll("#unsure-wrap textarea[id]")].map((t) => [t.id, t.value, t.selectionStart]);
  draw();
  for (const [id, value, at] of typed) {
    const box = document.getElementById(id);
    if (!box || !value || box.value) continue;
    box.value = value;
    box.dispatchEvent(new Event("input")); // the buttons follow the box
    box.setSelectionRange(at, at);
  }
  const back = had && document.getElementById(had);
  refocus = back && back.matches(":disabled, fieldset:disabled *") ? had : null;
  const lost = !document.activeElement || document.activeElement === document.body;
  if (back && !refocus && (lost || document.activeElement.id !== had)) back.focus({ preventScroll: true });
}

function draw() {
  const pages = pageReads();
  const a = answers();
  // while the PDF is written again the last report counts older answers, so it is dropped, as on the site
  const now = standing(pages, a, state.fixing ? null : state.report);
  const x = example(now);
  const m = finishModel(now, pages.length, x, state.fixError);
  $("results-name").textContent = state.name;
  $("results").dataset.found = String(now.found);
  renderSay(m.say);
  renderCount(now, m);
  renderPair(x, m.inWebOnly);
  renderDownloads(m, { fixReady: !!state.fixed && !state.fixing, writing: !!state.fixing, busy: state.reading });
  $("style").hidden = m.none;
  $("style").disabled = state.reading;
  for (const r of document.querySelectorAll('input[name="style"]')) r.closest("label").toggleAttribute("data-on", r.value === state.style);
  $("fix-error").hidden = !state.fixError || m.none;
  $("fix-error").textContent = state.fixError || "";
  renderNotes(state.report ? notes(now, m) : []);
  renderNeeds(orderForReview(state.readings).filter((r) => r.status !== "ok"), a, state.crops, now.tagLeft.flatMap((t) => t.ids), { hear, answer: onAnswer });
  renderMap(pages, a, (n) => jump(`page-${n}-h`));
  renderPages(pages, a, state.crops, (id) => jump(`need-${id}`));
  const hearBtn = $("hear");
  hearBtn.hidden = m.none;
  hearBtn.textContent = x ? "Hear this line" : "Hear the first math";
  hearBtn.disabled = !(x || firstSpoken(a));
  hearBtn.onclick = () => hear(x ? x.says.map((p) => p.text).join(" ") : firstSpoken(a));
}

function jump(id) {
  const target = $(id);
  if (!target) return;
  target.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  target.focus({ preventScroll: true });
}

function onAnswer(id, text, guess) {
  const picks = { ...state.picks };
  delete picks[id];
  if (text) picks[id] = { text, guess: !!guess };
  state.picks = picks;
  render();
  $(`need-${id}`)?.focus();
  say(text ? `It will say: ${text}.` : "Changed back. Type or pick again.");
  writeFix();
}

// "The first math" = the first piece in reading order that has words (an answer counts).
function firstSpoken(a) {
  for (const r of [...state.readings].sort(inReadingOrder)) {
    const words = a[r.id] || (r.status === "ok" ? r.speech : "");
    if (words) return words;
  }
  return "";
}

speechSynthesis.getVoices(); // the list arrives a moment after it is first asked for
function hear(words) {
  if (!words) return;
  speechSynthesis.cancel();
  // Only a voice that runs on this computer: some voices send the words to a server, and the worksheet stays here.
  const local = speechSynthesis.getVoices().find((v) => v.localService && v.lang.toLowerCase().startsWith("en"));
  if (local) {
    const u = new SpeechSynthesisUtterance(words);
    u.voice = local;
    speechSynthesis.speak(u);
  }
  $("heard").textContent = local ? `Saying: “${words}”` : `I found no English voice on this computer to say it. The words are: “${words}”`;
  $("heard").hidden = false;
}

// ---------- the fixed PDF: written as soon as the file is read, and again after every change ----------
const fixKey = () => JSON.stringify([state.style, answers()]);

/** Writes the fixed PDF for the current answers. Returns when it is written (or failed); never throws. */
function writeFix() {
  if (!state.bytes || !state.readings.length) return Promise.resolve(render());
  const key = fixKey();
  const job = call({ cmd: "fix", bytes: state.bytes.slice(), readings: state.readings, answers: answers() })
    .then(({ bytes, report }) => {
      if (state.fixing !== job) return;
      Object.assign(state, { fixed: { key, bytes, report }, report, fixing: null, fixError: null });
    })
    .catch((err) => {
      if (state.fixing !== job) return;
      console.error("fix failed", err);
      Object.assign(state, { fixed: null, fixing: null, fixError: "I couldn't write the fixed PDF. Your original file is unchanged, and the web copy still has every piece." });
    })
    .finally(() => { if (!state.fixing && $("results").hidden === false) render(); });
  Object.assign(state, { fixing: job, fixed: null });
  if (!$("results").hidden) render();
  return job;
}

function save(data, type, filename) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = el("a", { href: url, download: filename });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

$("download").addEventListener("click", async () => {
  if (state.fixing) await state.fixing.catch(() => {});
  const f = state.fixed;
  if (!f || f.key !== fixKey()) return;
  save(f.bytes, "application/pdf", `${baseName(state.name)} - read it over.pdf`);
  const n = f.report.formulas_written?.length ?? 0;
  say(`Fixed PDF saved: ${n} math ${n === 1 ? "piece" : "pieces"} tagged. Check your downloads.`);
  void showNetwork();
});

$("webcopy").addEventListener("click", () => {
  const notesByPage = {};
  for (const p of pageReads()) if (p.facts.picture) notesByPage[p.readings[0]?.page ?? 0] = "";
  for (const n of state.report?.pages_picture_only || state.picture) notesByPage[n] = `${pictureWords(n)} Check it by hand.`;
  delete notesByPage[0];
  save(buildWebCopy(baseName(state.name), state.texts, state.readings, answers(), notesByPage), "text/html", `${baseName(state.name)} - web copy.html`);
  say("Web copy saved. Check your downloads.");
});

// ---------- the fraction setting: read again, keep the teacher's typed words ----------
for (const r of document.querySelectorAll('input[name="style"]')) r.addEventListener("change", (e) => restyle(e.target.value));
async function restyle(style) {
  state.style = style;
  if (!state.bytes) return;
  const id = ++state.runId;
  state.reading = true;
  render();
  say("Changing how fractions are said.");
  try {
    const { readings } = await call({ cmd: "read", bytes: state.bytes.slice(), name: state.name, style });
    if (id !== state.runId) return;
    Object.assign(state, { readings, reading: false });
    writeFix();
    say(style === "teacher" ? "Done. Fractions are now said like “four fourths”." : "Done. Fractions are now said like “four over four”.");
  } catch (err) {
    if (id !== state.runId) return;
    console.error(err);
    state.reading = false;
    fail({ message: "I couldn't change how fractions are said.", hint: "Choose the file again." });
  }
}

// ---------- network check: every address this page and its reader asked for ----------
async function showNetwork() {
  const pageEntries = performance.getEntriesByType("resource").map((e) => e.name);
  const workerEntries = await call({ cmd: "net" }).catch(() => []);
  const { total, pdf, other } = networkSummary([...pageEntries, ...workerEntries], location.origin, src, trail.movedTo);
  const hidden = trail.unseen || trail.movedTo.length > 0; // stops in between that Chrome never tells about
  const parts = [`Requests I can see from this page: ${total}.`];
  if (trail.movedTo.length) parts.push("The download moved on to another address. I can only see the last one.");
  if (pdf) parts.push(`${pdf === 1 ? "One was" : pdf + " were"} for ${state.fromLink ? "this" : "a"} PDF, from ${new URL(src).host}.`);
  if (trail.unseen) parts.push("When a download fails, Chrome doesn't tell me if the website passed it on.");
  parts.push(other.length ? `${other.length} went to another address:`
    : `${total || hidden ? "I see nothing else going out" : "Nothing went out"}. Your file was not uploaded. The reader itself is packed inside the extension.`);
  // Chrome repeats a request on a dropped connection, and lists some that never left, and tells the page about neither.
  if (total || hidden) parts.push("Chrome keeps this count and it can be off: Chrome may ask a website again, or list a try that never got out, without telling me.");
  parts.push("The Hear buttons use a voice on this computer when Chrome has one.");
  $("net-summary").textContent = parts.join(" ");
  $("net-list").replaceChildren(...other.map((u) => el("li", { textContent: u })));
  $("net").dataset.other = String(other.length);
}

if (src) fromUrl(src);
else view("start");
