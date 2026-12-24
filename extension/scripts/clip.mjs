// Records a silent walk-through of the built extension (about a minute, 1280x800, no sound track): the popup on a PDF
// tab, a PDF link fixed (loading screen with the file's own words, then the finish line), hearing the line (the voice
// is a silent fake), switching to "four over four", the page map on a whole test booklet, and the download.
// Usage: npm run build && node scripts/clip.mjs <out folder>   → <out>/extension-walkthrough.webm + stills
import { chromium } from "@playwright/test";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

const root = path.join(import.meta.dirname, "..");
const DIST = path.join(root, "dist");
const OUT = path.resolve(process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), "rio-clip-")));
const SAMPLE = path.join(root, "..", "web", "public", "samples", "ny2023-grade3-page9.pdf");
const LONG = path.join(process.env.FORGE_DATA || path.join(os.homedir(), "Hackathons", "_data", "forge"), "ny2023g3.pdf");
const SIZE = { width: 1280, height: 800 };
fs.mkdirSync(OUT, { recursive: true });

const files = { "/worksheets/ny-grade3-page9.pdf": SAMPLE, "/worksheets/ny-grade3-test.pdf": fs.existsSync(LONG) ? LONG : SAMPLE };
const server = http.createServer((req, res) => {
  const f = files[req.url || ""];
  if (!f) return res.writeHead(404).end();
  res.writeHead(200, { "content-type": "application/pdf", "access-control-allow-origin": "*" });
  fs.createReadStream(f).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;

const context = await launchSilentContext(chromium, fs.mkdtempSync(path.join(os.tmpdir(), "rio-clip-profile-")), {
  channel: "chromium", headless: true, viewport: SIZE, deviceScaleFactor: 1, acceptDownloads: true,
  recordVideo: { dir: OUT, size: SIZE },
  args: [`--disable-extensions-except=${DIST}`, `--load-extension=${DIST}`],
});
let [sw] = context.serviceWorkers();
if (!sw) sw = await context.waitForEvent("serviceworker");
const ext = `chrome-extension://${new URL(sw.url()).host}`;
const pause = (page, ms) => page.waitForTimeout(ms);
const still = (page, name) => page.screenshot({ path: path.join(OUT, `${name}.png`) });
const smooth = (page, y) => page.evaluate((top) => window.scrollTo({ top, behavior: "smooth" }), y);

const page = await context.newPage();
// The readings are held back 2.5 s so the loading screen (the file's own words) is on screen long enough to see.
await page.addInitScript(() => {
  const W = window.Worker;
  window.Worker = class extends W {
    constructor(url, opts) {
      super(url, opts);
      this.addEventListener("message", (e) => {
        if (!e.data?.result?.readings || e.held || !location.search.includes("page9")) return; // only the first file
        e.stopImmediatePropagation();
        setTimeout(() => this.dispatchEvent(Object.assign(new MessageEvent("message", { data: e.data }), { held: true })), 2500);
      });
    }
  };
});

// 1. The popup on a PDF tab (opened as a page and told the tab is a PDF; a headless browser has no toolbar).
await page.addInitScript(() => {
  if (!location.pathname.endsWith("popup.html")) return;
  chrome.tabs.query = async () => [{ url: "https://example.org/worksheets/ny-grade3-page9.pdf" }];
  chrome.tabs.create = async () => {};
});
await page.goto(`${ext}/popup.html`);
await page.locator("#fix-tab").waitFor({ state: "visible" });
await pause(page, 3500);
await still(page, "clip-1-popup");

// 2. Fix that PDF: the loading screen shows the file's own first lines, then the finish line.
await page.goto(`${ext}/fix.html?src=${encodeURIComponent(base + "/worksheets/ny-grade3-page9.pdf")}`);
await page.locator("#preview").waitFor({ state: "visible", timeout: 120_000 });
await pause(page, 600);
await still(page, "clip-2-reading");
await page.locator("#results").waitFor({ state: "visible", timeout: 180_000 });
await pause(page, 4500);
await still(page, "clip-3-finish-line");

// 3. Hear the line (keyboard), then say fractions "four over four".
await page.locator("#hear").focus();
await pause(page, 600);
await page.keyboard.press("Enter");
await pause(page, 3500);
await still(page, "clip-4-heard");
await smooth(page, 420);
await pause(page, 1500);
await page.getByRole("radio", { name: "four over four" }).click();
await page.locator("#status").filter({ hasText: "four over four" }).waitFor({ timeout: 60_000 });
await smooth(page, 0);
await pause(page, 3500);
await still(page, "clip-5-four-over-four");

// 4. Download the fixed PDF and see what left the computer.
const [dl] = await Promise.all([page.waitForEvent("download"), page.locator("#download").click()]);
await dl.path();
await page.locator("#net").scrollIntoViewIfNeeded();
await pause(page, 4000);
await still(page, "clip-6-network");

// 5. A whole test booklet: the page map and each piece with its picture.
await page.goto(`${ext}/fix.html?src=${encodeURIComponent(base + "/worksheets/ny-grade3-test.pdf")}`);
await page.locator("#results").waitFor({ state: "visible", timeout: 180_000 });
await pause(page, 3000);
const mapTop = await page.evaluate(() => document.getElementById("pages-wrap").getBoundingClientRect().top + window.scrollY - 24);
await smooth(page, mapTop);
await pause(page, 3000);
await still(page, "clip-7-page-map");
await page.locator('[data-mark="8"]').click();
await pause(page, 4000);
await still(page, "clip-8-page-8");

const video = page.video();
await page.close();
const webm = path.join(OUT, "extension-walkthrough.webm");
await video.saveAs(webm); // before the context closes, or the recording is gone
await video.delete();
await context.close();
server.close();
console.log(`clip: ${webm}`);
