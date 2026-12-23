// One pass down the home page and back up, with tile memory measured at every rest. --css="..." adds a style first,
// so one suspect at a time can be switched off and its share of the memory read off.
// usage: node scripts/paint-attrib.mjs <url> <out.json> [--css="..."] [--label=name] [--gpu-mb=N]
import fs from "node:fs";
import { openProbe } from "./paint-lib.mjs";

const argv = process.argv.slice(2);
const flags = Object.fromEntries(argv.filter((a) => a.startsWith("--")).map((a) => { const i = a.indexOf("="); return i < 0 ? [a.slice(2), true] : [a.slice(2, i), a.slice(i + 1)]; }));
const [url, out] = argv.filter((a) => !a.startsWith("--"));
const p = await openProbe({ url, css: flags.css, gpuMb: flags["gpu-mb"] });
await p.page.mouse.move(p.W * 0.62, p.H * 0.55);
await p.page.waitForTimeout(3500);
const stops = await p.stops();
const rows = [];
for (const [dir, list] of [["down", stops], ["up", [...stops].reverse()]]) {
  for (const s of list) {
    await p.scrollTo(s.y, 120);
    await p.page.waitForTimeout(1200);
    const tbl = await p.layerTable();
    rows.push({ dir, stop: s.name, layers: tbl.length, ...(await p.memoryDump()), cc: (await p.ccLayers()).slice(0, 4).map((r) => `${r.name} ${r.w}x${r.h} @${r.scale}x ${r.mb} MB`) });
  }
}
const peak = Math.max(...rows.map((r) => r.tileMB));
fs.writeFileSync(out, JSON.stringify({ label: flags.label || "base", css: flags.css || "", gpu: p.gpu, peakTileMB: peak, rows }, null, 1));
console.log(`${flags.label || "base"}: peak tile ${peak} MB; ` + rows.filter((r) => r.dir === "down").map((r) => `${r.stop} ${r.tileMB}`).join(", "));
await p.browser.close();
