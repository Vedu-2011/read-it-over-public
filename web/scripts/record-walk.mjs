// Records about 90 silent seconds of the whole site the way a judge would see it, with a drawn mouse pointer: see
// Question 16 fixed, scroll home, open /fix, play New York's page, open a whole real test, answer a can't tell, save the PDF, How.
// usage: node scripts/record-walk.mjs <url of the site> <outdir> <worksheet.pdf> "<words for the first can't tell>"
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [base, out, file, words] = process.argv.slice(2);
if (!words) { console.error('usage: node scripts/record-walk.mjs <url> <outdir> <worksheet.pdf> "<words>"'); process.exit(1); }
const [W, H] = [1440, 900];
const SCROLL_MS = 24_000;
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
async function press(id) {
  const el = page.getByTestId(id).first();
  for (let i = 0; i < 400; i++) { // roll the wheel until it is on screen, like a hand does
    const y = (await el.boundingBox())?.y ?? 0;
    if (y > 70 && y < H - 90) break;
    await page.mouse.wheel(0, Math.max(-600, Math.min(600, (y - H / 2) / 3)));
    await page.waitForTimeout(30);
  }
  await page.waitForTimeout(500);
  const b = await el.boundingBox();
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 25 });
  await page.mouse.down(); await page.waitForTimeout(80); await page.mouse.up();
  at(id);
}

await page.goto(base, { waitUntil: "load" });
await until(3); await press("show-fix");
await until(12); await page.mouse.move(W * 0.72, H * 0.6, { steps: 20 });
// down the whole home page at one steady speed
const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight - scrollY);
const from = Date.now();
for (let sent = 0; sent < total;) {
  const due = Math.min(total, (total * (Date.now() - from)) / SCROLL_MS);
  await page.mouse.wheel(0, due - sent);
  sent = due;
  await page.waitForTimeout(16);
}
at("end of home");
await until(39); await page.locator('nav a[href="/fix/"]').click(); at("fix a worksheet");
await page.waitForURL("**/fix/");
const opened = Date.now();
await page.waitForTimeout(1800); await press("sample");
await page.waitForFunction(() => document.querySelector(".pl-caption-word")?.textContent);
const firstWords = ((Date.now() - opened) / 1000).toFixed(1);
at(`first words, ${firstWords} s after /fix opened`);
await until(51); await press("mode-today-side");
await until(54); await press("mode-fixed-side");
await until(57); await press("again");
await until(59.5);
await page.getByTestId("file-input").setInputFiles(file); at("whole test opened");
await page.waitForFunction(() => /^Read \d+ of/.test(document.querySelector('[data-testid="page-counter"]')?.textContent || ""), null, { timeout: 60_000 });
at("all pages read");
await until(68); await press("jump-needs");
await until(70.5); await press("type-answer");
await page.keyboard.type(words, { delay: 40 });
await until(75); await press("hear-typed");
await until(78); await press("done-typed");
await page.waitForFunction(() => { const b = document.querySelector('[data-testid="download-pdf"]'); return b && !b.ariaDisabled; }, null, { timeout: 60_000 });
await until(81);
const [d] = await Promise.all([page.waitForEvent("download"), press("download-pdf")]);
await d.saveAs(path.join(out, "saved.pdf"));
await until(84); await page.mouse.wheel(0, -200); await page.waitForTimeout(700); // the header comes back on the way up
const how = await page.locator('nav a[href="/how/"]').boundingBox();
await page.mouse.move(how.x + how.width / 2, how.y + how.height / 2, { steps: 25 });
await page.mouse.down(); await page.mouse.up(); at("How it works");
await until(90);
const video = page.video();
await ctx.close();
fs.renameSync(await video.path(), path.join(out, "raw.webm"));
await browser.close();
console.log(JSON.stringify({ steps, firstWords, errors }, null, 1));
