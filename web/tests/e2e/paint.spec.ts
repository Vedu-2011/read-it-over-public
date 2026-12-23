import { expect, type Page } from "@playwright/test";
import { stubSpeech, test } from "./helpers";
import { screenBytes, traceLayers } from "../paint-layers.mjs";

// Dropped tiles (docs/evidence/PAINT.md). On a 1512-wide 2x MacBook the Question 16 sheet kept the 8.5x drawing scale
// of its close-up after the camera pulled back: one layer held about 490 MB of tiles, Chrome ran out of tile memory and
// big blocks of the screen went missing. This reads the compositor's own memory per layer (a cc trace), so it fails if
// any layer again holds more than about 4 screens of tiles.
const W = 1512;
const H = 860;
const DPR = 2;
const MAX_SCREENS = 4;
const REST_MS = 1200;

test.use({ viewport: { width: W, height: H }, deviceScaleFactor: DPR });

test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
});

/** Wheel down or up like a trackpad until the page is at y. */
async function wheelTo(page: Page, y: number, step = 140) {
  for (let i = 0; i < 400; i++) {
    const left = y - (await page.evaluate(() => window.scrollY));
    if (Math.abs(left) < 3) return;
    await page.mouse.wheel(0, Math.sign(left) * Math.min(Math.abs(left), step));
    await page.waitForTimeout(16);
  }
}

/** Page y of a point in the Question 16 film, 0 = start, 1 = end. */
async function filmY(page: Page, at: number) {
  return page.evaluate((p) => {
    const qs = document.querySelector<HTMLElement>(".qs")!;
    return qs.getBoundingClientRect().top + scrollY + p * (qs.offsetHeight - innerHeight);
  }, at);
}

/** Every one of the five sets of words in the fixed question ("four fourths" and A to D) is on screen and not clipped away. */
async function wordsShown(page: Page) {
  return page.evaluate(() => {
    const els = [document.querySelector(".qs-wide .qs-big"), ...document.querySelectorAll(".qs-wide .qs-tag")] as HTMLElement[];
    return els.map((el) => {
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      const onScreen = r.width > 4 && r.height > 4 && r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight;
      // the reveal clips the words from the right; shown = the right inset is no longer 100%
      const clipped = /inset\([^)]*\b100%/.test(cs.clipPath);
      return { words: el.textContent?.trim(), shown: onScreen && !clipped && Number(cs.opacity) > 0.9 && cs.visibility === "visible" };
    });
  });
}

test("no layer holds more than about 4 screens of tiles after the Question 16 close-up pulls back", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(800);
  const cdp = await page.context().newCDPSession(page);
  // down through the file, the close-up on one choice and the pull-back, resting like a reader at each part
  for (const at of [0.3, 0.73, 0.86, 0.975]) {
    await wheelTo(page, await filmY(page, at));
    await page.waitForTimeout(REST_MS);
  }
  await expect(page.locator(".qs-wide")).toHaveAttribute("data-part", "fixed");

  const nudge = async () => {
    for (let i = 0; i < 6; i++) {
      await page.mouse.move(W * 0.62 + (i % 2), H * 0.55);
      await page.waitForTimeout(60);
    }
  };
  const layers = await traceLayers(cdp, nudge);
  expect(layers.length, "the cc trace returned no layers").toBeGreaterThan(0);
  const limit = MAX_SCREENS * screenBytes(W, H, DPR);
  const tooBig = layers.filter((l) => l.bytes > limit).map((l) => `layer ${l.id} ${l.w}x${l.h} drawn at ${l.scale.toFixed(2)}x holds ${(l.bytes / 2 ** 20).toFixed(0)} MB`);
  expect(tooBig, `limit ${(limit / 2 ** 20).toFixed(0)} MB per layer`).toEqual([]);

  const words = await wordsShown(page);
  expect(words.map((w) => w.words)).toEqual(["fourfourths", "two over one", "two halves", "four over one", "four halves"]);
  expect(words.filter((w) => !w.shown), "words missing at rest").toEqual([]);
});

test("all five sets of words are back at rest after a fast scroll up and down and the tab is hidden and shown", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(800);
  await wheelTo(page, await filmY(page, 0.975), 600);
  await wheelTo(page, await filmY(page, 0.5), 600);
  await wheelTo(page, await filmY(page, 0.975), 600);
  await page.evaluate(() => {
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "hidden" });
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await page.waitForTimeout(400);
  await page.evaluate(() => {
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "visible" });
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await page.waitForTimeout(REST_MS);
  await expect(page.locator(".qs-wide")).toHaveAttribute("data-part", "fixed");
  await expect.poll(async () => (await wordsShown(page)).filter((w) => !w.shown).map((w) => w.words), { timeout: 5_000 }).toEqual([]);
});
