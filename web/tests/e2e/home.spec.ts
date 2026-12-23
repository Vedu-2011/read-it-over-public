import { expect } from "@playwright/test";
import { spoken, stubSpeech, tabTo, test } from "./helpers";

// What the computer's voice reads from the file today (the file's own text order), and what it says after the fix.
const HERO_BEFORE = "Which fraction is equivalent to ? 4 4";
const HERO_AFTER = "Which fraction is equivalent to four fourths?";
const FILE_SAYS = "Which fraction is equivalent to ? 4 4 A 2 1 B 2 2 C 4 1 D 4 2";
const FIXED_SAYS = "Which fraction is equivalent to four fourths? A, two over one. B, two halves. C, four over one. D, four halves.";

test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
});

test("nothing speaks until a button is pressed", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1500);
  expect(await spoken(page)).toEqual([]);
});

test("keyboard only: skip link, the fraction, both play buttons, a reel tile, then the way to /fix", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toHaveText("Skip to main content");

  await tabTo(page, "hear-fraction");
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page), { timeout: 10_000 }).toEqual([HERO_BEFORE, HERO_AFTER]);

  await tabTo(page, "hear-file");
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page)).toEqual([HERO_BEFORE, HERO_AFTER, FILE_SAYS]);

  await tabTo(page, "hear-fixed");
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page)).toEqual([HERO_BEFORE, HERO_AFTER, FILE_SAYS, FIXED_SAYS]);

  await tabTo(page, "reel-tile", 40);
  await page.keyboard.press("Enter");
  await expect.poll(async () => (await spoken(page)).length).toBe(5);

  await tabTo(page, "fix-cta", 40);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/fix\/$/);
});

test("fast tabbing through Question 16 reaches both play buttons and never leaves the focus off the screen", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.waitForTimeout(1500);
  await tabTo(page, "hear-file", 8);
  await tabTo(page, "hear-fixed", 1);
  await page.keyboard.press("Tab"); // show the fix
  await page.keyboard.press("Tab"); // the link in the next section, while the scene is still gliding
  await page.waitForTimeout(2500);
  await expect(page.locator(":focus")).toHaveText("How I counted");
  await expect(page.locator(":focus")).toBeInViewport();
});

test("on a phone the fraction still plays and Question 16 is one scene that can be heard", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByTestId("hear-fraction-narrow").click();
  await expect.poll(() => spoken(page), { timeout: 10_000 }).toEqual([HERO_BEFORE, HERO_AFTER]);
  await expect(page.locator(".qs-stack")).toBeHidden();
  await page.locator(".qs-compare").click();
  await page.locator(".qs-wide [data-testid=hear-fixed]").click({ timeout: 15_000 });
  await expect.poll(async () => (await spoken(page)).at(-1)).toBe(FIXED_SAYS);
});

test("one clean headline for screen readers, and the question is real MathML", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("h1")).toHaveCount(1);
  await expect(page.locator("h1")).toHaveText("Math you can hear.");
  expect(await page.locator("main math mfrac").count()).toBeGreaterThanOrEqual(5);
  await expect(page.locator("main")).not.toContainText("4? 4");
});

test("reduced motion: the page is finished and still, nothing pinned", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.locator(".qs-wide")).toBeHidden();
  await expect(page.locator(".qs-stack")).toBeVisible();
  await expect(page.locator(".pin-spacer")).toHaveCount(0);
});
