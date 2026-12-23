// The extension's fix page: get the PDF (a link, the current tab, or a chosen file), run the engine in a worker,
// show what will be said, let the teacher settle "Can't tell" items, speak the first math, download the fixed copy.
import * as pdfjs from "./vendor/pdfjs/pdf.min.mjs";
import { baseName, fileNameFromUrl, looksLikePdf, networkSummary, orderForReview, reportNotes, whyText } from "./util.js";

pdfjs.GlobalWorkerOptions.workerSrc = "vendor/pdfjs/pdf.worker.min.mjs";

const MAX_BYTES = 25 * 1024 * 1024;
const $ = (id) => document.getElementById(id);
const src = new URLSearchParams(location.search).get("src");

const state = { name: "", bytes: null, readings: [], crops: {}, choices: {}, style: "teacher", runId: 0, reading: false, writing: false };

// ---- engine worker ----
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
function call(payload, onProgress) {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject, onProgress });
    worker.postMessage({ id, ...payload });
  });
}

// ---- small view helpers ----
function say(text) { $("status").textContent = text; }
function show(id, on = true) { $(id).hidden = !on; }
// While a read or a write is running, the style setting and the download wait, so the PDF always matches the setting.
function syncButtons() {
  $("style").disabled = state.reading;
  $("download").disabled = state.reading || state.writing || state.readings.length === 0;
  $("hear").disabled = !firstSpoken();
}
// Runs one read (new file or new style). Only the newest read may clear the busy flag.
async function reading(job) {
  const id = ++state.runId;
  state.reading = true;
  syncButtons();
  try { await job(id); } finally { if (id === state.runId) { state.reading = false; syncButtons(); } }
}
function fail(message, hint = "") {
  show("loading", false);
  show("permission", false);
  show("results", false);
  $("error-msg").textContent = message;
  $("error-hint").textContent = hint;
  show("error");
  $("error").focus();
  say(message);
}
function progress(step, total, label) {
  show("loading");
  $("load-label").textContent = `Step ${step} of ${total}: ${label}`;
  $("bar").setAttribute("aria-valuenow", String(step));
  $("bar").setAttribute("aria-valuetext", `Step ${step} of ${total}`);
  $("fill").style.transform = `scaleX(${Math.max(0.04, step / total)})`;
}

// ---- getting the PDF ----
async function fromUrl(url) {
  const origin = new URL(url).origin;
  $("source").textContent = "Fixing " + fileNameFromUrl(url) + " from " + new URL(url).host + ".";
  try {
    const res = await fetch(url);
    if (!res.ok) return fail("I couldn't download this PDF.", `The website answered ${res.status}. Download it yourself, then choose the file.`);
    return run(fileNameFromUrl(url), new Uint8Array(await res.arrayBuffer()));
  } catch {
    const has = await chrome.permissions.contains({ origins: [origin + "/*"] });
    if (has) return fail("I couldn't download this PDF.", "Download it yourself, then choose the file.");
    $("perm-host").textContent = new URL(url).host;
    show("permission");
    $("allow").focus();
    say("Chrome needs your OK to download this file.");
    $("allow").onclick = async () => {
      const ok = await chrome.permissions.request({ origins: [origin + "/*"] });
      show("permission", false);
      if (ok) return fromUrl(url);
      fail("No problem. I didn't download anything.", "You can download the PDF yourself and choose the file instead.");
    };
  }
}

$("choose").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  e.target.value = "";
  if (!file) return;
  $("source").textContent = "Fixing " + file.name + ".";
  await run(file.name, new Uint8Array(await file.arrayBuffer()));
});

