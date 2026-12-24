// The Fix page as stills: start, the sample being read (fixed, then today), one "Can't tell", the finish card and the add panel.
// usage: node scripts/fix-screens.mjs <site url> <outdir> [sizes]
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [base, out, sizes = "375x812,1440x900,2560x1440"] = process.argv.slice(2);
if (!out) { console.error("usage: node scripts/fix-screens.mjs <site url> <outdir> [sizes]"); process.exit(1); }
fs.mkdirSync(out, { recursive: true });
const MADE_UP = path.join(import.meta.dirname, "../tests/fixtures/missed.pdf");
const browser = await launchSilent(chromium, {}, { pace: "calm" });

async function shootSize(size) {
  const [width, height] = size.split("x").map(Number);
  const small = width < 1024;
  const open = async () => {
    const page = await browser.newPage({ viewport: { width, height }, hasTouch: small, isMobile: small });
    page.on("pageerror", (e) => console.log(size, String(e)));
    await page.goto(new URL("/fix/", base).href, { waitUntil: "load" });
    await page.evaluate(() => document.fonts.ready);
    return page;
  };
  // a still taken while the page is on its way somewhere shows half-drawn parts
  const settled = async (page) => {
    for (let y = -1, same = 0; same < 4; await page.waitForTimeout(100)) {
      const now = await page.evaluate(() => window.scrollY);
      same = now === y ? same + 1 : 0;
      y = now;
    }
  };
  const shot = async (page, name) => {
    await settled(page);
    await page.screenshot({ path: path.join(out, `${size}-${name}.png`) });
  };
  const top = async (page, sel) => {
    await page.evaluate((s) => document.querySelector(s).scrollIntoView({ block: "start", behavior: "instant" }), sel);
    await page.waitForTimeout(300);
  };
  const ready = (page) => page.waitForFunction(() => { const b = document.querySelector('[data-testid="download-pdf"]'); return b && b.ariaDisabled !== "true" && !b.disabled; }, null, { timeout: 90_000 });

  let page = await open();
  await shot(page, "1-start");
  await page.getByTestId("sample").click();
  await page.locator('.pl-math-box[data-now]').first().waitFor({ timeout: 60_000 });
  await page.waitForTimeout(1200);
  await shot(page, "2-sample-running");
  await page.getByTestId(small ? "mode-today-dock" : "mode-today-side").click();
  await page.waitForTimeout(2500);
  await shot(page, "3-sample-today");
  await ready(page);
  const play = page.getByTestId(small ? "play-dock" : "play");
  if (/^Pause/.test((await play.getAttribute("aria-label")) ?? "")) await play.click();
  await top(page, ".pl-finish");
  await shot(page, "5-finish");
  await page.close();

  page = await open();
  await page.getByTestId("file-input").setInputFiles(MADE_UP);
  await page.getByTestId("page-counter").first().filter({ hasText: "Read 2 of 2" }).waitFor({ state: "attached", timeout: 90_000 });
  await page.waitForTimeout(800);
  await shot(page, "0-own-file-open");
  await top(page, ".pl-need");
  await page.evaluate(() => window.scrollBy({ top: -110, behavior: "instant" }));
  await shot(page, "4-cant-tell");
  await top(page, ".pl-page");
  await page.evaluate(() => window.scrollBy({ top: -90, behavior: "instant" }));
  await page.locator('[data-testid^="add-open"]:visible').first().click();
  await page.waitForTimeout(700);
  await shot(page, "6-add-panel");
  console.log(size, "sideways", await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth));
  await page.close();
}
await Promise.all(sizes.split(",").map(shootSize));
await browser.close();
