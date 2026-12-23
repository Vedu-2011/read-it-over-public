// Records about 60 seconds of /fix, silent, with a drawn mouse pointer: the New York page plays, then a whole real
// test goes in, pages arrive one by one, a teacher answers the one I can't tell, and saves the PDF.
// usage: node scripts/record-fix.mjs <url of /fix/> <outdir> <worksheet.pdf> "<words for the first can't tell>"
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { silentVoice } from "../tests/real/silent-voice.mjs";

const [url, out, file, words] = process.argv.slice(2);
if (!words) { console.error('usage: node scripts/record-fix.mjs <url> <outdir> <worksheet.pdf> "<words>"'); process.exit(1); }
const [W, H] = [1440, 900];
fs.mkdirSync(out, { recursive: true });

const browser = await chromium.launch({ args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"] });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: out, size: { width: W, height: H } }, acceptDownloads: true });
await ctx.addInitScript(() => addEventListener("DOMContentLoaded", () => {
  const dot = document.createElement("div");
  dot.style.cssText = "position:fixed;left:0;top:0;width:22px;height:22px;margin:-11px;border-radius:50%;background:#15151599;box-shadow:0 0 0 3px #fff;z-index:9999;pointer-events:none";
  document.body.append(dot);
  addEventListener("mousemove", (e) => (dot.style.transform = `translate(${e.clientX}px,${e.clientY}px)`), true);
}));
await ctx.addInitScript(silentVoice);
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

await page.goto(url, { waitUntil: "load" });
await until(3); await press("sample");
await until(5.5); await press("play");
await until(13); await press("mode-today-side");
await until(19); await press("mode-fixed-side");
await until(23.5); await press("again");
await until(26);
await page.getByTestId("file-input").setInputFiles(file); at("whole test opened");
await page.waitForFunction(() => /^Read \d+ of/.test(document.querySelector('[data-testid="page-counter"]')?.textContent || ""), null, { timeout: 60_000 });
at("all pages read");
await until(35);
for (let i = 0; i < 90; i++) { await page.mouse.wheel(0, 40); await page.waitForTimeout(30); } // look down the pages
await until(41);
await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
await until(42.5); await press("jump-needs");
await until(45); await press("type-answer");
await page.keyboard.type(words, { delay: 45 });
await until(51); await press("hear-typed");
await until(54); await press("done-typed");
await page.waitForFunction(() => { const b = document.querySelector('[data-testid="download-pdf"]'); return b && !b.disabled; }, null, { timeout: 60_000 });
await until(57);
const [d] = await Promise.all([page.waitForEvent("download"), press("download-pdf")]);
await d.saveAs(path.join(out, "saved.pdf"));
await until(60);
const video = page.video();
await ctx.close();
fs.renameSync(await video.path(), path.join(out, "raw.webm"));
await browser.close();
console.log(JSON.stringify({ steps, errors }, null, 1));