// ---- reading ----
function run(name, bytes) { return reading((id) => readFile(id, name, bytes)); }
async function readFile(id, name, bytes) {
  show("error", false);
  show("results", false);
  if (bytes.length > MAX_BYTES) return fail("That file is bigger than 25 MB.", "Try a smaller worksheet, or split the PDF.");
  if (!looksLikePdf(bytes)) return fail("That file isn't a PDF.", "Save the worksheet as a PDF first.");
  let pdf;
  try {
    pdf = await pdfjs.getDocument({ data: bytes.slice(), isEvalSupported: false }).promise;
  } catch (err) {
    if (String(err?.name).includes("Password")) return fail("This PDF is locked with a password.", "Open it, save an unlocked copy, and try again.");
    return fail("I couldn't open this PDF.", "It may be damaged. Try saving it again from the program that made it.");
  }
  if (id !== state.runId) return;
  let textCount = 0;
  for (let n = 1; n <= pdf.numPages; n++) {
    const tc = await (await pdf.getPage(n)).getTextContent();
    textCount += tc.items.filter((i) => i.str && i.str.trim()).length;
  }
  if (textCount === 0) return fail("This PDF is a picture. I can't read it yet.", "A scanned page has no text inside it. Export the original file as a PDF instead.");

  say("Loading the math reader.");
  progress(0, 3, "Starting");
  let readings;
  try {
    readings = (await call({ cmd: "read", bytes: bytes.slice(), name, style: state.style }, (p) => {
      progress(p.step, p.total, p.label);
      say(`Loading the math reader, step ${p.step} of ${p.total}: ${p.label}.`);
    })).readings;
  } catch (err) {
    console.error("Read It Over engine error", err);
    return fail("Something in this PDF tripped me up.", "Try another file. The PDF may use a layout I don't handle yet.");
  }
  if (id !== state.runId) return;
  Object.assign(state, { name, bytes, readings: orderForReview(readings), choices: {} });
  try { state.crops = await cropReadings(pdf, readings); } catch (err) { console.error("crop failed", err); state.crops = {}; }
  void pdf.cleanup();
  show("loading", false);
  render();
  $("results-h").focus();
  const unsure = readings.filter((r) => r.status === "cant_tell").length;
  say(readings.length === 0 ? "Done. I didn't find any fractions, powers or roots." :
    `Done. I found ${readings.length} math ${readings.length === 1 ? "expression" : "expressions"}.` + (unsure ? ` ${unsure} can't tell.` : ""));
  await showNetwork();
}

function restyle(style) {
  state.style = style;
  if (!state.bytes) return;
  return reading((id) => readStyle(id, style));
}
async function readStyle(id, style) {
  say("Changing how fractions are said.");
  try {
    const { readings } = await call({ cmd: "read", bytes: state.bytes.slice(), name: state.name, style });
    if (id !== state.runId) return;
    state.readings = orderForReview(readings);
    render();
    say(style === "teacher" ? "Done. Fractions are now said like “four fourths”." : "Done. Fractions are now said like “four over four”.");
  } catch (err) {
    if (id !== state.runId) return;
    console.error(err);
    fail("I couldn't change how fractions are said.", "Try choosing the file again.");
  }
}
for (const r of document.querySelectorAll('input[name="style"]')) r.addEventListener("change", (e) => restyle(e.target.value));

const CROP_SCALE = 3;
const PAD_PT = 5;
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
      const [x0, y0, x1, y1] = r.bbox;
      const [ax, ay] = viewport.convertToViewportPoint(x0 - PAD_PT, y0 - PAD_PT);
      const [bx, by] = viewport.convertToViewportPoint(x1 + PAD_PT, y1 + PAD_PT);
      const left = Math.max(0, Math.floor(Math.min(ax, bx)));
      const top = Math.max(0, Math.floor(Math.min(ay, by)));
      const w = Math.min(canvas.width - left, Math.ceil(Math.abs(bx - ax)));
      const h = Math.min(canvas.height - top, Math.ceil(Math.abs(by - ay)));
      if (w <= 0 || h <= 0) continue;
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      c.getContext("2d").drawImage(canvas, left, top, w, h, 0, 0, w, h);
      crops[r.id] = c.toDataURL("image/png");
    }
    page.cleanup();
  }
  return crops;
}

// ---- results ----
function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "dataset") Object.assign(e.dataset, v);
    else if (k in e) e[k] = v;
    else e.setAttribute(k, v);
  }
  for (const k of kids) e.append(k);
  return e;
}
function cropImg(r) {
  const s = state.crops[r.id];
  return s ? el("img", { src: s, alt: "", className: "crop" }) : el("span", { className: "crop", "aria-hidden": "true" });
}

function render() {
  const { readings } = state;
  const unsure = readings.filter((r) => r.status === "cant_tell");
  const sure = readings.filter((r) => r.status === "ok");
  $("results-h").textContent = readings.length === 0 ? "I didn't find any fractions, powers or roots."
    : `I found ${readings.length} math ${readings.length === 1 ? "expression" : "expressions"}.`;
  $("results-name").textContent = state.name;
  syncButtons();
  show("error", false);
  show("heard", false);
  show("fix-error", false);
  show("left", false);

  show("unsure-wrap", unsure.length > 0);
  $("unsure-h").textContent = `Can’t tell: ${unsure.length === 1 ? "1 needs" : `${unsure.length} need`} you`;
  $("unsure").replaceChildren(...unsure.map(unsureRow));
  show("sure-wrap", sure.length > 0);
  $("sure").replaceChildren(...sure.map((r) => el("li", { className: "panel row", dataset: { testid: "row-ok" } },
    cropImg(r), el("div", {}, el("p", { className: "muted", textContent: `Page ${r.page} · will be read as` }), el("p", { className: "said", textContent: `“${r.speech}”` })))));
  show("results");
}

