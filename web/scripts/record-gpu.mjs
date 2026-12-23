// A copy of ~/Hackathons/shared/design/scripts/study.mjs, patched to record WITH the GPU (so WebGL and blur are smooth)
// and to act like a person: wait for the load intro, move the mouse, scroll the whole page at a steady speed.
// Read It Over: also presses the hero fraction ("Hear this fraction") and lets it play before scrolling.
// usage: node scripts/record-gpu.mjs <url> <outdir> [seconds=15] [width=1440] [height=900]
//   then: ffmpeg -i <outdir>/raw.webm -vf fps=2 <outdir>/f-%03d.jpg     (1 frame every 0.5 s)
import { chromium } from "playwright";
import { launchSilent } from "../tests/silent-browser.mjs";
import fs from "node:fs";
import path from "node:path";

const [url, out, secondsArg = "15", wArg = "1440", hArg = "900"] = process.argv.slice(2);
if (!url || !out) { console.error("usage: node scripts/record-gpu.mjs <url> <outdir> [seconds] [width] [height]"); process.exit(1); }
const SECONDS = Number(secondsArg), W = Number(wArg), H = Number(hArg);
const INTRO_MS = 3200; // watch the load intro before scrolling
const STEP_MS = 16;
const PRESS_MS = 8500; // the voice reads the file's text, then the fraction snaps back
fs.mkdirSync(out, { recursive: true });

const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"] }, { pace: "calm" });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: out, size: { width: W, height: H } } });
const page = await ctx.newPage();
// NO SOUND: headless Chromium speaks through the Mac's real speakers. This stand-in keeps a voice's timing and says nothing.
await page.addInitScript(() => {
  const MS_PER_CHAR = 74, GAP_MS = 400;
  let timers = [], free = 0;
  const fake = {
    speaking: false, pending: false, paused: false,
    getVoices: () => [], addEventListener() {}, removeEventListener() {}, pause() {}, resume() {},
    cancel() { timers.forEach(clearTimeout); timers = []; free = 0; },
    speak(u) {
      const from = Math.max(0, free - performance.now());
      const end = from + u.text.length * MS_PER_CHAR;
      free = performance.now() + end + GAP_MS;
      timers.push(setTimeout(() => u.onstart?.(new Event("start")), from + 20));
      for (const m of u.text.matchAll(/\S+/g)) {
        timers.push(setTimeout(() => u.onboundary?.(Object.assign(new Event("boundary"), { name: "word", charIndex: m.index })), from + 20 + m.index * MS_PER_CHAR));
      }
      timers.push(setTimeout(() => u.onend?.(new Event("end")), end + 20));
    },
  };
  Object.defineProperty(window, "speechSynthesis", { value: fake, configurable: true });
});
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
const t0 = Date.now();
await page.goto(url, { waitUntil: "load", timeout: 60000 });
const loadMs = Date.now() - t0;
await page.mouse.move(W * 0.3, H * 0.6);
await page.waitForTimeout(INTRO_MS / 2);
await page.mouse.move(W * 0.72, H * 0.7, { steps: 30 }); // the fraction leans toward the cursor
await page.waitForTimeout(INTRO_MS / 2 - 500);
const btn = page.locator(W >= 1024 ? "[data-testid=hear-fraction]" : "[data-testid=hear-fraction-narrow]");
const box = (await btn.count()) ? await btn.boundingBox() : null; // /how has no button to press
if (box) {
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 20 });
  await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up();
  await page.waitForTimeout(PRESS_MS);
}

const total = await page.evaluate(() => document.documentElement.scrollHeight - window.innerHeight);
const scrollMs = Math.max(1000, SECONDS * 1000 - INTRO_MS - (box ? PRESS_MS : 0) - 600); // never zero, or the loop below never ends
// time-based: each wheel call takes a different time, so send whatever distance is due by now
const start = Date.now();
let sent = 0;
while (sent < total) {
  const due = Math.min(total, (total * (Date.now() - start)) / scrollMs);
  await page.mouse.wheel(0, due - sent);
  sent = due;
  await page.waitForTimeout(STEP_MS);
}
await page.waitForTimeout(600);
const gpu = await page.evaluate(() => {
  const gl = document.createElement("canvas").getContext("webgl2");
  const ext = gl?.getExtension("WEBGL_debug_renderer_info");
  return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : "unknown";
});
const video = page.video();
await ctx.close();
const raw = await video.path();
fs.renameSync(raw, path.join(out, "raw.webm"));
await browser.close();
console.log(JSON.stringify({ loadMs, trimStartSeconds: (loadMs / 1000).toFixed(2), scrolled: Math.round(total), gpu, errors }));
