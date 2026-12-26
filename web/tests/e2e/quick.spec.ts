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

test("C and then Enter is no way around looking, and my guess sent back as it was is still my guess (SAMPLE: every piece can't tell)", async ({ page }) => {
  await cantTellAny(page);
  await page.getByTestId("quick-start").click();
  for (let n = 0; n < 9; n++) {
    await page.keyboard.press("c");
    await page.keyboard.press("Enter"); // too soon, or the picture isn't there yet
    expect(await page.getByTestId("quick-at").innerText()).toMatch(/^Guess 1 of 10/);
    await page.keyboard.press("Escape");
    await page.keyboard.press("s"); // a new piece each time, so none of them has been up for long
    await page.keyboard.press("b");
  }
  await at(page, 1);
  expect(await doneSoFar(page)).toContain("10 pieces");
  // after a look it counts, and it follows the fraction setting like every guess of mine
  while (!/fourths|thirds|halves|eighths/.test(await page.getByTestId("quick-guess").innerText())) await page.keyboard.press("s");
  const words = await page.getByTestId("quick-guess").innerText();
  await ready(page);
  await page.keyboard.press("c");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("status")).toContainText(`Done. It will say: ${words}.`);
  await page.getByTestId("quick-list").click();
  const mine = page.locator('.pl-need[data-done] .pl-need-words strong');
  await expect(mine).toHaveText(words);
  await page.getByTestId("style-over").check();
  await expect(mine).toContainText(" over ");
});

test("a picture that can't be drawn: it says so, and nothing is taken (SAMPLE: every piece can't tell)", async ({ page }) => {
  await page.addInitScript(() => {
    HTMLCanvasElement.prototype.toDataURL = () => {
      throw new Error("no picture");
    };
  });
  await cantTellAny(page);
  await page.getByTestId("quick-start").click();
  await expect(page.getByTestId("quick")).toContainText("I couldn't show this one. Look at page 1 of your file, then answer it in the list.");
  await page.waitForTimeout(TOO_SOON_MS + 50);
  for (const key of ["Enter", "c", "Enter"]) await page.keyboard.press(key);
  await at(page, 1);
  expect(await doneSoFar(page)).toContain("10 pieces");
  await expect(page.getByTestId("status")).toContainText("I couldn't show this one.");
});

test("one press says one thing, the voice stops with its piece, and the finish leads back in (SAMPLE: every piece can't tell)", async ({ page }) => {
  await cantTellAny(page);
  const result = page.getByTestId("result-status");
  await expect(result).toContainText("10 need your choice.");
  const before = await result.innerText();
  await page.getByTestId("quick-start").click();
  await ready(page);
  await page.keyboard.press("s");
  await at(page, 2);
  // the main button of the finish, while the guesses are open: it goes to them, from the first one still open
  await page.getByTestId("finish-needs").click();
  await at(page, 1);
  await expect(page.getByTestId("quick-right")).toBeFocused();
  await expect(page.getByTestId("quick-right")).toBeInViewport({ ratio: 1 });
  await expect(page.getByTestId("quick").locator("img")).toBeInViewport({ ratio: 1 });
  await ready(page);
  await page.keyboard.press("Enter");
  await at(page, 2);
  expect(await doneSoFar(page)).toContain("9 pieces");
  expect(await result.innerText()).toBe(before); // the count would talk over the next guess

  const speaking = () => page.evaluate(() => speechSynthesis.speaking);
  await page.getByTestId("quick-hear").click();
  expect(await speaking()).toBe(true);
  await page.keyboard.press("s");
  await at(page, 3);
  expect(await speaking()).toBe(false);

  await page.getByTestId("quick-list").click();
  await expect(result).toContainText("9 need your choice.");
});

test("the next file opens on its own headline, not in the guesses of the old one (SAMPLE: every piece can't tell)", async ({ page }) => {
  await page.addInitScript(() => {
    const real = File.prototype.arrayBuffer;
    let n = 0;
    File.prototype.arrayBuffer = async function () {
      if (n++ > 0) await new Promise((r) => setTimeout(r, 3000));
      return real.call(this);
    };
  });
  await cantTellAny(page);
  const old = await page.locator("#pl-needs-title").elementHandle();
  await page.getByTestId("file-input").setInputFiles(MIXED);
  await page.getByTestId("quick-start").click();
  await expect(page.getByTestId("quick")).toBeVisible();
  await page.waitForFunction((el) => !el!.isConnected, old, { timeout: 30_000 });
  await expect(page.getByTestId("quick-start")).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("quick")).toHaveCount(0);
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
});

for (const [width, height] of [[320, 256], [667, 375]]) {
  test(`a very small screen, ${width}x${height}: scroll down to Right, one click takes it (SAMPLE: every piece can't tell)`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await cantTellAny(page);
    await page.getByTestId("quick-start").click();
    const right = page.getByTestId("quick-right");
    for (let n = 1; n <= 4; n++) {
      await at(page, n);
      await ready(page);
      await right.scrollIntoViewIfNeeded();
      const b = (await right.boundingBox())!;
      await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
      await at(page, n + 1);
    }
    expect(await doneSoFar(page)).toContain("6 pieces");
  });
}

for (const [width, height] of [[320, 256], [426, 240]]) {
  test(`the voice's bar never hides the picture of a guess that gets taken, ${width}x${height} (SAMPLE: every piece can't tell)`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await cantTellAny(page);
    const bar = page.locator(".pl-dock[data-floats]");
    const play = page.locator(".pl-dock button").first();
    await play.click();
    await expect(play).toHaveAccessibleName(/stop|pause/i);
    await page.getByTestId("quick-start").focus();
    await page.keyboard.press("Enter");
    await at(page, 1);
    await expect(bar).toHaveCount(0); // going through my guesses stops the voice
    await ready(page);

    // started again while a guess is open, with the picture under the bar: the next press only brings the picture back
    await page.getByTestId("quick-skip").click();
    await at(page, 2);
    await play.evaluate((el: HTMLButtonElement) => el.click());
    await page.evaluate(() => window.scrollBy(0, 1)); // the bar looks where it belongs on a scroll
    await expect(bar).toHaveCount(1);
    await page.getByTestId("quick-right").evaluate((el: HTMLButtonElement) => el.focus({ preventScroll: true }));
    await page.keyboard.press("Enter");
    await expect(bar).toHaveCount(0);
    await at(page, 2);
    await expect(page.getByTestId("status")).toHaveText("Look at the picture first. Then press again.");
    await expect(page.getByTestId("quick").locator("img")).toBeInViewport({ ratio: 0.3 });
    await ready(page);
    await page.keyboard.press("Enter");
    await at(page, 3);
  });
}
