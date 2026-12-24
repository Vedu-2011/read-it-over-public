// Still pictures of the moments a judge stops on, with a real worksheet: where the page lands when reading ends, the card
// that needs a person, and the finish. Silent. Usage: BASE_URL=... node tests/real/moments.mjs OUT_DIR WIDTH HEIGHT file.pdf "the words"
import { chromium } from "@playwright/test";
import path from "node:path";
import { launchSilent } from "../silent-browser.mjs";

const [out, width, height, file, words] = process.argv.slice(2);
const base = process.env.BASE_URL || "http://localhost:3122";
const phone = Number(width) < 700;
const browser = await launchSilent(chromium);
const page = await (await browser.newContext({ viewport: { width: Number(width), height: Number(height) }, hasTouch: phone, isMobile: phone, deviceScaleFactor: phone ? 2 : 1 })).newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
const shot = (name) => page.screenshot({ path: path.join(out, `${name}-${width}.jpg`), type: "jpeg", quality: 82 });
const press = (id) => (phone ? page.getByTestId(id).first().tap() : page.getByTestId(id).first().click());

await page.goto(`${base}/fix/`);
await page.getByTestId("file-input").setInputFiles(file);
await page.waitForFunction(() => /^Read \d+ of/.test(document.querySelector('[data-testid="page-counter"]')?.textContent || ""), null, { timeout: 120_000 });
await page.waitForTimeout(2500);
await shot("1-landed");
if (await page.getByTestId("open-map").isVisible().catch(() => false)) {
  await page.getByTestId("open-map").tap();
  await page.waitForTimeout(300);
  await shot("1-map");
  await page.keyboard.press("Escape");
}
const card = page.getByTestId("need").first();
if (await card.count()) {
  await press("jump-needs");
  await page.waitForTimeout(1800);
  await shot("2-card");
  await page.getByTestId("type-answer").first().fill(words);
  await shot("3-typed");
  await press("done-typed");
  await page.waitForTimeout(900);
  await shot("4-answered");
}
await page.waitForFunction(() => document.querySelector('[data-testid="download-pdf"]:not([aria-disabled])') !== null, null, { timeout: 90_000 });
await page.locator("#pl-finish-title").evaluate((el) => window.scrollTo(0, window.scrollY + el.getBoundingClientRect().top - 130));
await page.waitForTimeout(1500);
await shot("5-finish");
await page.getByTestId("style-teacher").scrollIntoViewIfNeeded();
await page.waitForTimeout(900);
await shot("6-setting");
console.log(width, "sideways scroll:", await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), "errors:", errors);
await browser.close();
