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

/** Wheel down or up like a trackpad until the page is at y. Smooth scrolling lags, so it waits for the page to settle
 *  before measuring what is left (otherwise wheel steps pile up and overshoot). */
async function wheelTo(page: Page, y: number, step = 140) {
  for (let i = 0; i < 60; i++) {
    const left = y - (await page.evaluate(() => window.scrollY));
    if (Math.abs(left) < 3) return;
    for (let sent = 0; sent < Math.abs(left); sent += step) {
      await page.mouse.wheel(0, Math.sign(left) * Math.min(Math.abs(left) - sent, step));
      await page.waitForTimeout(16);
    }
    await page.waitForFunction(() => new Promise((r) => { const a = scrollY; setTimeout(() => r(Math.abs(scrollY - a) < 1), 120); }), null, { polling: 150 });
  }
  throw new Error(`could not scroll to ${Math.round(y)}`);
}

/** Page y of a point in the Question 16 film, 0 = start, 1 = end. */
async function filmY(page: Page, at: number) {
  return page.evaluate((p) => {
    const qs = document.querySelector<HTMLElement>(".qs")!;
    return qs.getBoundingClientRect().top + scrollY + p * (qs.offsetHeight - innerHeight);
  }, at);
}

/** Every one of the five sets of words in the fixed question ("four fourths" and A to D) is revealed: on screen, not
 *  clipped away, and (for "four fourths") slid up into its window. This reads the page, not the screen, so it cannot
 *  see a dropped tile; the tile check is the cc trace above and scripts/paint-probe.mjs + paint-diff.py. */
async function wordsShown(page: Page) {
  return page.evaluate(() => {
    const inView = (r: DOMRect) => r.width > 4 && r.height > 4 && r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight;
    const big = document.querySelector<HTMLElement>(".qs-wide .qs-big")!;
    const bigShown = [...big.querySelectorAll<HTMLElement>(".qs-clip")].every((clip) => {
      const win = clip.getBoundingClientRect();
      const r = clip.firstElementChild!.getBoundingClientRect();
      return inView(r) && r.top >= win.top - 2 && r.bottom <= win.bottom + 2;
    });
    const tags = [...document.querySelectorAll<HTMLElement>(".qs-wide .qs-tag")].map((el) => {
      const cs = getComputedStyle(el);
      // the reveal clips the words from the right; shown = the right inset is no longer 100%
      const clipped = /inset\([^)]*\b100%/.test(cs.clipPath);
      return { words: el.textContent?.trim(), shown: inView(el.getBoundingClientRect()) && !clipped && Number(cs.opacity) > 0.9 && cs.visibility === "visible" };
    });
    return [{ words: big.textContent?.trim(), shown: bigShown && getComputedStyle(big).opacity === "1" }, ...tags];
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
  expect(layers.length, "the cc trace returned too few layers to trust").toBeGreaterThan(3);
  const limit = MAX_SCREENS * screenBytes(W, H, DPR);
  const tooBig = layers.filter((l) => l.bytes > limit).map((l) => `layer ${l.id} ${l.w}x${l.h} drawn at ${l.scale.toFixed(2)}x holds ${(l.bytes / 2 ** 20).toFixed(0)} MB`);
  expect(tooBig, `limit ${(limit / 2 ** 20).toFixed(0)} MB per layer`).toEqual([]);

  const words = await wordsShown(page);
  expect(words.map((w) => w.words)).toEqual(["fourfourths", "two over one", "two halves", "four over one", "four halves"]);
  expect(words.filter((w) => !w.shown), "words missing at rest").toEqual([]);
});

test("all five sets of words are revealed at rest after a fast scroll up and down and a freeze and wake", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(800);
  await wheelTo(page, await filmY(page, 0.975), 600);
  await wheelTo(page, await filmY(page, 0.5), 600);
  await wheelTo(page, await filmY(page, 0.975), 600);
  // what Chrome does to a background tab; headless Chromium cannot really hide a page
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Page.setWebLifecycleState", { state: "frozen" });
  await page.waitForTimeout(400);
  await cdp.send("Page.setWebLifecycleState", { state: "active" });
  await page.waitForTimeout(REST_MS);
  await expect(page.locator(".qs-wide")).toHaveAttribute("data-part", "fixed");
  await expect.poll(async () => (await wordsShown(page)).filter((w) => !w.shown).map((w) => w.words), { timeout: 5_000 }).toEqual([]);
});
