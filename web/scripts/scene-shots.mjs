// Screenshots one tall scene at given shares of its own scroll (0 = its top meets the screen top, 1 = its last screen).
// usage (from web/): node scripts/scene-shots.mjs <url> <out prefix> <w> <h> <css selector> <0,0.1,...> [js to run at each stop]
import { chromium } from "playwright";
import { launchSilent } from "../tests/silent-browser.mjs";
const [url, prefix, w = "1440", h = "900", sel = "main", list = "0,0.5,1", extra = ""] = process.argv.slice(2);
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: +w, height: +h } });
const errs = [];
page.on("pageerror", (e) => errs.push(String(e)));
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await page.goto(url, { waitUntil: "load" });
await page.waitForTimeout(2600);
for (const v of list.split(",")) {
  await page.evaluate(([s, p]) => {
    const el = document.querySelector(s);
    window.scrollTo(0, el.getBoundingClientRect().top + scrollY + p * Math.max(0, el.offsetHeight - innerHeight));
  }, [sel, +v]);
  await page.waitForTimeout(1150);
  if (extra) { await page.evaluate(extra); await page.waitForTimeout(600); }
  await page.screenshot({ path: `${prefix}-${v}.jpg`, type: "jpeg", quality: 80 });
}
console.log(JSON.stringify(errs.slice(0, 5)));
await browser.close();
