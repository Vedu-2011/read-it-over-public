import { expect } from "@playwright/test";
import { test } from "./helpers";

/* Addresses other pages, the write-up and the extension point at. */
const ANCHORS = ["story", "private", "reader", "checker", "first-look", "results", "limits", "cant", "experts", "experts-h", "say", "claude", "notes", "survey", "counted", "letters", "extension", "sources"];

test("/how opens with the short answer, and says the PDF is never uploaded", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/how/");
  await expect(page.locator("h1")).toHaveText("How it works");
  await expect(page.locator(".how-top")).toContainText("writes it into the same PDF as words");
  await expect(page.locator("#private")).toBeInViewport({ ratio: 1 });
  await expect(page.locator("#private")).toContainText("Your PDF is never uploaded.");
});

test("every old address on /how still lands on something you can see", async ({ page }) => {
  await page.goto("/how/");
  for (const id of ANCHORS) await expect(page.locator(`[id="${id}"]`), id).toBeVisible();
  for (const id of ["limits", "extension", "counted", "survey", "first-look", "sources"]) {
    await page.goto("about:blank");
    await page.goto(`/how/#${id}`);
    await expect(page.locator(`[id="${id}"]`), id).toBeInViewport();
  }
});

test("four steps, one still picture each, with words for every picture", async ({ page }) => {
  await page.goto("/how/");
  const steps = page.locator(".step");
  await expect(steps).toHaveCount(4);
  await expect(steps.locator(".step-pic")).toHaveCount(4);
  await expect(page.locator("#story").getByRole("img")).toHaveCount(4);
  await expect(page.getByRole("img", { name: /The 9 and the 5 of the fraction come last/ })).toBeVisible();
  // the words are the ones really written into the file, and the swapped line is refused
  await expect(steps.nth(3)).toContainText("y equals minus nine fifths x minus five");
  await expect(steps.nth(3)).toContainText("Can’t tell");
  await expect(page.locator("#story")).toContainText("2023 Grade 8 Mathematics Test, released questions, page 12, Question 20, choice A");
});

test("nothing on /how moves or waits for scrolling, and no fold out hides another", async ({ page }) => {
  await page.goto("/how/");
  expect(await page.evaluate(() => document.getAnimations().length)).toBe(0);
  await expect(page.locator("canvas, video")).toHaveCount(0);
  await expect(page.locator("details details")).toHaveCount(0);
  const place = () => page.locator(".how h1, .how h2, .step").evaluateAll((els) => els.map((e) => `${Math.round(e.getBoundingClientRect().top + scrollY)} ${getComputedStyle(e).opacity} ${getComputedStyle(e).position}`));
  const before = await place();
  await page.mouse.wheel(0, 2500);
  await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(1000);
  expect(await place()).toEqual(before);
  expect(before.every((p) => p.endsWith("1 static"))).toBe(true);
});

test("the numbers table puts practice next to brand new worksheets, and says which one to go by", async ({ page }) => {
  await page.goto("/how/");
  const part = page.locator("#first-look");
  await expect(part.getByRole("columnheader")).toHaveText([/Practice\s*17 files/, /Brand new\s*12 files/]);
  await expect(part.getByRole("row", { name: /Found/ })).toContainText("166 of 201");
  await expect(part.getByRole("row", { name: /Found/ })).toContainText("154 of 293");
  await expect(part.getByRole("row", { name: /Read right/ })).toContainText("110 of 293");
  await expect(part).toContainText("Go by the brand new column.");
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
  await expect(part.getByText("158 of 159")).toBeVisible();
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
