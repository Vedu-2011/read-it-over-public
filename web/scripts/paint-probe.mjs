// Paint probe, the long run: scrolls the home page like a person (wheel steps, up and down, slow and fast), rests in
// every scene, and at every rest saves what the screen stream really showed plus the layers and tile memory.
// usage: node scripts/paint-probe.mjs <url> <outdir> [minutes=5] [--gpu-mb=N] [--hide] [--path=/how/]
// then:  python3 scripts/paint-diff.py <outdir>     (compares every rest with the first clean still of that scene)
import fs from "node:fs";
import path from "node:path";
import { openProbe } from "./paint-lib.mjs";

const argv = process.argv.slice(2);
const flags = Object.fromEntries(argv.filter((a) => a.startsWith("--")).map((a) => { const i = a.indexOf("="); return i < 0 ? [a.slice(2), true] : [a.slice(2, i), a.slice(i + 1)]; }));
const [url, out, minutesArg = "5"] = argv.filter((a) => !a.startsWith("--"));
if (!url || !out) { console.error("usage: node scripts/paint-probe.mjs <url> <outdir> [minutes] [--gpu-mb=N] [--hide] [--path=/how/]"); process.exit(1); }
const MINUTES = Number(minutesArg);
const REST_MS = 1600;
const HIDDEN_MS = 1500;
/** px per wheel step, one per pass: slow, quick, very slow, a fling */
const SPEEDS = [60, 220, 30, 400];
fs.mkdirSync(path.join(out, "rest"), { recursive: true });

const p = await openProbe({ url: new URL(flags.path || "/", url).href, gpuMb: flags["gpu-mb"] });
console.log("renderer:", p.gpu);
await p.page.mouse.move(p.W * 0.62, p.H * 0.55);
await p.page.waitForTimeout(3500); // the load intro
const stops = await p.stops();
fs.mkdirSync(path.join(out, "shot"), { recursive: true });
fs.writeFileSync(path.join(out, "stops.json"), JSON.stringify(stops, null, 1));

/** Freeze the page and wake it again, as Chrome does to a background tab. Headless Chromium never really hides a page:
 *  another tab in front, or a minimized window, leaves document.visibilityState "visible" (checked Dec 23 2026). */
async function hideAndShow() {
  await p.cdp.send("Page.setWebLifecycleState", { state: "frozen" });
  await p.page.waitForTimeout(HIDDEN_MS);
  await p.cdp.send("Page.setWebLifecycleState", { state: "active" });
}

const t0 = Date.now();
const over = () => Date.now() - t0 >= MINUTES * 60000;
let pass = 0;
while (!over()) {
  const order = pass % 2 === 0 ? stops : [...stops].reverse();
  const speed = SPEEDS[pass % SPEEDS.length];
  for (const s of order) {
    if (over()) break;
    await p.scrollTo(s.y, speed);
    await p.page.waitForTimeout(REST_MS);
    if (flags.hide && pass % 2 === 1 && s.name.startsWith("q16")) { await hideAndShow(); await p.page.waitForTimeout(REST_MS); }
    const file = `p${String(pass).padStart(3, "0")}-${s.name}.jpg`;
    const shot = p.frame();
    if (shot) fs.writeFileSync(path.join(out, "rest", file), Buffer.from(shot, "base64"));
    const tbl = await p.layerTable();
    const row = {
      t: Math.round((Date.now() - t0) / 1000), pass, speed, stop: s.name, file,
      // live 3D canvases keep turning between the stream frame and the screenshot: paint-diff.py skips these boxes
      live: await p.page.evaluate(() => [...document.querySelectorAll("canvas:not(.qs-canvas)")].map((c) => c.getBoundingClientRect()).filter((r) => r.width > 0 && r.bottom > 0 && r.top < innerHeight).map((r) => [r.left, r.top, r.width, r.height].map(Math.round))),
      layers: tbl.length, layerMPx: Math.round(tbl.reduce((a, r) => a + r.px, 0) / 1e5) / 10,
      ...(await p.memoryDump()),
      cc: (await p.ccLayers()).slice(0, 5).map((r) => `${r.name} ${r.w}x${r.h} @${r.scale}x ${r.mb} MB`),
    };
    fs.appendFileSync(path.join(out, "log.jsonl"), JSON.stringify(row) + "\n");
    // a page screenshot draws every tile fresh, so it shows what the scene SHOULD look like (and it repairs the screen,
    // which is why screenshots alone never show this bug). paint-diff.py compares rest/ with shot/.
    await p.page.screenshot({ path: path.join(out, "shot", file), type: "jpeg", quality: 80 });
  }
  console.log(`pass ${pass} done at ${Math.round((Date.now() - t0) / 1000)} s, ${p.frames()} stream frames`);
  pass++;
}
await p.cdp.send("Page.stopScreencast").catch(() => {});
fs.writeFileSync(path.join(out, "summary.json"), JSON.stringify({ url, gpu: p.gpu, W: p.W, H: p.H, DPR: p.DPR, minutes: MINUTES, gpuMb: flags["gpu-mb"] || null, hide: !!flags.hide, passes: pass, frames: p.frames(), errors: p.errors }, null, 1));
await p.browser.close();
console.log(JSON.stringify({ gpu: p.gpu, passes: pass, frames: p.frames(), errors: p.errors.length }));
