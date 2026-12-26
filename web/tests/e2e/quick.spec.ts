import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { stubSpeech, tabTo, test } from "./helpers";

// Going through my guesses one at a time. The pieces in mixed.pdf are real; that I can't tell any of them is forced.
const MIXED = path.resolve(__dirname, "../fixtures/mixed.pdf");
const TOO_SOON_MS = 300; // the same as Quick.tsx

async function cantTellAny(page: Page, change = "") {
  await stubSpeech(page);
  await page.route("**/engine-worker.js", async (route) => {
    const res = await route.fetch();
    const code = await res.text();
    const find = "return { ...JSON.parse(out), page: msg.page, engineSha };";
    expect(code).toContain(find);
    await route.fulfill({ response: res, body: code.replace(find, `const was = JSON.parse(out); return { ...was, readings: was.readings.map((r, i) => ({ ...r, status: 'cant_tell' ${change} })), page: msg.page, engineSha };`) });
  });
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(MIXED);
  await expect(page.getByTestId("finish-needs")).toBeVisible({ timeout: 90_000 });
}
const at = (page: Page, n: number) => expect(page.getByTestId("quick-at")).toHaveText(new RegExp(`^Guess ${n} of `));
/** The picture is up, and long enough for a press to count. */
async function ready(page: Page) {
  await expect(page.getByTestId("quick-right")).not.toHaveAttribute("aria-disabled", "true");
  await page.waitForTimeout(TOO_SOON_MS + 50);
}
const doneSoFar = (page: Page) => page.locator("#pl-needs-title").innerText();