function unsureRow(r) {
  const name = "choice-" + r.id;
  const current = state.choices[r.id] || { kind: "skip" };
  const radio = (kind, label) => {
    const input = el("input", { type: "radio", name, checked: current.kind === kind });
    input.addEventListener("change", () => {
      state.choices[r.id] = { kind, text: state.choices[r.id]?.text || "" };
      typed.hidden = kind !== "typed";
      syncButtons();
      if (kind === "typed") typed.focus();
    });
    return el("label", { className: "choice" }, input, el("span", { textContent: label }));
  };
  const typed = el("input", { type: "text", placeholder: "for example: seven fourths", "aria-label": "What this expression says, in words", value: current.text || "" });
  typed.hidden = current.kind !== "typed";
  typed.addEventListener("input", () => { state.choices[r.id] = { kind: "typed", text: typed.value }; syncButtons(); });
  const fs = el("fieldset", {},
    el("legend", { className: "row" }, cropImg(r), el("span", {}, el("span", { className: "muted", textContent: `Page ${r.page} ` }), el("span", { textContent: whyText(r) }))),
    ...(r.speech ? [radio("guess", `Say “${r.speech}”`)] : []),
    radio("typed", "Type what it says"),
    typed,
    radio("skip", "Leave it out"));
  return el("li", { className: "panel unsure", dataset: { testid: "row-unsure" } }, fs);
}

function answers() {
  const out = {};
  for (const r of state.readings) {
    if (r.status !== "cant_tell") continue;
    const c = state.choices[r.id];
    if (c?.kind === "guess" && r.speech) out[r.id] = r.speech;
    if (c?.kind === "typed" && c.text.trim()) out[r.id] = c.text.trim();
  }
  return out;
}

// "The first math" = the first expression in reading order that has words (a confirmed answer counts).
function firstSpoken() {
  const a = answers();
  const inOrder = [...state.readings].sort((x, y) => x.page - y.page || (Math.abs(x.bbox[3] - y.bbox[3]) > 2 ? y.bbox[3] - x.bbox[3] : x.bbox[0] - y.bbox[0]));
  for (const r of inOrder) {
    const words = a[r.id] || (r.status === "ok" ? r.speech : "");
    if (words) return words;
  }
  return "";
}

speechSynthesis.getVoices(); // the list arrives a moment after it is first asked for
$("hear").addEventListener("click", () => {
  const words = firstSpoken();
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
  show("heard");
});

$("download").addEventListener("click", async () => {
  if (state.writing) return;
  state.writing = true;
  syncButtons();
  show("fix-error", false);
  say("Writing the fixed PDF.");
  try {
    const { bytes, report } = await call({ cmd: "fix", bytes: state.bytes.slice(), readings: state.readings, answers: answers() });
    const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
    const a = el("a", { href: url, download: `${baseName(state.name)} - read it over.pdf` });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    const n = report.formulas_written?.length ?? 0;
    const notes = reportNotes(report);
    $("left-list").replaceChildren(...notes.map((t) => el("li", { textContent: t })));
    show("left", notes.length > 0);
    say(`Fixed PDF ready: ${n} ${n === 1 ? "expression" : "expressions"} tagged. Check your downloads.${notes.length ? " Some things were left for you; see the list." : ""}`);
  } catch (err) {
    console.error("fix failed", err);
    $("fix-error").textContent = "I couldn't write the fixed PDF. Your original file is unchanged.";
    show("fix-error");
  } finally {
    state.writing = false;
    syncButtons();
    await showNetwork();
  }
});

// ---- network check: every address this page and its reader asked for ----
async function showNetwork() {
  const pageEntries = performance.getEntriesByType("resource").map((e) => e.name);
  const workerEntries = await call({ cmd: "net" }).catch(() => []);
  const { total, pdf, other } = networkSummary([...pageEntries, ...workerEntries], location.origin, src);
  const parts = [`Requests that left this computer: ${total}.`];
  if (pdf) parts.push(`${pdf === 1 ? "One was" : pdf + " were"} the download of this PDF from ${new URL(src).host}.`);
  parts.push(other.length ? `${other.length} went somewhere else:` : "Nothing else went out. Your file was not uploaded. The reader itself is packed inside the extension.");
  parts.push("“Hear the first math” uses a voice on this computer when Chrome has one.");
  $("net-summary").textContent = parts.join(" ");
  $("net-list").replaceChildren(...other.map((u) => el("li", { textContent: u })));
  $("net").dataset.other = String(other.length);
}

if (src) {
  if (/^https?:/i.test(src)) fromUrl(src);
  else fail("I can only open web addresses.", "Choose the file from this computer instead.");
}
