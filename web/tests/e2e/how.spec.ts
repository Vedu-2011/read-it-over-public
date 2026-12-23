import { expect } from "@playwright/test";
import { test } from "./helpers";

test("/how first screen is the headline only", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/how/");
  await expect(page.locator("h1")).toHaveText("How one line of math gets read.");
  const storyTop = await page.locator("#story").evaluate((el) => el.getBoundingClientRect().top);
  expect(storyTop).toBeGreaterThanOrEqual(900);
});

test("the story stage follows the steps as they scroll past", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/how/");
  for (const beat of [0, 1, 2, 3, 4]) {
    await page.locator(`[data-beat="${beat}"]`).evaluate((el) => {
      const r = el.getBoundingClientRect();
      window.scrollTo(0, window.scrollY + r.top - window.innerHeight * 0.5);
    });
    await expect(page.locator(`.story-stage.beat-${beat}`)).toHaveCount(1);
    if (beat === 3) await expect(page.locator(".story-why li")).toHaveCount(2);
  }
  await expect(page.locator(".story-tag")).toContainText("y equals minus nine fifths x minus five");
});

test("the plain Claude part says practice, shows Claude ahead, and leaves the final number empty", async ({ page }) => {
  await page.goto("/how/");
  const part = page.getByTestId("vs-claude");
  await expect(part).toContainText("practice pages");
  await expect(part).toContainText("106 of 108");
  await expect(part).toContainText("90 of 108");
  await expect(part.getByRole("heading", { level: 2 })).toHaveText("Claude finds more math from a picture. This app puts the words into the file.");
  // the counts on New York's five tests are the ones docs/evidence/PLAIN-AI.md gives (checked against plain-ai.json in the unit tests)
  await part.locator("summary, button").first().click();
  await expect(part).toContainText("157 of 158");
  await expect(part).toContainText("111 of 158");
  const slot = page.getByTestId("final-slot");
  await expect(slot).toBeVisible();
  expect(await slot.textContent()).not.toMatch(/\d/);
});

test("New York's missing letters: count, before and after, source", async ({ page }) => {
  await page.goto("/how/");
  const part = page.getByTestId("missing-letters");
  await expect(part).toContainText("127 math letters on 24 pages (122 algebra letters like x and y, plus 5 π signs)");
  await expect(part.locator(".is-before dd")).toHaveText("What is the value of the expression when and ? 5 + 3 = 7 = 4");
  await expect(part.locator(".is-after dd")).toContainText("5b + c3 when b = 7 and c = 4");
  await expect(part).toContainText("2023 Grade 6 Mathematics Test");
});
