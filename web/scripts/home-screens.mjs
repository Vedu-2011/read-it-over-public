// The three home screens as stills, and Question 16 again after "Show the fix".
// usage: node scripts/home-screens.mjs <site url> <outdir> [sizes]
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [base, out, sizes = "375x812,1440x900,2560x1440"] = process.argv.slice(2);
if (!out) { console.error("usage: node scripts/home-screens.mjs <site url> <outdir> [sizes]"); process.exit(1); }
fs.mkdirSync(out, { recursive: true });
const FIX_MS = 1200;
const browser = await launchSilent(chromium);
for (const size of sizes.split(",")) {
  const [width, height] = size.split("x").map(Number);
  const page = await browser.newPage({ viewport: { width, height }, hasTouch: width < 600, isMobile: width < 600 });
  page.on("pageerror", (e) => console.log(size, String(e)));
  await page.goto(base, { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);
  const shot = (name) => page.screenshot({ path: path.join(out, `${size}-${name}.png`) });
  await shot("a-first");
  await page.locator(".qs").evaluate((el) => el.scrollIntoView());
  await shot("b-question");
  await page.getByTestId("show-fix").click();
  await page.mouse.move(2, 2);
  await page.waitForTimeout(FIX_MS);
  await shot("c-question-fixed");
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await shot("d-your-own");
  console.log(size, await page.evaluate(() => [...document.querySelectorAll(".home > section")].map((s) => `${s.className} ${Math.round(s.getBoundingClientRect().height)}`).join(", ") + `, foot ${document.querySelector(".site-foot").getBoundingClientRect().height}, sideways ${document.documentElement.scrollWidth - document.documentElement.clientWidth}`));
  await page.close();
}
await browser.close();
