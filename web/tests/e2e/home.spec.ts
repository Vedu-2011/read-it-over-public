import { expect, test } from "@playwright/test";
import { spoken, stubSpeech, tabTo } from "./helpers";

const TODAY = "Which fraction is equivalent to A B C D 2 1 2 2 4 1 4 2 4? 4";
const FIXED = "Which fraction is equivalent to four over four? A, two over one. B, two over two. C, four over one. D, four over two.";

test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
});

test("nothing speaks until a button is pressed", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1500);
  expect(await spoken(page)).toEqual([]);
});

test("keyboard only: skip link first, then both voices say the right words", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toHaveText("Skip to main content");

  await tabTo(page, "hear-today");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("transcript-today").locator(".word-now-today")).toHaveCount(1);
  await expect.poll(() => spoken(page)).toEqual([TODAY]);
  await expect(page.getByTestId("hear-today")).toHaveText(/Hear it today/, { timeout: 10_000 });

  await tabTo(page, "hear-fixed");
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page)).toEqual([TODAY, FIXED]);
  await expect(page.getByTestId("snap")).toHaveAttribute("data-state", "stacked", { timeout: 10_000 });

  await expect(page.getByTestId("transcript-today")).toContainText("4? 4");
  await expect(page.getByTestId("transcript-fixed")).toContainText("four over four");

  await tabTo(page, "fix-cta");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/fix\/$/);
});

test("the question is real MathML a screen reader can read", async ({ page }) => {
  await page.goto("/");
  const fracs = page.locator("main math mfrac");
  expect(await fracs.count()).toBeGreaterThanOrEqual(5);
});
