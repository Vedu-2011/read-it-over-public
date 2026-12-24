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
  await expect(part).toContainText("158 of 159");
  await expect(part).toContainText("114 of 159");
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

for (const [width, height] of [[375, 812], [1440, 900]]) {
  test(`More detail never covers the picture it explains (${width}x${height})`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/how/");
    for (const i of [1, 2, 3, 4]) {
      const step = page.locator(".story-step").nth(i);
      await step.evaluate((li) => window.scrollTo(0, li.getBoundingClientRect().top + scrollY - innerHeight * 0.1));
      await expect(step).toHaveClass(/is-on/);
      await step.locator("summary").click();
      // the marks (or the line under them) end above the words, once everything has stopped moving
      await expect.poll(() => step.evaluate((li) => {
        const low = [...document.querySelectorAll(".story-foot, .story-stage .ss-word path, .story-stage path.ss-m")]
          .filter((n) => getComputedStyle(n).visibility !== "hidden").map((n) => n.getBoundingClientRect()).filter((r) => r.height > 0);
        return Math.max(...low.map((r) => r.bottom)) - li.querySelector(".story-text")!.getBoundingClientRect().top;
      }), { timeout: 10_000 }).toBeLessThanOrEqual(1);
    }
  });
}

for (const [width, height] of [[1024, 768], [1440, 900], [1920, 1080], [2560, 1440]]) {
  test(`the tablet stands beside "Your PDF is never uploaded", never on it, and shows all of Question 16 (${width}x${height})`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/how/");
    const tab = page.locator("#private .tab");
    await tab.scrollIntoViewIfNeeded();
    // the letters themselves, not the empty box around them
    const words = await page.locator("#private .how-h2").evaluate((h) => { const r = document.createRange(); r.selectNodeContents(h); return Math.max(...[...r.getClientRects()].map((c) => c.right)); });
    expect(words).toBeLessThanOrEqual((await tab.boundingBox())!.x + 4); // the tablet is turned, so its box is a little wider than it looks
    const glass = (await page.locator("#private .tab-in").boundingBox())!;
    const spans = await page.locator("#private .fs span").all();
    expect(spans).toHaveLength(5);
    for (const s of spans) {
      const b = (await s.boundingBox())!;
      expect(b.x).toBeGreaterThan(glass.x);
      expect(b.y).toBeGreaterThan(glass.y);
      expect(b.x + b.width).toBeLessThan(glass.x + glass.width);
      expect(b.y + b.height).toBeLessThan(glass.y + glass.height);
    }
  });
}
