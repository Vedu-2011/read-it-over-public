// Records 40 silent seconds of the home page as a visitor uses it, with a drawn mouse pointer: a look at Question 16 as the file keeps it,
// Show the fix, then the rest of the page at one steady speed.
// usage: node scripts/record-home.mjs <url of the site> <outdir>   (writes raw.webm; the page starts at the "ready" second it prints)
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [base, out] = process.argv.slice(2);
if (!out) { console.error("usage: node scripts/record-home.mjs <url> <outdir>"); process.exit(1); }
const [W, H] = [1440, 900];
fs.mkdirSync(out, { recursive: true });
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"] });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: out, size: { width: W, height: H } } });
await ctx.addInitScript(() => addEventListener("DOMContentLoaded", () => {
  const dot = document.createElement("div");
  dot.style.cssText = "position:fixed;left:0;top:0;width:22px;height:22px;margin:-11px;border-radius:50%;background:#15151599;box-shadow:0 0 0 3px #fff;z-index:9999;pointer-events:none";
  document.body.append(dot);
  addEventListener("mousemove", (e) => (dot.style.transform = `translate(${e.clientX}px,${e.clientY}px)`), true);
}));
const opened = Date.now();
const page = await ctx.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
await page.goto(base, { waitUntil: "load" });
await page.mouse.move(W * 0.72, H * 0.6);
await page.waitForTimeout(1200);
const t0 = Date.now();
const until = (s) => page.waitForTimeout(Math.max(0, s * 1000 - (Date.now() - t0)));
const y = () => page.evaluate(() => scrollY);
/** Roll to a place on the page at one steady speed. */
async function roll(to, ms) {
  const start = await y();
  const from = Date.now();
  for (let sent = 0; Math.abs(to - start - sent) > 0.5;) {
    const due = (to - start) * Math.min(1, (Date.now() - from) / ms);
    await page.mouse.wheel(0, due - sent);
    sent = due;
    await page.waitForTimeout(16);
  }
}
const scene = await page.evaluate(() => document.querySelector(".qs").getBoundingClientRect().top + scrollY);
await until(2.5); await roll(scene + 20, 2500);
await until(10); // time to read both sides
const b = await page.getByTestId("show-fix").boundingBox();
await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 30 });
await page.waitForTimeout(250);
await page.mouse.down(); await page.waitForTimeout(80); await page.mouse.up();
const part = await page.waitForFunction(() => document.querySelector(".qs-pin").dataset.part === "fixed").then(() => "fixed");
await until(16.5); await page.mouse.move(W * 0.72, H * 0.6, { steps: 20 });
await until(17); await roll(await page.evaluate(() => document.documentElement.scrollHeight - innerHeight), 21_000);
await until(40.5);
const video = page.video();
await ctx.close();
fs.renameSync(await video.path(), path.join(out, "raw.webm"));
await browser.close();
console.log(JSON.stringify({ ready: (t0 - opened) / 1000, part, errors }));
