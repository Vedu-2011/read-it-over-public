// Stills of every screen of the built extension at four sizes, to look at (Playwright's own Chromium, headless, silent).
// Usage: npm run build && node scripts/look-shots.mjs <out folder>
import { chromium } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

const OUT = process.argv[2];
if (!OUT) throw new Error("say where: node scripts/look-shots.mjs <out folder>");
fs.mkdirSync(OUT, { recursive: true });
const root = path.join(import.meta.dirname, "..");
const DIST = path.join(root, "dist");
const NY = path.join(root, "..", "web", "public", "samples", "ny2023-grade3-page9.pdf");
const SIZES = [[375, 812], [820, 1180], [1440, 900], [1920, 1080]];

const context = await launchSilentContext(chromium, fs.mkdtempSync(path.join(os.tmpdir(), "rio-look-")), {
  channel: "chromium", headless: true, viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1,
  args: [`--disable-extensions-except=${DIST}`, `--load-extension=${DIST}`],
});
let [sw] = context.serviceWorkers();
if (!sw) sw = await context.waitForEvent("serviceworker");
const ext = `chrome-extension://${new URL(sw.url()).host}`;

async function shots(page, name, fullPage = false) {
  await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
  for (const [width, height] of SIZES) {
    await page.setViewportSize({ width, height });
    await page.waitForTimeout(150);
    await page.screenshot({ path: path.join(OUT, `extension-${name}-${width}.png`), fullPage });
  }
}

/** Holds the answer back `ms`, and can mark the first piece Can't tell (the sample has none). Nothing else changes. */
const hold = ([ms, forceOne]) => {
  const W = window.Worker;
  window.Worker = class extends W {
    constructor(url, opts) {
      super(url, opts);
      this.addEventListener("message", (e) => {
        const r = e.data?.result?.readings;
        if (!Array.isArray(r) || e.held) return;
        if (forceOne && r[0]) Object.assign(r[0], { status: "cant_tell", why: "low_confidence" });
        if (!ms) return;
        e.stopImmediatePropagation();
        setTimeout(() => this.dispatchEvent(Object.assign(new MessageEvent("message", { data: e.data }), { held: true })), ms);
      });
    }
  };
};

async function open(args) {
  const page = await context.newPage();
  if (args) await page.addInitScript(hold, args);
  await page.goto(`${ext}/fix.html`);
  await page.getByText("The reader is ready.").waitFor({ timeout: 60_000 });
  return page;
}

let page = await open([6000, false]);
await shots(page, "first");
await page.locator("#file").setInputFiles(NY);
await page.locator("#preview").waitFor({ state: "visible" });
await shots(page, "reading");
await page.locator("#results").waitFor({ state: "visible", timeout: 60_000 });
await shots(page, "finish", true);
await page.close();

page = await open([0, true]);
await page.locator("#file").setInputFiles(NY);
await page.locator("#results").waitFor({ state: "visible", timeout: 60_000 });
await shots(page, "cant-tell", true); // SAMPLE: one piece forced to Can't tell
await page.close();

page = await open();
await page.locator("#file").setInputFiles({ name: "notes.pdf", mimeType: "application/pdf", buffer: Buffer.from("not a pdf") });
await page.locator("#error").waitFor({ state: "visible" });
await shots(page, "error");
await page.close();

page = await context.newPage();
await page.setViewportSize({ width: 360, height: 300 });
await page.addInitScript(() => {
  const real = chrome.tabs.query.bind(chrome.tabs);
  chrome.tabs.query = async (q) => (q?.active ? [{ url: "https://example.org/worksheets/grade-3-fractions.pdf" }] : real(q));
});
await page.goto(`${ext}/popup.html`);
await page.locator("#fix-tab").waitFor({ state: "visible" });
await page.locator("body").screenshot({ path: path.join(OUT, "extension-popup.png") });
await context.close();
console.log(`stills written to ${OUT}`);
