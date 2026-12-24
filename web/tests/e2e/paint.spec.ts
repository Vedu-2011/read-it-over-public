import { expect, type Page } from "@playwright/test";
import { stubSpeech, test } from "./helpers";
import { screenBytes, traceLayers } from "../paint-layers.mjs";

// Dropped tiles (docs/evidence/PAINT.md). On a 1512-wide 2x MacBook an older Question 16 scene kept the 8.5x drawing
// scale of a close-up: one layer held about 490 MB of tiles, Chrome ran out of tile memory and big blocks of the screen
// went missing. Today's scene has no close-up. This reads the compositor's own memory per layer (a cc trace), so it fails if
// any layer again holds more than about 4 screens of tiles.
const W = 1512;
const H = 860;
const DPR = 2;
const MAX_SCREENS = 4;
const REST_MS = 1200;

test.skip(({ browserName }) => browserName !== "chromium", "reads Chromium's own drawing memory");
test.use({ viewport: { width: W, height: H }, deviceScaleFactor: DPR });

test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
});

/** Wheel down or up like a trackpad until the page is at y. It waits for the page to settle before
 *  measuring what is left, so wheel steps never pile up and overshoot. */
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

/** Brings Question 16 to the top of the screen, the way a wheel does. */
async function toQuestion(page: Page) {
  await wheelTo(page, await page.evaluate(() => document.querySelector(".qs")!.getBoundingClientRect().top + scrollY));
}

/** Every one of the five sets of words in the fixed question ("four fourths" and A to D) is revealed: on screen and its
 *  row not clipped away. This reads the page, not the screen, so it cannot see a dropped tile; the tile check is the cc
 *  trace above and scripts/paint-probe.mjs + paint-diff.py. */
async function wordsShown(page: Page) {
  return page.evaluate(() => {
    const inView = (r: DOMRect) => r.width > 4 && r.height > 4 && r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight;
    return [...document.querySelectorAll<HTMLElement>(".qp-fixed .is-fixed")].map((el) => {
      const cs = getComputedStyle(el);
      // the reveal clips each row from the right; shown = the right inset is back to nothing
      const cut = getComputedStyle(el.closest(".qp-band")!).clipPath;
      const clipped = !/^(none|inset\(0(px|%)?( 0(px|%)?)*\))$/.test(cut);
      return { words: el.textContent?.trim(), shown: inView(el.getBoundingClientRect()) && !clipped && Number(cs.opacity) > 0.9 && cs.visibility === "visible" };
    });
  });
}

test("no layer holds more than about 4 screens of tiles as Question 16 turns into its fixed text", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(800);
  const cdp = await page.context().newCDPSession(page);
  await toQuestion(page);
  await page.getByTestId("show-fix").click();
  await expect(page.locator(".qs")).toHaveAttribute("data-part", "fixed");
  await page.waitForTimeout(REST_MS);

  const nudge = async () => {
    for (let i = 0; i < 6; i++) {
      await page.mouse.move(W * 0.62 + (i % 2), H * 0.55);
      await page.waitForTimeout(60);
    }
  };
  const layers = await traceLayers(cdp, nudge);
  // the page is one flat sheet and Chrome keeps no tiles for plain paper, so the trace is trusted once it holds the tiles with words on them
  expect(Math.max(0, ...layers.map((l) => l.bytes)), "the cc trace did not see the page").toBeGreaterThan(2 ** 20);
  const limit = MAX_SCREENS * screenBytes(W, H, DPR);
  const tooBig = layers.filter((l) => l.bytes > limit).map((l) => `layer ${l.id} ${l.w}x${l.h} drawn at ${l.scale.toFixed(2)}x holds ${(l.bytes / 2 ** 20).toFixed(0)} MB`);
  expect(tooBig, `limit ${(limit / 2 ** 20).toFixed(0)} MB per layer`).toEqual([]);

  const words = await wordsShown(page);
  expect(words.map((w) => w.words)).toEqual(["four fourths", "two over one", "two halves", "four over one", "four halves"]);
  expect(words.filter((w) => !w.shown), "words missing at rest").toEqual([]);
});

test("all five sets of words are revealed at rest after a fast scroll up and down and a freeze and wake", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(800);
  await toQuestion(page);
  await page.getByTestId("show-fix").click();
  await wheelTo(page, 0, 600);
  await wheelTo(page, await page.evaluate(() => document.documentElement.scrollHeight - innerHeight), 600);
  await toQuestion(page);
  // what Chrome does to a background tab; headless Chromium cannot really hide a page
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Page.setWebLifecycleState", { state: "frozen" });
  await page.waitForTimeout(400);
  await cdp.send("Page.setWebLifecycleState", { state: "active" });
  await page.waitForTimeout(REST_MS);
  await expect(page.locator(".qs")).toHaveAttribute("data-part", "fixed");
  await expect.poll(async () => (await wordsShown(page)).filter((w) => !w.shown).map((w) => w.words), { timeout: 5_000 }).toEqual([]);
});
