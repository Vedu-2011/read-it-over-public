// Records "Add math it missed" on the made-up worksheet, silent, with a drawn mouse pointer: a box round a fraction
// drawn as shapes, the fraction shortcut, a box round "5n", and the finish. Prints when the good part starts, so
// ffmpeg can cut the wait for the reader away.
// usage: node scripts/record-add.mjs <url of /fix/> <outdir>
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [url, out] = process.argv.slice(2);
if (!out) { console.error("usage: node scripts/record-add.mjs <url> <outdir>"); process.exit(1); }
const [W, H] = [1440, 900];
fs.mkdirSync(out, { recursive: true });

const browser = await launchSilent(chromium, {}, { pace: "calm" });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: out, size: { width: W, height: H } } });
await ctx.addInitScript(() => addEventListener("DOMContentLoaded", () => {
  const dot = document.createElement("div");
  dot.style.cssText = "position:fixed;left:0;top:0;width:22px;height:22px;margin:-11px;border-radius:50%;background:#15151599;box-shadow:0 0 0 3px #fff;z-index:9999;pointer-events:none";
  document.body.append(dot);
  addEventListener("mousemove", (e) => (dot.style.transform = `translate(${e.clientX}px,${e.clientY}px)`), true);
}));
const page = await ctx.newPage();
const t0 = Date.now();
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
const secs = () => (Date.now() - t0) / 1000;
const id = (x) => page.getByTestId(x).first();
const pause = (ms) => page.waitForTimeout(ms);
async function press(x) {
  const b = await id(x).boundingBox();
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 24 });
  await pause(200);
  await page.mouse.down(); await pause(80); await page.mouse.up();
}
/** a box given in PDF points from the bottom left of page 1 */
async function drag([x0, y0, x1, y1]) {
  const r = await page.locator('[data-testid="add-layer"][data-page="1"]').boundingBox();
  const k = r.width / 612;
  const [a, b] = [[r.x + x0 * k, r.y + (792 - y1) * k], [r.x + x1 * k, r.y + (792 - y0) * k]];
  await page.mouse.move(...a, { steps: 24 });
  await pause(200);
  await page.mouse.down();
  await page.mouse.move(...b, { steps: 24 });
  await page.mouse.up();
  await page.waitForFunction(() => document.querySelector('[data-testid="add-crop"]')?.getAttribute("aria-busy") === "false");
}
const added = (words) => page.waitForFunction((w) => document.querySelector('[data-testid="add-last"]')?.textContent.includes(`It is in the PDF: ${w}`), words);

await page.goto(url, { waitUntil: "load" });
await page.locator('input[type="file"]').first().setInputFiles(path.join(import.meta.dirname, "../tests/fixtures/missed.pdf"));
await page.waitForFunction(() => document.querySelector('[data-testid="page-counter"]')?.textContent.includes("Read 2 of 2 pages"), null, { timeout: 120_000 });
await pause(3500);
const start = secs();
await page.mouse.move(700, 500);
await pause(700);
await press("add-open");
await pause(1200);
await drag([80, 352, 110, 406]);
await pause(900);
await press("short-fraction");
await pause(300);
await page.keyboard.type("3", { delay: 90 });
await page.keyboard.press("Tab");
await page.keyboard.type("8", { delay: 90 });
await pause(400);
await press("short-go");
await pause(1200);
await press("add-save");
await added("three eighths");
await pause(1300);
await drag([175, 484, 193.5, 506]);
await pause(1800); // its own guess
await press("add-save");
await added("five n");
await pause(1300);
await press("add-close");
await pause(500);
// straight to the finish: a long scroll over page 2 shows nothing
await page.evaluate(() => scrollTo({ top: scrollY + document.querySelector('[data-testid="count-added"]').getBoundingClientRect().top - 330, behavior: "instant" }));
await pause(3200);
const end = secs();
const video = page.video();
await ctx.close();
await browser.close();
fs.renameSync(await video.path(), path.join(out, "add-raw.webm"));
console.log(JSON.stringify({ start: +start.toFixed(2), length: +(end - start).toFixed(2), errors }));
