// Renders each part of the clay fraction alone (transparent PNG) from the live scene, for phones / no-WebGL / reduced motion.
// usage: (dev or prod server running) node scripts/hero-stills.mjs http://localhost:3120
// The site loads WebP copies (much smaller): afterwards run `cwebp public/hero/part-X.png -o public/hero/part-X.webp` for each part.
import { chromium } from "playwright";
import { launchSilent } from "../tests/silent-browser.mjs";
import { mkdirSync } from "node:fs";
const base = process.argv[2] || "http://localhost:3120";
mkdirSync("public/hero", { recursive: true });
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
for (const part of ["top", "bar", "bot", "q"]) {
  await page.goto(`${base}/?shot=${part}`, { waitUntil: "load" });
  await page.waitForSelector('[data-testid="hear-fraction"] .frac-stage[data-live="true"]', { timeout: 20000 });
  await page.waitForTimeout(600);
  const png = await page.evaluate(() => {
    const c = document.querySelector('[data-testid="hear-fraction"] canvas');
    // crop the centered square (height x height) out of the wide tile canvas
    const s = c.height, x = Math.round((c.width - s) / 2);
    const out = document.createElement("canvas");
    out.width = 720; out.height = 720;
    out.getContext("2d").drawImage(c, x, 0, s, s, 0, 0, 720, 720);
    return out.toDataURL("image/png");
  });
  const { writeFileSync } = await import("node:fs");
  writeFileSync(`public/hero/part-${part}.png`, Buffer.from(png.split(",")[1], "base64"));
  console.log("saved", part);
}
await browser.close();
