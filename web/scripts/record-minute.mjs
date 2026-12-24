// Records one silent minute of the site as a visitor uses it, with a drawn mouse pointer: see Question 16 fixed, scroll home,
// open Fix, hear New York's page before and after, download the fixed PDF, How it works.
// usage: node scripts/record-minute.mjs <url of the site> <outdir>
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [base, out] = process.argv.slice(2);
if (!out) { console.error("usage: node scripts/record-minute.mjs <url> <outdir>"); process.exit(1); }
const [W, H] = [1440, 900];
const SCROLL_MS = 20_000;
fs.mkdirSync(out, { recursive: true });

const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"] }, { pace: "calm" });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: out, size: { width: W, height: H } }, acceptDownloads: true });
await ctx.addInitScript(() => addEventListener("DOMContentLoaded", () => {
  const dot = document.createElement("div");
  dot.style.cssText = "position:fixed;left:0;top:0;width:22px;height:22px;margin:-11px;border-radius:50%;background:#15151599;box-shadow:0 0 0 3px #fff;z-index:9999;pointer-events:none";
  document.body.append(dot);
  addEventListener("mousemove", (e) => (dot.style.transform = `translate(${e.clientX}px,${e.clientY}px)`), true);
}));
const page = await ctx.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
const t0 = Date.now();
const steps = [];
const at = (what) => steps.push(`${((Date.now() - t0) / 1000).toFixed(1)} s ${what}`);
const until = (s) => page.waitForTimeout(Math.max(0, s * 1000 - (Date.now() - t0)));
async function press(el, what) {
  for (let i = 0; i < 400; i++) { // roll the wheel until it is on screen, like a hand does
    const y = (await el.boundingBox())?.y ?? 0;
    if (y > 5 && y < H - 60) break;
    await page.mouse.wheel(0, Math.max(-600, Math.min(600, (y - H / 2) / 3)));
    await page.waitForTimeout(30);
  }
  await page.waitForTimeout(300);
  for (let i = 0; i < 6; i++) { // the page can still be gliding: aim again until the pointer is really on it
    const b = await el.boundingBox();
    const [x, y] = [b.x + b.width / 2, b.y + b.height / 2];
    await page.mouse.move(x, y, { steps: i ? 6 : 25 });
    if (await el.evaluate((n, [x, y]) => n.contains(document.elementFromPoint(x, y)), [x, y])) break;
    await page.waitForTimeout(150);
  }
  await page.mouse.down(); await page.waitForTimeout(80); await page.mouse.up();
  at(what);
}
const id = (name) => page.locator(`[data-testid="${name}"]:visible`).first();

await page.goto(base, { waitUntil: "load" });
await until(2.5); await press(id("show-fix"), "show the fix");
await until(9.5); await page.mouse.move(W * 0.72, H * 0.6, { steps: 20 });
const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight - scrollY);
const from = Date.now();
for (let sent = 0; sent < total;) { // down the whole home page at one steady speed
  const due = Math.min(total, (total * (Date.now() - from)) / SCROLL_MS);
  await page.mouse.wheel(0, due - sent);
  sent = due;
  await page.waitForTimeout(16);
}
at("end of home");
await until(31.5); await press(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Fix a worksheet" }), "fix a worksheet");
await page.waitForURL("**/fix/");
const opened = Date.now();
await page.waitForTimeout(1000); await press(id("sample"), "try New York's page");
await page.waitForFunction(() => document.querySelector(".pl-caption-word")?.textContent);
const firstWords = ((Date.now() - opened) / 1000).toFixed(1);
at(`first words, ${firstWords} s after Fix opened`);
await until(43); await press(id("mode-today-side"), "the file as it was");
await until(47); await press(id("mode-fixed-side"), "the fixed one");
const save = id("download-pdf");
await page.waitForFunction(() => { const b = document.querySelector('[data-testid="download-pdf"]'); return b && !b.ariaDisabled; }, null, { timeout: 60_000 });
await until(51);
const [d] = await Promise.all([page.waitForEvent("download"), press(save, "download the fixed PDF")]);
await d.saveAs(path.join(out, "fixed.pdf"));
await until(54); await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await page.waitForTimeout(800);
await press(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "How it works" }), "how it works");
await page.waitForURL("**/how/");
await until(57); for (let i = 0; i < 90; i++) { await page.mouse.wheel(0, 14); await page.waitForTimeout(16); }
await until(60.5);
const video = page.video();
await ctx.close();
fs.renameSync(await video.path(), path.join(out, "raw.webm"));
await browser.close();
console.log(JSON.stringify({ steps, firstWords, errors }, null, 1));
