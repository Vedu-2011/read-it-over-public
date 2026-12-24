import { expect } from "@playwright/test";
import { stubSpeech, test } from "./helpers";

/* What happens when something goes wrong or is done in an unusual order. */
test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
  await page.setViewportSize({ width: 1440, height: 900 });
});

test("each small link at the foot of the page lands on its own part of How", async ({ page }) => {
  for (const [name, id] of [["What it can’t do", "limits"], ["Chrome extension", "extension"]]) {
    await page.goto("/");
    await page.getByRole("contentinfo").getByRole("link", { name }).click();
    await expect(page).toHaveURL(new RegExp(`/how/#${id}$`));
    await expect(page.locator(`#${id}`)).toBeInViewport();
  }
});

test("a new page opens at its top, and Back returns to the same place", async ({ page }) => {
  await page.goto("/how/");
  await page.locator("#sources").evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 200));
  const before = await page.evaluate(() => window.scrollY);
  expect(before).toBeGreaterThan(2000);
  await page.locator(".site-head").getByRole("link", { name: "Fix a worksheet" }).evaluate((el: HTMLElement) => el.click()); // pressed from where the reader is
  await expect(page).toHaveURL(/\/fix\/$/);
  await page.waitForTimeout(1200);
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await page.goBack();
  await expect(page).toHaveURL(/\/how\/$/);
  await expect.poll(async () => Math.abs((await page.evaluate(() => window.scrollY)) - before)).toBeLessThan(50);
});

test("two PDFs dropped at once: it says so and stays on the page", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(800);
  await page.evaluate(() => {
    const dt = new DataTransfer();
    ["a.pdf", "b.pdf"].forEach((n) => dt.items.add(new File(["%PDF-1.4"], n, { type: "application/pdf" })));
    window.dispatchEvent(new DragEvent("drop", { dataTransfer: dt, bubbles: true, cancelable: true }));
  });
  await expect(page.locator(".note")).toHaveText("One worksheet at a time. Drop a single PDF.");
  await expect(page).toHaveURL(/\/$/);
});

test("a voice that never starts does not leave the button stuck on Stop", async ({ page }) => {
  await page.addInitScript(() => { window.speechSynthesis.speak = () => {}; });
  await page.goto("/");
  await page.waitForTimeout(1500);
  const button = page.getByTestId("hear-it");
  await button.click();
  await expect(button).toHaveText("Stop");
  await expect(button).toHaveText("Hear it", { timeout: 20_000 });
});
