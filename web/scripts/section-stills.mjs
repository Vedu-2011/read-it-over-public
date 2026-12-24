// Stills of one section of a page at chosen shares of its scroll (0 = it fills the screen, 1 = its last screen), all sizes at once.
// usage: node scripts/section-stills.mjs <url> <out dir> <css selector> <share,share,...> [sizes] [scale] [reduce]
import { chromium } from "playwright";
import fs from "node:fs";
import { launchSilent } from "../tests/silent-browser.mjs";

const [url, out, selector, shares = "0", sizes = "375x812,1440x900,2560x1440", scale = "1", reduce] = process.argv.slice(2);
if (!selector) { console.error("usage: node scripts/section-stills.mjs <url> <out dir> <selector> <shares> [sizes] [scale] [reduce]"); process.exit(1); }
fs.mkdirSync(out, { recursive: true });
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const name = selector.replace(/[^a-z0-9]/gi, "");

await Promise.all(sizes.split(",").map(async (size) => {
  const [width, height] = size.split("x").map(Number);
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: +scale, reducedMotion: reduce ? "reduce" : "no-preference" });
  page.on("pageerror", (e) => console.log(`${size}: ${e}`));
  await page.goto(url, { waitUntil: "load" });
  await page.waitForTimeout(1800);
  for (const p of shares.split(",")) {
    await page.evaluate(([s, at]) => {
      const el = document.querySelector(s);
      window.scrollTo(0, el.getBoundingClientRect().top + scrollY + at * Math.max(0, el.offsetHeight - innerHeight));
    }, [selector, +p]);
    await page.waitForTimeout(2000);
    await page.screenshot({ path: `${out}/${name}-${size}-${p}${reduce ? "-still" : ""}.png` });
  }
}));
await browser.close();