for (const width of [375, 1440]) {
  test(`keyboard only at ${width}px: from the finish into my guesses, right, change, skip, back, to the end (SAMPLE: every piece can't tell)`, async ({ page }) => {
    await page.setViewportSize({ width, height: width < 700 ? 667 : 800 });
    await cantTellAny(page);
    const status = page.getByTestId("status");

    // the finish says it first and leads here
    await expect(page.locator("#pl-finish-title")).toHaveText("No words are in the PDF yet. I can't tell 10 pieces of math yet. Check one page by hand.");
    await expect(page.getByTestId("finish-needs")).toHaveText("Check my guesses");
    await expect(page.getByTestId("finish")).not.toContainText(/fixed/i);
    await page.getByTestId("finish-needs").focus();
    await page.keyboard.press("Enter");

    await at(page, 1);
    const right = page.getByTestId("quick-right");
    await expect(right).toBeFocused();
    const first = await page.getByTestId("quick-guess").innerText();
    await expect(status).toHaveText(`Checking my guesses, one at a time. Guess 1 of 10, page 1. ${first}.`);
    await ready(page);
    await expect(page.getByTestId("quick").locator("img")).toBeInViewport({ ratio: 1 });
    await expect(right).toBeInViewport({ ratio: 1 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    await expect.poll(async () => (await new AxeBuilder({ page }).include('[data-testid="needs"]').withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa", "best-practice"]).analyze()).violations.map((v) => v.id)).toEqual([]);

    await page.keyboard.press("Enter"); // right
    await at(page, 2);
    await expect(right).toBeFocused();
    await expect(status).toHaveText(`Right. Guess 2 of 10, page 1. ${await page.getByTestId("quick-guess").innerText()}.`);
    expect(await doneSoFar(page)).toContain("9 pieces");

    // a change: the guess is there to edit, Enter saves it and goes on
    await ready(page);
    await page.keyboard.press("c");
    const box = page.getByTestId("quick-words");
    await expect(box).toBeFocused();
    await page.keyboard.press("Escape"); // and out again: nothing was saved
    await expect(right).toBeFocused();
    expect(await doneSoFar(page)).toContain("9 pieces");
    await page.keyboard.press("c");
    await page.keyboard.type("zebra words"); // c, s and b are letters in here
    await page.keyboard.press("Enter");
    await at(page, 3);
    await expect(right).toBeFocused();
    await expect(status).toContainText("Done. It will say: zebra words. Guess 3 of 10");
    expect(await doneSoFar(page)).toContain("8 pieces");

    // skip leaves it open, back shows what was said
    await page.keyboard.press("s");
    await at(page, 4);
    expect(await doneSoFar(page)).toContain("8 pieces");
    await page.keyboard.press("b");
    await page.keyboard.press("b");
    await at(page, 2);
    await expect(page.getByTestId("quick-guess")).toHaveText("zebra words");
    await page.keyboard.press("s");
    await page.keyboard.press("s");
    for (let n = 4; n <= 10; n++) {
      await at(page, n);
      await ready(page);
      await page.keyboard.press("Enter");
    }
    // the end: the one I skipped is still open, and the keyboard is on that heading
    await expect(status).toHaveText("Done. That was my last guess. 1 piece still open.");
    await expect(page.locator("#pl-needs-title")).toBeFocused();
    await expect(page.locator("#pl-needs-title")).toHaveText("1 piece of math I can't tell");
    await expect(page.getByTestId("use-guess")).toHaveCount(1);
    await expect(page.getByTestId("not-every-program")).toBeVisible({ timeout: 60_000 }); // now there are words in the PDF
    await expect(page.getByTestId("finish-needs")).toHaveCount(0);
    await expect(page.getByTestId("download-pdf")).toHaveText("Download the fixed PDF");
  });
}

test("a held key or a double press never takes a guess nobody saw (SAMPLE: every piece can't tell)", async ({ page }) => {
  await cantTellAny(page);
  await page.getByTestId("quick-start").click();
  await ready(page);
  for (let i = 0; i < 12; i++) await page.keyboard.down("Enter"); // the first is a press, the rest are the key held down
  await page.keyboard.up("Enter");
  await at(page, 2);
  expect(await doneSoFar(page)).toContain("9 pieces");
  await ready(page);
  await page.getByTestId("quick-right").dblclick();
  await at(page, 3);
  expect(await doneSoFar(page)).toContain("8 pieces");
  // the picture is out of sight: the press brings it back instead of taking the guess
  await ready(page);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.getByTestId("quick-right").evaluate((b: HTMLElement) => b.click());
  await at(page, 3);
  await expect(page.getByTestId("quick").locator("img")).toBeInViewport();
  expect(await doneSoFar(page)).toContain("8 pieces");
  await expect(page.getByRole("button", { name: /\ball\b/i })).toHaveCount(0);
});

test("a guess taken here is the same answer as one taken from the list (SAMPLE: every piece can't tell)", async ({ page }) => {
  const save = async () => {
    const [f] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
    return fs.readFileSync((await f.path())!, "utf8");
  };
  await cantTellAny(page);
  await page.getByTestId("quick-start").click();
  for (let n = 1; n <= 10; n++) {
    await at(page, n);
    await ready(page);
    await page.getByTestId("quick-right").click();
  }
  await expect(page.locator("#pl-finish-title")).toBeFocused(); // nothing left, so the way out is next
  await expect(page.getByTestId("not-every-program")).toBeVisible({ timeout: 60_000 });
  await page.getByTestId("style-over").check(); // a guess follows the fraction setting, typed words do not
  await expect(page.getByTestId("fix-wait")).toHaveCount(0, { timeout: 60_000 });
  const quick = await save();

  page.once("dialog", (d) => void d.accept());
  await cantTellAny(page);
  for (let n = 0; n < 10; n++) await page.getByTestId("use-guess").first().click();
  await page.getByTestId("style-over").check();
  await expect(page.getByTestId("fix-wait")).toHaveCount(0, { timeout: 60_000 });
  expect(await save()).toBe(quick);
});

test("no guess at all: the finish leads to the boxes to type in, not to a quick check (SAMPLE: no readings)", async ({ page }) => {
  await cantTellAny(page, ", speech: ''");
  await expect(page.getByTestId("quick-start")).toHaveCount(0);
  await expect(page.getByTestId("finish-needs")).toHaveText("Answer the 10 I can't tell");
  await page.getByTestId("finish-needs").click();
  await expect(page.locator("#pl-needs-title")).toBeFocused();
  await tabTo(page, "type-answer", 3);
});
