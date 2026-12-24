// Stills of /fix at one screen size, for checking layout by eye: the first screen, the New York page playing in both
// modes, its finish, and a long practice file opening, playing, its "can't tell" cards and its finish.
// Set ONLY=hero for the first screen alone.
// It also measures anything lit that runs past the paper or the window, and how long each step took.
// usage: node scripts/polish-shots.mjs <url of /fix/> <outdir> <width> <height> [long.pdf ...]
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [url, out, w = "1440", h = "900", ...files] = process.argv.slice(2);
if (!url || !out) {
  console.error("usage: node scripts/polish-shots.mjs <url> <outdir> <width> <height> [long.pdf ...]");
  process.exit(1);
}
const [W, H] = [Number(w), Number(h)];
const tag = `${W}x${H}`;
fs.mkdirSync(out, { recursive: true });

const browser = await launchSilent(chromium, {}, { pace: "calm" });
const report = { size: tag, steps: [], cut: [], errors: [] };

/** Every lit tag, bubble, caption or headline whose box goes past its paper or past the window. */
async function cutOff(page, where) {
  const found = await page.evaluate(() => {
    const out = [];
    const vw = document.documentElement.clientWidth;
    const vh = window.innerHeight;
    const sel = ".pl-tag, .pl-bubble, .pl-caption, .pl-title, .pl-head, .pl-intro > *, .pl-well-say, .pl-go, .pl-show-big, .pl-limits, .pl-steps, .pl-drawing-tag, .pl-says p, .pl-band-say";
    for (const el of document.querySelectorAll(sel)) {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      const paper = el.closest(".pl-page")?.getBoundingClientRect();
      const label = `${el.className.split(" ")[0]} "${(el.textContent || "").trim().slice(0, 40)}"`;
      if (r.right > vw + 1 || r.left < -1) out.push(`${label} past the window side (${Math.round(r.left)}..${Math.round(r.right)} of ${vw})`);
      if (el.matches(".pl-side .pl-caption") && r.top < vh && r.bottom > vh + 1) out.push(`${label} past the window bottom (${Math.round(r.bottom)} > ${vh})`);
      if (paper && (r.right > paper.right + 1 || r.left < paper.left - 1)) out.push(`${label} past the paper (${Math.round(r.right)} > ${Math.round(paper.right)})`);
      if (el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).overflowX !== "visible") out.push(`${label} clipped inside itself`);
    }
    for (const el of document.querySelectorAll(".pl-need-marks, .pl-need-row, .pl-need-words")) {
      const [r, box] = [el.getBoundingClientRect(), (el.closest(".pl-need-crop") ?? el.closest(".pl-need")).getBoundingClientRect()];
      if (r.right > box.right + 1 || r.left < box.left - 1) out.push(`${el.className} past its card (${Math.round(r.left)}..${Math.round(r.right)} of ${Math.round(box.left)}..${Math.round(box.right)})`);
    }
    return out;
  });
  for (const f of found) report.cut.push(`${where}: ${f}`);
}

async function shot(page, name) {
  await page.screenshot({ path: path.join(out, `${tag}-${name}.png`) });
}

async function fresh() {
  const page = await browser.newPage({ viewport: { width: W, height: H } });
  page.on("pageerror", (e) => report.errors.push(String(e)));
  await page.goto(url, { waitUntil: "load" });
  return page;
}

// ---- the first screen and the New York page ----
{
  const page = await fresh();
  await page.waitForTimeout(2500);
  await shot(page, "01-hero");
  await cutOff(page, "hero");
  if (process.env.ONLY === "hero") {
    await browser.close();
    console.log(JSON.stringify(report));
    process.exit(0);
  }
  const t0 = Date.now();
  await page.getByTestId("sample").click();
  await page.waitForFunction(() => !document.querySelector('[data-testid="play"]')?.disabled, null, { timeout: 60_000 });
  report.steps.push(`sample playable after ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  await page.waitForTimeout(250);
  await shot(page, "02-sample-open");
  const play = W < 1024 ? "play-dock" : "play"; // the sample plays by itself, so nothing is pressed here
  for (let i = 1; i <= 4; i++) {
    await page.waitForTimeout(1600);
    await shot(page, `03-sample-fixed-${i}`);
    await cutOff(page, `sample fixed ${i}`);
  }
  await page.getByTestId(W < 1024 ? "mode-today-dock" : "mode-today-side").click();
  for (let i = 1; i <= 3; i++) {
    await page.waitForTimeout(1600);
    await shot(page, `04-sample-today-${i}`);
    await cutOff(page, `sample today ${i}`);
  }
  if (/^Pause/.test((await page.getByTestId(play).getAttribute("aria-label")) ?? "")) await page.getByTestId(play).click();
  await page.waitForFunction(() => { const b = document.querySelector('[data-testid="download-pdf"]'); return b && !b.ariaDisabled; }, null, { timeout: 90_000 });
  report.steps.push(`sample PDF ready after ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  await page.locator("#pl-finish-title").scrollIntoViewIfNeeded();
  await page.evaluate(() => document.querySelector(".pl-finish")?.scrollIntoView({ block: "start" }));
  await page.waitForTimeout(900);
  await shot(page, "05-sample-finish");
  await cutOff(page, "sample finish");
  await page.close();
}

// ---- long files ----
for (const file of files) {
  const name = path.basename(file, ".pdf");
  const page = await fresh();
  await page.waitForTimeout(800);
  const t0 = Date.now();
  await page.getByTestId("file-input").setInputFiles(file);
  await page.waitForTimeout(1500);
  await shot(page, `10-${name}-loading`);
  await page.waitForFunction(() => /^Read \d+ of/.test(document.querySelector('[data-testid="page-counter"]')?.textContent || ""), null, { timeout: 240_000 });
  report.steps.push(`${name}: every page read after ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  await page.waitForTimeout(2000);
  await shot(page, `11-${name}-landed`);
  await page.getByTestId(W < 1024 ? "play-dock" : "play").click();
  for (let i = 1; i <= 3; i++) {
    await page.waitForTimeout(2200);
    await shot(page, `12-${name}-playing-${i}`);
    await cutOff(page, `${name} playing ${i}`);
  }
  await page.getByTestId(W < 1024 ? "play-dock" : "play").click().catch(() => {});
  const needs = page.getByTestId("jump-needs");
  if (await needs.count()) {
    await needs.click();
    await page.waitForTimeout(1500);
    await shot(page, `13-${name}-needs`);
    await cutOff(page, `${name} needs`);
  }
  const map = page.getByTestId("map").getByRole("button", { name: /can't tell|by hand/i }).first();
  if (W >= 1024 && (await map.count())) {
    await map.click();
    await page.waitForTimeout(1600);
    await shot(page, `14-${name}-map-mark`);
  }
  await page.evaluate(() => document.querySelector(".pl-finish")?.scrollIntoView({ block: "start" }));
  await page.waitForTimeout(1200);
  await shot(page, `15-${name}-finish`);
  await cutOff(page, `${name} finish`);
  await page.close();
}

await browser.close();
fs.writeFileSync(path.join(out, `${tag}-report.json`), JSON.stringify(report, null, 1));
console.log(JSON.stringify(report, null, 1));
