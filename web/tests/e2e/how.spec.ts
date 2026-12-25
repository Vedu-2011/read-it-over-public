import fs from "node:fs";
import path from "node:path";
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

test("the final test: three sets, the bad one as plain as the others, and never 97% without the three real scores", async ({ page }) => {
  await page.goto("/how/");
  const part = page.locator("#first-look");
  await expect(part.getByRole("columnheader")).toHaveText(["Found", "Read right"]);
  await expect(part.getByRole("row", { name: /Massachusetts 2025/ })).toHaveText(/328 pieces, 7 files\s*78%\s*255 of 328\s*68%\s*223 of 328/);
  await expect(part.getByRole("row", { name: /New York and Oklahoma/ })).toHaveText(/72 pieces, 12 files\s*On the New York tests alone it read 2 of 21 right\. It is the same series as the demo page\.\s*7%\s*5 of 72\s*6%\s*4 of 72/);
  await expect(part.getByRole("row", { name: /Real worksheets/ })).toHaveText(/208 pieces, 12 files\s*71%\s*147 of 208\s*41%\s*86 of 208/);
  await expect(page.getByTestId("final-answered")).toHaveText(/When it gave an answer, 97% were right \(313 of 323\)\..* 68%, 6% and 41% above\./);
  await expect(part.getByText("The middle row is a bad result.")).toBeVisible();
  await expect(part).toContainText("At least 42 of its 72 pieces have no letters or numbers stored");
  await expect(part).toContainText("The rest do, and it still missed most of them.");
  // on a phone the table stays inside its column
  for (const width of [320, 360, 375]) {
    await page.setViewportSize({ width, height: 800 });
    const over = await page.getByTestId("final-test").evaluate((t) => t.getBoundingClientRect().right - t.parentElement!.getBoundingClientRect().right);
    expect(over, `${width}px`).toBeLessThanOrEqual(0.5);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${width}px`).toBeLessThanOrEqual(0);
  }
  // practice and the first looks wait behind the fold out
  const practice = part.getByText("it reads 157 of 201 right");
  await expect(practice).toBeHidden();
  await part.locator("summary").click();
  await expect(practice).toBeVisible();
  await expect(part).toContainText("72 of the 208 were corrected before any run");
  await expect(page.locator("main")).not.toContainText(/has not run|haven’t looked/);
});

test("the limits say that a program may not pass the words on, with the three counts from the evidence", async ({ page }) => {
  await page.goto("/how/");
  await expect(page.locator("#limits li").filter({ hasText: "No screen reader tried yet." })).toHaveText(
    "No screen reader tried yet. The sound on this site is your browser’s own computer voice. The words are in the fixed PDF, but whether a student gets them depends on the program that opens it. " +
      "In my check, Google’s test build of Chrome passed on none of 41 pieces of math, Apple’s PDFKit 30 and Firefox’s page 11.",
  );
  // the same counts as the evidence: words written, one piece, Chrome, Chrome with its switch, Firefox, PDFKit
  const evidence = fs.readFileSync(path.resolve(__dirname, "../../../docs/evidence/WHAT-THE-BROWSER-HANDS-OVER.md"), "utf8");
  expect(evidence).toContain("| **All 41** | **41** | **30** | **0** | **36** | **11** | **30** |");
});

test("the plain Claude part says practice, and shows Claude ahead", async ({ page }) => {
  await page.goto("/how/");
  const part = page.getByTestId("vs-claude");
  await expect(part).toContainText("practice pages");
  await expect(part).toContainText("106 of 108");
  await expect(part).toContainText("90 of 108");
  await expect(part.getByRole("heading", { level: 2 })).toHaveText("Claude finds more math from a picture. This app puts the words into the file.");
  // the counts on New York's five tests are the ones docs/evidence/PLAIN-AI.md gives (checked against plain-ai.json in the unit tests)
  await part.locator("summary, button").first().click();
  await expect(part.getByText("158 of 168")).toBeVisible();
  await expect(part).toContainText("114 of 168");
});

test("New York's missing letters: count, before and after, source", async ({ page }) => {
  await page.goto("/how/");
  const part = page.getByTestId("missing-letters");
  await expect(part).toContainText("127 math letters on 24 pages (122 algebra letters like x and y, plus 5 π signs)");
  await expect(part.locator(".is-before dd")).toHaveText("What is the value of the expression when and ? 5 + 3 = 7 = 4");
  await expect(part.locator(".is-after dd")).toContainText("5b + c3 when b = 7 and c = 4");
  await expect(part).toContainText("2023 Grade 6 Mathematics Test");
});
