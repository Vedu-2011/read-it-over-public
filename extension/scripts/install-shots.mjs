// Takes the raw stills for docs/EXTENSION-INSTALL.md: the unzipped folder, chrome://extensions with Developer mode
// off and on, and the extension loaded. Fresh profiles, Playwright's own Chromium, silent.
// colorScheme null: Chrome's own page follows this computer, and Playwright's light default would half paint it on a dark one.
// Usage: node scripts/install-shots.mjs <unzipped parent folder> <out folder>
import { chromium } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { launchSilent, launchSilentContext } from "../../web/tests/silent-browser.mjs";

const parent = path.resolve(process.argv[2]);
const out = path.resolve(process.argv[3]);
const folder = path.join(parent, "read-it-over");
fs.mkdirSync(out, { recursive: true });
const viewport = { width: 1280, height: 720 };

const c1 = await launchSilentContext(chromium, fs.mkdtempSync(path.join(os.tmpdir(), "rio-shot-")), { channel: "chromium", headless: true, colorScheme: null, viewport });
const p = await c1.newPage();
await p.goto("chrome://extensions");
await p.waitForTimeout(800);
await p.screenshot({ path: path.join(out, "raw-ext-off.png") });
await p.locator("#devMode").click();
await p.waitForTimeout(800);
await p.screenshot({ path: path.join(out, "raw-ext-on.png") });
await c1.close();

const c2 = await launchSilentContext(chromium, fs.mkdtempSync(path.join(os.tmpdir(), "rio-shot-")), {
  channel: "chromium", headless: true, colorScheme: null, viewport, args: [`--disable-extensions-except=${folder}`, `--load-extension=${folder}`],
});
const q = await c2.newPage();
await q.goto("chrome://extensions");
await q.waitForTimeout(1000);
await q.screenshot({ path: path.join(out, "raw-ext-loaded.png") });
await q.goto("file://" + parent + "/");
await q.screenshot({ path: path.join(out, "raw-folder.png") });
await c2.close();

// The three stills for the doc: each raw shot framed on the house paper, with a persimmon ring on what to click.
const font = `url(data:font/woff2;base64,${fs.readFileSync(path.join(folder, "fonts", "lexend.woff2")).toString("base64")})`;
const img = (f) => `data:image/png;base64,${fs.readFileSync(path.join(out, f)).toString("base64")}`;
const css = `@font-face{font-family:L;src:${font};font-weight:100 900}
body{margin:0;background:#fbf6ee;font-family:L;color:#1d1a2b}.s{padding:36px 44px 44px;width:1200px;box-sizing:border-box}
h1{margin:0 0 18px;font-size:34px;letter-spacing:-.03em;font-weight:650}h1 b{color:#2743f0}
.f{position:relative;border-radius:14px;overflow:hidden;box-shadow:0 24px 48px -30px rgba(90,42,16,.55)}.f img{display:block;width:100%}
.r{position:absolute;border:5px solid #ff6b4a;border-radius:14px;box-shadow:0 0 0 6px rgba(255,107,74,.25)}
.z{display:flex;gap:28px;align-items:center;background:#ffe3cf;border-radius:14px;padding:34px}
.k{background:#fff;border-radius:12px;padding:22px 26px;font-size:22px;box-shadow:0 14px 30px -22px rgba(90,42,16,.6)}
.k small{display:block;color:#5b5669;font-size:16px;margin-top:8px;line-height:1.6}.a{font-size:40px;color:#2743f0}`;
const scale = 1112 / viewport.width; // the frame is 1112 px wide inside the 44 px margins
const ring = ([x, y, w, h]) => `<div class="r" style="left:${x * scale - 8}px;top:${y * scale - 8}px;width:${w * scale + 6}px;height:${h * scale + 6}px"></div>`;
const names = fs.readdirSync(folder).filter((n) => !n.startsWith(".")).sort();
const stills = [
  ["1-unzip", `<h1><b>1.</b> Unzip it. You get one folder.</h1><div class="z"><div class="k">read-it-over-extension.zip</div><div class="a">→</div>
    <div class="k">read-it-over<small>${names.join(" · ")}</small></div></div>`],
  ["2-developer-mode", `<h1><b>2.</b> Open chrome://extensions and turn on Developer mode.</h1><div class="f"><img src="${img("raw-ext-on.png")}">${ring([1232, 12, 44, 32])}${ring([22, 64, 132, 40])}</div>`],
  ["3-load-unpacked", `<h1><b>3.</b> Click Load unpacked and pick the read-it-over folder.</h1><div class="f"><img src="${img("raw-ext-loaded.png")}">${ring([344, 145, 400, 160])}</div>`],
];
const c3 = await launchSilent(chromium, { channel: "chromium", headless: true });
const page = await c3.newPage({ viewport: { width: 1200, height: 400 }, deviceScaleFactor: 1 });
for (const [name, body] of stills) {
  await page.setContent(`<!doctype html><style>${css}</style><div class="s">${body}</div>`);
  await page.evaluate(() => document.fonts.ready);
  await page.locator(".s").screenshot({ path: path.join(out, `${name}.png`) });
}
await c3.close();
console.log("stills in", out);
