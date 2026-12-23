// Walks the extension the way a stranger would: one good worksheet, then every bad case. Prints what the page says
// for each and saves screenshots. Usage: node scripts/walk.mjs <out folder> [extension folder]  (default: dist)
import { chromium } from "@playwright/test";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

const OUT = path.resolve(process.argv[2] || "walk");
const EXT = path.resolve(process.argv[3] || path.join(import.meta.dirname, "..", "dist"));
const FIX = path.join(import.meta.dirname, "..", "tests", "fixtures");
const SAMPLE = path.join(import.meta.dirname, "..", "..", "web", "public", "samples", "ny2023-grade3-page9.pdf");
fs.mkdirSync(OUT, { recursive: true });

const BIG = 40 * 1024 * 1024;
const routes = {
  "/good.pdf": (res) => send(res, 200, "application/pdf", fs.readFileSync(SAMPLE)),
  "/page.pdf": (res) => send(res, 200, "text/html", "<!doctype html><title>Worksheets</title><p>Click here for the worksheet.</p>"),
  "/blocked.pdf": (res) => send(res, 403, "text/html", "<h1>Forbidden</h1>"),
  "/big.pdf": (res) => send(res, 200, "application/pdf", Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(BIG)])),
  "/nocors.pdf": (res) => { res.writeHead(200, { "content-type": "application/pdf" }); res.end(fs.readFileSync(SAMPLE)); },
};
function send(res, status, type, body) {
  res.writeHead(status, { "content-type": type, "access-control-allow-origin": "*", "content-length": Buffer.byteLength(body) });
  res.end(body);
}
const server = http.createServer((req, res) => (routes[new URL(req.url, "http://x").pathname] || ((r) => send(r, 404, "text/plain", "no")))(res));
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;

const profile = fs.mkdtempSync(path.join(os.tmpdir(), "rio-walk-"));
const context = await launchSilentContext(chromium, profile, {
  channel: "chromium", headless: true, args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`],
});
let [sw] = context.serviceWorkers();
if (!sw) sw = await context.waitForEvent("serviceworker");
const ext = `chrome-extension://${new URL(sw.url()).host}`;
context.on("weberror", (e) => console.log(JSON.stringify({ pageError: e.error().message })));

// What the page tells the person: the error (message + hint), the permission ask, or the results heading.
async function outcome(page) {
  await page.waitForFunction(() => {
    const vis = (s) => { const e = document.querySelector(s); return e && !e.closest("[hidden]") && e.textContent.trim(); };
    return vis("#error-msg") || vis("#results-h") || vis("#perm-h");
  }, null, { timeout: 180_000 });
  return page.evaluate(() => {
    const vis = (s) => { const e = document.querySelector(s); return e && !e.closest("[hidden]") ? e.textContent.trim() : ""; };
    if (vis("#error-msg")) return { kind: "error", text: vis("#error-msg"), next: vis("#error-hint") };
    if (vis("#perm-h")) return { kind: "permission", text: vis("#perm-h") };
    return { kind: "results", text: vis("#results-h"), notes: vis("#left-list") || vis("#tagged") || "" };
  });
}

async function viaLink(name, url, { width = 1440, offline = false } = {}) {
  const page = await context.newPage();
  await page.setViewportSize({ width, height: 900 });
  if (offline) await context.setOffline(true);
  const t0 = Date.now();
  await page.goto(`${ext}/fix.html?src=${encodeURIComponent(url)}`);
  const o = await outcome(page);
  if (offline) await context.setOffline(false);
  await page.screenshot({ path: path.join(OUT, `${name}-${width}.png`), fullPage: true });
  console.log(JSON.stringify({ case: name, ms: Date.now() - t0, ...o }));
  return page;
}
async function viaFile(name, file, width = 1440) {
  const page = await context.newPage();
  await page.setViewportSize({ width, height: 900 });
  await page.goto(`${ext}/fix.html`);
  await page.locator("#file").setInputFiles(file);
  const o = await outcome(page);
  await page.screenshot({ path: path.join(OUT, `${name}-${width}.png`), fullPage: true });
  console.log(JSON.stringify({ case: name, ...o }));
  await page.close();
}

const popup = await context.newPage();
await popup.setViewportSize({ width: 380, height: 320 });
await popup.goto(`${ext}/popup.html`);
await popup.waitForTimeout(500);
await popup.screenshot({ path: path.join(OUT, "popup.png") });
console.log(JSON.stringify({ case: "popup", text: (await popup.locator("main").innerText()).replace(/\s+/g, " ") }));
await popup.close();

const blank = await context.newPage();
await blank.setViewportSize({ width: 1440, height: 900 });
await blank.goto(`${ext}/fix.html`);
await blank.screenshot({ path: path.join(OUT, "start-1440.png"), fullPage: true });
await blank.setViewportSize({ width: 375, height: 800 });
await blank.screenshot({ path: path.join(OUT, "start-375.png"), fullPage: true });
await blank.close();

for (const w of [1440, 375]) await (await viaLink("good", `${base}/good.pdf`, { width: w })).close();
await (await viaLink("web-page", `${base}/page.pdf`)).close();
await (await viaLink("blocked", `${base}/blocked.pdf`)).close();
await (await viaLink("big-40mb", `${base}/big.pdf`)).close();
await (await viaLink("offline", `${base}/good.pdf`, { offline: true })).close();
await (await viaLink("no-cors", `http://localhost:${server.address().port}/nocors.pdf`)).close();
await viaFile("scanned", path.join(FIX, "scanned.pdf"));
await viaFile("locked", path.join(FIX, "locked.pdf"));
await viaFile("no-math", path.join(FIX, "no-math.pdf"));
await viaFile("tagged", path.join(FIX, "tagged.pdf"));

await context.close();
server.close();
fs.rmSync(profile, { recursive: true, force: true });
