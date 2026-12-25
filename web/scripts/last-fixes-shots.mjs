// Stills of what the last small fixes changed: Question 16 on home both ways, the finish card, and the phone's play bar
// above it (quiet and while it reads). All sizes at once. Usage: node scripts/last-fixes-shots.mjs <site url> <outdir>
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [site, out] = process.argv.slice(2);
if (!site || !out) {
  console.error("usage: node scripts/last-fixes-shots.mjs <site url> <outdir>");
  process.exit(1);
}
fs.mkdirSync(out, { recursive: true });
const SIZES = [[375, 812], [820, 1180], [1440, 900], [1920, 1080]];
const browser = await launchSilent(chromium, {}, { pace: "calm" });

async function size([width, height]) {
  const shot = (page, name) => page.screenshot({ path: path.join(out, `${name}-${width}.png`) });
  const page = await browser.newPage({ viewport: { width, height } });
  await page.goto(site);
  const button = page.getByTestId("show-fix");
  await button.evaluate((el) => el.closest("section").scrollIntoView({ block: "start", behavior: "instant" }));
  await page.waitForTimeout(700);
  await shot(page, "home-file");
  await button.click();
  await page.waitForTimeout(1600);
  await shot(page, "home-fixed");

  await page.goto(new URL("/fix/", site).href);
  await page.getByTestId("sample").click();
  await page.locator("[data-testid=download-pdf]:not([aria-disabled])").waitFor({ timeout: 60_000 });
  await page.waitForTimeout(1500);
  const play = page.getByTestId(width < 1024 ? "play-dock" : "play");
  if ((await play.getAttribute("aria-label")) === "Pause") await play.click(); // the voice would bring the page back to its line
  await page.waitForTimeout(400);
  const band = page.locator(".pl-band");
  await band.evaluate((el) => el.scrollIntoView({ block: "start", behavior: "instant" }));
  await page.waitForTimeout(500);
  await shot(page, "finish");
  if (width >= 1024) return;
  // the bar at rest: the finish headline is coming up under it
  await band.evaluate((el, h) => window.scrollBy({ top: el.getBoundingClientRect().top - h * 0.55, behavior: "instant" }), height);
  await page.waitForTimeout(400);
  await shot(page, "bar-above-finish");
  await play.click(); // the voice was near the end: let it finish, then start the page again
  await page.locator("[data-testid=play-dock]:not([aria-label=Pause])").waitFor({ timeout: 20_000 });
  await play.click();
  await page.waitForTimeout(500);
  await page.mouse.move(width / 2, height / 3);
  for (let k = 0; k < 12; k++) {
    await page.mouse.wheel(0, 200); // a person's scroll, so the page stays where they put it
    await page.waitForTimeout(60);
  }
  await page.waitForTimeout(300);
  await shot(page, "bar-while-reading");
}
await Promise.all(SIZES.map(size));
await browser.close();
