// Measures the first start of the fix page: open it for a PDF link, time each loading step and the moment the results
// show. Each run is a new page, so Python starts from nothing every time (the way a judge's first click does).
// Usage: node scripts/measure-start.mjs [runs] [pdf] [link|file:<ms>]   (needs npm run build first). Prints JSON lines + a median.
//   link (default): open the page for a PDF link, time from the page opening.
//   file:<ms>: open the page with no file, wait <ms> (the time a person takes to find the file), choose the file, and
//   time from the moment it is chosen. EXT_DIR=<folder> measures another build (for before/after runs).
import { chromium } from "@playwright/test";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

const DIST = path.resolve(process.env.EXT_DIR || path.join(import.meta.dirname, "..", "dist"));
const RUNS = Number(process.argv[2] || 3);
const MODE = process.argv[4] || "link";
const PICK_MS = MODE.startsWith("file:") ? Number(MODE.slice(5)) : null;
const PDF = process.argv[3] && process.argv[3] !== "-" ? process.argv[3] : path.join(import.meta.dirname, "..", "..", "web", "public", "samples", "ny2023-grade3-page9.pdf");

const server = http.createServer((req, res) => {
  res.writeHead(200, { "content-type": "application/pdf", "access-control-allow-origin": "*" });
  fs.createReadStream(PDF).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const url = `http://127.0.0.1:${server.address().port}/worksheet.pdf`;

const profile = fs.mkdtempSync(path.join(os.tmpdir(), "rio-measure-"));
const context = await launchSilentContext(chromium, profile, {
  channel: "chromium", headless: true,
  args: [`--disable-extensions-except=${DIST}`, `--load-extension=${DIST}`],
});
let [sw] = context.serviceWorkers();
if (!sw) sw = await context.waitForEvent("serviceworker");
const extId = new URL(sw.url()).host;

// Every visible change in the loading line and the results heading, with the time since the page started.
const WATCH = () => {
  const marks = [];
  window.__marks = marks;
  const seen = new Set();
  const note = (what) => { if (!seen.has(what)) { seen.add(what); marks.push([what, Math.round(performance.now())]); } };
  new MutationObserver(() => {
    // the page marks what to time with data-measure; older builds without it: the loading line and the results heading
    for (const [sel, name] of [["#load-label", "load"], ["#results-h", "done"]]) {
      const el = document.querySelector(sel);
      if (el && !el.dataset.measure) el.dataset.measure = name;
    }
    for (const el of document.querySelectorAll("[data-measure]")) {
      if (el.closest("[hidden]") || !el.textContent.trim()) continue;
      note(el.dataset.measure + ": " + el.textContent.trim().slice(0, 70));
    }
  }).observe(document, { subtree: true, childList: true, characterData: true, attributes: true });
};

const rows = [];
for (let i = 0; i < RUNS; i++) {
  const page = await context.newPage();
  await page.addInitScript(WATCH);
  let chosen = 0;
  if (PICK_MS === null) {
    await page.goto(`chrome-extension://${extId}/fix.html?src=${encodeURIComponent(url)}`);
  } else {
    await page.goto(`chrome-extension://${extId}/fix.html`);
    await page.waitForTimeout(PICK_MS);
    chosen = await page.evaluate(() => Math.round(performance.now()));
    await page.locator("#file").setInputFiles(PDF);
  }
  await page.waitForFunction(() => (window.__marks || []).some(([w]) => w.startsWith("done")), null, { timeout: 180_000 });
  const marks = await page.evaluate(() => window.__marks);
  const done = marks.find(([w]) => w.startsWith("done"))?.[1] - chosen;
  const t = marks.find(([w]) => w.startsWith("true"))?.[1];
  const firstTrue = t == null ? null : t - chosen;
  rows.push({ done, firstTrue });
  console.log(JSON.stringify({ run: i + 1, done, firstTrue, marks }));
  await page.close();
}
const med = (xs) => { const s = xs.filter((x) => x != null).sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : null; };
console.log(JSON.stringify({ medianDoneMs: med(rows.map((r) => r.done)), medianFirstTrueMs: med(rows.map((r) => r.firstTrue)), runs: RUNS, mode: MODE, dist: DIST, load: os.loadavg().map((x) => x.toFixed(1)).join(" ") }));
await context.close();
server.close();
fs.rmSync(profile, { recursive: true, force: true });
