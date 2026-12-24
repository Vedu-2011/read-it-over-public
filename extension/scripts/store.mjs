// Makes the Chrome Web Store pictures in extension/store/: the icon set and five 1280x800 stills taken from the real,
// built extension (Playwright's own Chromium, headless, silent). The listing words are in store/LISTING.md (by hand).
// Usage: npm run build && node scripts/store.mjs   (the page-map still uses ~/Hackathons/_data/forge/ny2023g3.pdf;
// FORGE_DATA=<folder> to point elsewhere; without it that still uses the one-page sample.)
import { chromium } from "@playwright/test";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { launchSilent, launchSilentContext } from "../../web/tests/silent-browser.mjs";
import { png } from "./icon.mjs";

const root = path.join(import.meta.dirname, "..");
const DIST = path.join(root, "dist");
const OUT = path.join(root, "store");
const SAMPLE = path.join(root, "..", "web", "public", "samples", "ny2023-grade3-page9.pdf");
const DATA = process.env.FORGE_DATA || path.join(os.homedir(), "Hackathons", "_data", "forge");
const LONG = path.join(DATA, "ny2023g3.pdf");
const SIZE = { width: 1280, height: 800 };
const RESULTS_MS = 180_000;

fs.mkdirSync(path.join(OUT, "icons"), { recursive: true });
fs.writeFileSync(path.join(OUT, "icon-128.png"), png(128, 16)); // the store icon: 96 px picture, 16 px clear space
for (const s of [16, 32, 48, 128]) fs.writeFileSync(path.join(OUT, "icons", `${s}.png`), png(s));

const files = { "/sample.pdf": SAMPLE, "/test.pdf": fs.existsSync(LONG) ? LONG : SAMPLE };
const server = http.createServer((req, res) => {
  const f = files[req.url || ""];
  if (!f) return res.writeHead(404).end();
  res.writeHead(200, { "content-type": "application/pdf", "access-control-allow-origin": "*" });
  fs.createReadStream(f).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;

const context = await launchSilentContext(chromium, fs.mkdtempSync(path.join(os.tmpdir(), "rio-store-")), {
  channel: "chromium", headless: true, viewport: SIZE, deviceScaleFactor: 1,
  args: [`--disable-extensions-except=${DIST}`, `--load-extension=${DIST}`],
});
let [sw] = context.serviceWorkers();
if (!sw) sw = await context.waitForEvent("serviceworker");
const ext = `chrome-extension://${new URL(sw.url()).host}`;
const shot = (page, name) => page.screenshot({ path: path.join(OUT, `${name}.png`) });

// 1. The finish line and the before/after pair, for a PDF link.
let page = await context.newPage();
await page.goto(`${ext}/fix.html?src=${encodeURIComponent(base + "/sample.pdf")}`);
await page.locator("#results").waitFor({ state: "visible", timeout: RESULTS_MS });
await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
await shot(page, "1-finish-line");

// 2. The page map and every piece with its picture, on a whole test booklet.
await page.goto(`${ext}/fix.html?src=${encodeURIComponent(base + "/test.pdf")}`);
await page.locator("#results").waitFor({ state: "visible", timeout: RESULTS_MS });
await page.evaluate(() => { document.activeElement?.blur(); document.getElementById("pages-wrap").scrollIntoView({ block: "start" }); window.scrollBy(0, -24); });
await page.waitForTimeout(400);
await shot(page, "2-every-page");
await page.close();

// 3. While it reads: the file's own words on screen. (Only timing is changed: the readings are held back 4 s so the
//    picture can be taken. Nothing on screen is made up.)
page = await context.newPage();
await page.addInitScript(() => {
  const W = window.Worker;
  window.Worker = class extends W {
    constructor(url, opts) {
      super(url, opts);
      this.addEventListener("message", (e) => {
        if (!e.data?.result?.readings || e.held) return;
        e.stopImmediatePropagation();
        setTimeout(() => this.dispatchEvent(Object.assign(new MessageEvent("message", { data: e.data }), { held: true })), 4000);
      });
    }
  };
});
await page.goto(`${ext}/fix.html`);
await page.getByText("The reader is ready.").waitFor({ timeout: RESULTS_MS });
await page.locator("#file").setInputFiles(SAMPLE);
await page.locator("#preview").waitFor({ state: "visible", timeout: 10_000 });
await page.waitForTimeout(500);
await page.evaluate(() => document.activeElement?.blur());
await shot(page, "3-while-reading");
await page.close();

// 4. The first screen, once the reader is ready.
page = await context.newPage();
await page.goto(`${ext}/fix.html`);
await page.getByText("The reader is ready.").waitFor({ timeout: RESULTS_MS });
await page.evaluate(() => document.activeElement?.blur());
await shot(page, "4-first-screen");
await page.close();

// 5. The toolbar popup on a PDF tab. A popup can't be photographed open in a headless browser, so its page is shown
//    on its own and told the active tab is a PDF; the rest is the real popup.
page = await context.newPage({ viewport: { width: 360, height: 300 }, deviceScaleFactor: 2 });
await page.addInitScript(() => {
  const real = chrome.tabs.query.bind(chrome.tabs);
  chrome.tabs.query = async (q) => (q?.active ? [{ url: "https://example.org/worksheets/grade-3-fractions.pdf" }] : real(q));
});
await page.goto(`${ext}/popup.html`);
await page.locator("#fix-tab").waitFor({ state: "visible" });
await page.evaluate(() => document.activeElement?.blur());
const popup = await page.locator("body").screenshot();
await page.close();
await context.close();
server.close();

const font = (w) => `url(data:font/woff2;base64,${fs.readFileSync(path.join(DIST, "fonts", `lexend-latin-${w}-normal.woff2`)).toString("base64")})`;
const css = `@font-face{font-family:L;src:${font(400)};font-weight:400}@font-face{font-family:L;src:${font(600)};font-weight:600}
html,body{margin:0;width:1280px;height:800px;overflow:hidden}
body{background:radial-gradient(60% 70% at 85% 30%,#ffc7a8 0%,rgba(255,199,168,0) 70%),#faf6ef;font-family:L;color:#2b2522;
display:grid;grid-template-columns:1fr 440px;align-items:center;gap:72px;padding:0 96px;box-sizing:border-box}
h1{margin:0 0 20px;font-size:56px;line-height:1.05;letter-spacing:-.035em;font-weight:600}h1 b{color:#2340e0;font-weight:600}
p{margin:0;font-size:24px;line-height:1.5;color:#5f5650;max-width:28ch}
img{width:440px;border-radius:18px;box-shadow:0 40px 80px -40px rgba(43,37,34,.55),0 10px 24px -16px rgba(43,37,34,.35)}`;
const b = await launchSilent(chromium, { channel: "chromium", headless: true });
const p = await b.newPage({ viewport: SIZE, deviceScaleFactor: 1 });
await p.setContent(`<!doctype html><style>${css}</style><div><h1>Open it from <b>any PDF tab.</b></h1>
<p>Or right-click a PDF link and pick “Fix and hear this PDF”.</p></div>
<img alt="" src="data:image/png;base64,${popup.toString("base64")}">`);
await p.evaluate(() => document.fonts.ready);
await p.screenshot({ path: path.join(OUT, "5-popup.png") });
await b.close();
console.log(`store pictures written to ${OUT}`);
