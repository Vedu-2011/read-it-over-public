// Frame timing through the Question 16 film: scrolls through it at a steady speed and back, records every frame
// interval (requestAnimationFrame) and the tile memory at each end (a memory dump stalls frames, so never mid-scroll). --css="..." tries a change without a rebuild.
// usage: node scripts/paint-smooth.mjs <url> <out.json> [--css="..."] [--label=name]
import fs from "node:fs";
import { openProbe } from "./paint-lib.mjs";

const argv = process.argv.slice(2);
const flags = Object.fromEntries(argv.filter((a) => a.startsWith("--")).map((a) => { const i = a.indexOf("="); return i < 0 ? [a.slice(2), true] : [a.slice(2, i), a.slice(i + 1)]; }));
const [url, out] = argv.filter((a) => !a.startsWith("--"));
const STEP_PX = 40;
const p = await openProbe({ url, css: flags.css, small: true });
await p.page.mouse.move(p.W * 0.62, p.H * 0.55);
await p.page.waitForTimeout(3500);
const [from, to] = await p.page.evaluate(() => {
  const qs = document.querySelector(".qs");
  const top = qs.getBoundingClientRect().top + scrollY;
  return [top, top + qs.offsetHeight - innerHeight];
});
await p.scrollTo(from, 400);
await p.page.waitForTimeout(1500);
await p.page.evaluate(() => {
  window.__gaps = [];
  window.__last = performance.now();
  const tick = (t) => { window.__gaps.push(t - window.__last); window.__last = t; requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
});
const mem = [];
const gaps = [];
for (const [a, b] of [[from, to], [to, from]]) {
  const steps = Math.ceil(Math.abs(b - a) / STEP_PX);
  for (let i = 0; i < steps; i++) {
    await p.page.mouse.wheel(0, Math.sign(b - a) * STEP_PX);
    await p.page.waitForTimeout(16);
  }
  await p.page.waitForTimeout(1500);
  gaps.push(...(await p.page.evaluate(() => window.__gaps.splice(0))).slice(1));
  mem.push(await p.memoryDump()); // a dump stalls a frame, so its frames are left out
  await p.page.evaluate(() => { window.__gaps.length = 0; window.__last = performance.now(); });
}
gaps.sort((x, y) => x - y);
const q = (k) => Math.round(gaps[Math.floor(k * (gaps.length - 1))] * 10) / 10;
const res = { label: flags.label || "base", css: flags.css || "", frames: gaps.length, p50: q(0.5), p95: q(0.95), p99: q(0.99), max: q(1), over33: gaps.filter((g) => g > 33.4).length, peakTileMB: Math.max(...mem.map((m) => m.tileMB)), mem };
fs.writeFileSync(out, JSON.stringify(res, null, 1));
console.log(JSON.stringify({ ...res, mem: undefined }));
await p.browser.close();
