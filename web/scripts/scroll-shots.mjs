// Screenshots the home page at a list of scroll positions (in viewport heights) to check pinned scenes.
// usage (from web/): node scripts/scroll-shots.mjs <url> <out prefix> <w> <h> <vh,vh,...>
import { chromium } from "playwright";
import { launchSilent } from "../tests/silent-browser.mjs";
const [url, prefix, w = "1440", h = "900", list = "0,1,2"] = process.argv.slice(2);
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: +w, height: +h } });
const errs = [];
page.on("pageerror", (e) => errs.push(String(e)));
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await page.goto(url, { waitUntil: "load" });
await page.waitForTimeout(3500);
for (const v of list.split(",")) {
  await page.evaluate((y) => window.scrollTo(0, y), Math.round(+v * +h));
  await page.waitForTimeout(1600);
  await page.screenshot({ path: `${prefix}-${v}.png` });
}
console.log("height", await page.evaluate(() => document.documentElement.scrollHeight / innerHeight), JSON.stringify(errs.slice(0, 5)));
await browser.close();
