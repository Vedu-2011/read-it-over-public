import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { stubSpeech, tabTo, test } from "./helpers";

// Going through my guesses one at a time. The pieces in mixed.pdf are real; that I can't tell any of them is forced.
const MIXED = path.resolve(__dirname, "../fixtures/mixed.pdf");
const TOO_SOON_MS = 300; // the same as Quick.tsx

async function cantTellAny(page: Page, change = "", file = MIXED) {
  await stubSpeech(page);
  await page.route("**/engine-worker.js", async (route) => {
    const res = await route.fetch();
    const code = await res.text();
    const find = "return { ...JSON.parse(out), page: msg.page, engineSha };";
    expect(code).toContain(find);
    await route.fulfill({ response: res, body: code.replace(find, `const was = JSON.parse(out); return { ...was, readings: was.readings.map((r, i) => ({ ...r, status: 'cant_tell' ${change} })), page: msg.page, engineSha };`) });
  });
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(file);
  await expect(page.getByTestId("finish-needs")).toBeVisible({ timeout: 90_000 });
}
const at = (page: Page, n: number) => expect(page.getByTestId("quick-at")).toHaveText(new RegExp(`^Guess ${n} of `));
/** The picture is up, and long enough for a press to count. */
async function ready(page: Page) {
  await expect(page.getByTestId("quick-right")).not.toHaveAttribute("aria-disabled", "true");
  await page.waitForTimeout(TOO_SOON_MS + 50);
}
/** A mouse press where the button is. Playwright's own click() may first scroll the page, and then the picture is half gone. */
async function press(page: Page) {
  const b = (await page.getByTestId("quick-right").boundingBox())!;
  await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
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
    await press(page);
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
    await page.evaluate(async () => {
      // all at once, so the bar is up before the next picture is
      document.querySelector<HTMLElement>('[data-testid="quick-skip"]')!.click();
      document.querySelector<HTMLElement>(".pl-dock button")!.click();
      await new Promise(requestAnimationFrame);
      window.scrollBy(0, 1); // the bar looks where it belongs on a scroll
    });
    await at(page, 2);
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

for (const [width, height] of [[426, 240], [1440, 800]]) {
  test(`a voice that is stopped never carries the page away from an open guess, ${width}x${height} (SAMPLE: every piece can't tell)`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await cantTellAny(page);
    await page.getByTestId("quick-start").focus();
    await page.keyboard.press("Enter");
    await at(page, 1);
    await ready(page);
    // Play starts a glide to the word being read, and each new word may start one. Back stops the voice a little later each
    // time, so it also lands just when a glide starts.
    for (let frames = 1; frames <= 12; frames++) {
      await page.evaluate(async (wait) => {
        const press = (q: string) => document.querySelector<HTMLElement>(q)!.click();
        press('[data-testid="quick-skip"]');
        press(".pl-dock button, [data-testid^=play]");
        for (let k = 0; k < wait; k++) await new Promise(requestAnimationFrame);
        press('[data-testid="quick-back"]');
      }, frames);
      await page.waitForTimeout(700); // longer than a glide
      await at(page, 1);
      await expect(page.getByTestId("quick").locator("img"), `Back ${frames} frames after Play`).toBeInViewport({ ratio: 0.3 });
    }
  });
}

for (const [width, height] of [[667, 375], [375, 667], [320, 256], [844, 390]]) {
  test(`no guess is taken before every part of its math was on the screen, ${width}x${height} (SAMPLE: every piece can't tell)`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await cantTellAny(page, "", path.resolve(__dirname, "../fixtures/large-print.pdf"));
    // for each guess, which tenths of its frame were on the screen at some time
    await page.evaluate(() => {
      const w = window as unknown as { shown: Record<string, boolean[]> };
      w.shown = {};
      const look = () => {
        const name = document.querySelector('[data-testid="quick-at"]')?.textContent;
        const b = document.querySelector('[data-testid="quick"] .pl-need-frame')?.getBoundingClientRect();
        if (name && b)
          for (let k = 0; k < 10; k++) {
            const y = b.top + (b.height * (k + 0.5)) / 10;
            if (y >= 0 && y <= innerHeight) (w.shown[name] ??= Array(10).fill(false))[k] = true;
          }
        requestAnimationFrame(look);
      };
      look();
    });
    await page.getByTestId("quick-start").click();
    const name = page.getByTestId("quick-at");
    for (let n = 1; n <= 3; n++) {
      await at(page, n);
      const old = (await name.textContent())!;
      let presses = 0;
      do {
        await ready(page);
        await page.keyboard.press("Enter");
        presses++;
      } while (presses < 6 && (await name.count()) && (await name.textContent()) === old);
      expect(presses).toBeLessThan(6); // it always gets on
      expect(await page.evaluate((k) => (window as unknown as { shown: Record<string, boolean[]> }).shown[k], old)).toEqual(Array(10).fill(true));
    }
    await expect(page.getByTestId("quick")).toHaveCount(0);
  });
}

for (const [width, height] of [[1280, 800], [375, 812], [640, 400], [911, 430], [427, 267]] as const)
  test(`a picture that was seen once and is off the screen again does not count, however often, ${width}x${height} (SAMPLE: every piece can't tell)`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await cantTellAny(page);
    await page.getByTestId("quick-start").click();
    await at(page, 1);
    await ready(page);
    for (let k = 0; k < 3; k++) {
      await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
      await expect(page.getByTestId("quick").locator("img")).not.toBeInViewport();
      await page.waitForTimeout(TOO_SOON_MS + 100);
      await page.keyboard.press("Enter");
      await expect(page.getByTestId("quick").locator("img")).toBeInViewport();
      await at(page, 1);
    }
    await ready(page);
    await page.keyboard.press("Enter"); // in sight now: it counts
    await at(page, 2);
  });

test("a picture that only flew past was not seen (SAMPLE: every piece can't tell)", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 256 });
  await cantTellAny(page);
  await page.getByTestId("quick-start").click();
  await at(page, 1);
  await ready(page);
  await page.evaluate(async () => {
    const find = (id: string) => document.querySelector<HTMLElement>(`[data-testid="${id}"]`)!;
    find("quick-skip").click();
    while (find("quick-at").textContent!.startsWith("Guess 1 ") || find("quick-right").getAttribute("aria-disabled") === "true") await new Promise(requestAnimationFrame);
    find("quick-list").scrollIntoView({ block: "end" }); // gone again within a moment
  });
  await expect(page.getByTestId("quick").locator("img")).not.toBeInViewport();
  await page.waitForTimeout(TOO_SOON_MS + 100);
  await page.keyboard.press("Enter");
  await at(page, 2);
  await expect(page.getByTestId("status")).toHaveText("Look at the picture first. Then press again.");
  await ready(page);
  await page.keyboard.press("Enter");
  await at(page, 3);
});

test("zoomed in so far that 121 px of the page show: the picture comes up and Right counts (SAMPLE: every piece can't tell)", async ({ page }) => {
  await page.setViewportSize({ width: 273, height: 121 });
  await cantTellAny(page);
  await page.getByTestId("quick-start").focus();
  await page.keyboard.press("Enter");
  for (let n = 1; n <= 4; n++) {
    await at(page, n);
    await ready(page);
    await expect(page.getByTestId("quick").locator("img")).toBeInViewport();
    await page.keyboard.press("Enter");
    if (((await page.getByTestId("quick-at").textContent()) ?? "").startsWith(`Guess ${n} `)) {
      // the math is a little taller than this screen: the first press shows the rest of it, the next one counts
      await expect(page.getByTestId("status")).toHaveText("Look at the picture first. Then press again.");
      await ready(page);
      await page.keyboard.press("Enter");
    }
  }
  await at(page, 5);
});

test("half of a broken emoji and control characters in my words: the PDF is still written (SAMPLE: every piece can't tell)", async ({ page }) => {
  await cantTellAny(page);
  await page.getByTestId("quick-start").click();
  await ready(page);
  await page.getByTestId("quick-change").click();
  await page.getByTestId("quick-words").evaluate((el: HTMLTextAreaElement) => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(el, "one\u0000 half\u001b \ud83d");
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await page.getByTestId("quick-use").click();
  await at(page, 2);
  await expect(page.getByTestId("status")).toContainText("Done. It will say: one half \ufffd. Guess 2 of");
  await page.getByTestId("quick-list").click();
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  await expect(page.locator("#pl-finish-title")).not.toContainText(/No words are in the PDF yet|couldn.t write/i);
});

test("the panel for math I missed never lies over the picture of a guess that gets taken (SAMPLE: every piece can't tell)", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 256 });
  await cantTellAny(page);
  await page.locator("#pl-add-finish").click();
  await expect(page.locator(".pl-add")).toBeVisible();
  await page.getByTestId("finish-needs").focus();
  await page.keyboard.press("Enter");
  await at(page, 1);
  await expect(page.locator(".pl-add")).toHaveCount(0); // going through my guesses closes it
  await expect(page.getByTestId("quick-right")).toBeFocused();
  await expect(page.getByTestId("quick").locator("img")).toBeInViewport({ ratio: 0.3 });

  // whatever else lies over the picture: it does not count as seen
  await page.addStyleTag({ content: "body::after { content: ''; position: fixed; inset: 0; z-index: 99; background: #fff; }" });
  await page.keyboard.press("s");
  await at(page, 2);
  await ready(page);
  for (let k = 0; k < 3; k++) {
    await page.keyboard.press("Enter");
    await page.waitForTimeout(TOO_SOON_MS + 50);
  }
  await at(page, 2);
  expect(await doneSoFar(page)).toContain("10 pieces");
});

for (const [width, height] of [[375, 667], [820, 1180]])
  test(`zoomed in with two fingers onto Right, ${width}x${height}: the math has to come into the zoomed part first, and it does (SAMPLE: every piece can't tell)`, async ({ browser, baseURL }) => {
    const context = await browser.newContext({ baseURL, viewport: { width, height }, hasTouch: true, isMobile: true });
    const page = await context.newPage();
    await cantTellAny(page);
    await page.getByTestId("finish-needs").tap();
    await at(page, 1);
    await ready(page);
    const b = (await page.getByTestId("quick-right").boundingBox())!;
    const cdp = await context.newCDPSession(page);
    await cdp.send("Input.synthesizePinchGesture", { x: Math.round(b.x + b.width / 2), y: Math.round(b.y + b.height - 4), scaleFactor: 3.2, relativeSpeed: 1500 });
    expect(await page.evaluate(() => window.visualViewport!.scale)).toBeGreaterThan(2);
    // how much of the framed math is in the zoomed part, the smaller of up-and-down and side to side
    const inZoom = () => page.evaluate(() => {
      const v = window.visualViewport!;
      const p = document.querySelector('[data-testid="quick"] .pl-need-frame')!.getBoundingClientRect();
      const part = (from: number, to: number, start: number, size: number) => (Math.min(to, start + size) - Math.max(from, start)) / Math.min(to - from, size);
      return Math.min(part(p.top, p.bottom, v.offsetTop, v.height), part(p.left, p.right, v.offsetLeft, v.width));
    });
    const now = async () => Number((await page.getByTestId("quick-at").innerText()).match(/\d+/)![0]);
    let checked = 0;
    for (let k = 0; k < 30 && (await now()) < 5; k++) { // wide math takes one press for each zoomed screenful
      const was = await now();
      let best = await inZoom();
      await page.waitForTimeout(TOO_SOON_MS + 50);
      best = Math.max(best, await inZoom());
      await page.getByTestId("quick-right").evaluate((el: HTMLButtonElement) => el.click());
      await page.waitForTimeout(100);
      if ((await now()) === was || was === 1) continue; // the first picture was seen before the zoom
      expect(best).toBeGreaterThan(0.25); // whenever a press takes a guess, its math was in the zoomed part since it came up
      checked++;
    }
    expect(checked).toBeGreaterThanOrEqual(3); // and nobody gets stuck
    await context.close();
  });

for (const scale of [1.8, 3.2, 5])
  test(`zoomed in ${scale} times, no guess is taken before its math was on the screen from its left edge to its right edge (SAMPLE: every piece can't tell)`, async ({ browser, baseURL }) => {
    const context = await browser.newContext({ baseURL, viewport: { width: 375, height: 667 }, hasTouch: true, isMobile: true });
    const page = await context.newPage();
    await cantTellAny(page);
    await page.getByTestId("finish-needs").tap();
    await at(page, 1);
    await ready(page);
    const b = (await page.getByTestId("quick-right").boundingBox())!;
    const cdp = await context.newCDPSession(page);
    await cdp.send("Input.synthesizePinchGesture", { x: 10, y: Math.round(b.y - 10), scaleFactor: scale, relativeSpeed: 1500 });
    expect(await page.evaluate(() => window.visualViewport!.scale)).toBeGreaterThan(1.5);
    // for each guess, which 40 slices of its frame's width were whole in the zoomed part at some time
    await page.evaluate(() => {
      const w = window as unknown as { shown: Record<string, boolean[]> };
      w.shown = {};
      const look = () => {
        const name = document.querySelector('[data-testid="quick-at"]')?.textContent;
        const f = document.querySelector('[data-testid="quick"] .pl-need-frame')?.getBoundingClientRect();
        const v = window.visualViewport!;
        if (name && f && f.bottom > v.offsetTop && f.top < v.offsetTop + v.height)
          for (let k = 0; k < 40; k++) {
            const x = f.left + (f.width * k) / 40;
            if (x >= v.offsetLeft - 1 && x + f.width / 40 <= v.offsetLeft + v.width + 1) (w.shown[name] ??= Array(40).fill(false))[k] = true;
          }
        requestAnimationFrame(look);
      };
      look();
    });
    const name = page.getByTestId("quick-at");
    for (let n = 1; n <= 6; n++) {
      await at(page, n);
      const old = (await name.textContent())!;
      let presses = 0;
      do {
        await page.waitForTimeout(TOO_SOON_MS + 100);
        await page.getByTestId("quick-right").evaluate((el: HTMLButtonElement) => el.click());
        await page.waitForTimeout(50);
        presses++;
      } while (presses < 20 && (await name.textContent()) === old);
      expect(presses).toBeLessThan(20); // it always gets on
      if (n > 1) expect(await page.evaluate((k) => (window as unknown as { shown: Record<string, boolean[]> }).shown[k], old)).toEqual(Array(40).fill(true)); // the first was seen before the zoom
    }
    await context.close();
  });

for (const [width, height] of [[256, 144], [1280, 200]])
  test(`Enter on Right goes on at ${width}x${height}, a very big zoom (SAMPLE: every piece can't tell)`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await cantTellAny(page);
    await page.getByTestId("finish-needs").focus();
    await page.keyboard.press("Enter");
    for (let n = 1; n <= 4; n++) {
      await at(page, n);
      // the first press may only bring the picture back into sight; the next one has to count
      for (let k = 0; k < 2 && (await page.getByTestId("quick-at").innerText()).startsWith(`Guess ${n} `); k++) {
        await ready(page);
        await page.keyboard.press("Enter");
        await page.waitForTimeout(150);
      }
      await at(page, n + 1);
    }
  });

test("half-typed words are never thrown away by Check my guesses (SAMPLE: every piece can't tell)", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await cantTellAny(page);
  const start = page.getByTestId("finish-needs");
  const go = () => start.evaluate((el: HTMLButtonElement) => el.click());

  // typed in the list
  const typed = page.getByTestId("type-answer").nth(3);
  await typed.fill("half of it");
  await go();
  await expect(typed).toBeFocused();
  await expect(typed).toHaveValue("half of it");
  await expect(page.getByTestId("quick")).toHaveCount(0);
  await typed.fill("");

  // changing one of my guesses
  await go();
  await at(page, 1);
  await ready(page);
  await page.getByTestId("quick-change").click();
  const mine = page.getByTestId("quick-words");
  await mine.fill("not done yet");
  await go();
  await expect(mine).toBeFocused();
  await expect(mine).toHaveValue("not done yet");
  await page.keyboard.press("Escape");
  await page.getByTestId("quick-list").click();

  // in the panel for math I missed, which would close
  await page.locator("#pl-add-finish").click();
  await page.getByTestId("add-keys").click();
  const missed = page.getByTestId("add-words");
  await missed.fill("words that took a while");
  await go();
  await expect(missed).toBeFocused();
  await expect(missed).toHaveValue("words that took a while");
  await expect(page.getByTestId("add-first")).toBeInViewport({ ratio: 1 });
  await expect(page.getByTestId("quick")).toHaveCount(0);
  await page.getByTestId("add-close").click();
  await go();
  await at(page, 1);
  await expect(page.locator(".pl-add")).toHaveCount(0);
});

// Standard Helvetica and Times do not list how wide their letters are. The reader's boxes then drift along a sentence, and the
// frame used to land on the words after the math.
const NO_WIDTHS = path.resolve(__dirname, "../fixtures/no-widths.pdf");
/** The separate marks that stand whole inside the frame, and how many the frame's own edges cut through (a word a space away). */
const inFrame = (page: Page) =>
  page.getByTestId("quick").locator(".pl-need-marks").evaluate(async (box) => {
    const img = box.querySelector("img")!;
    const f = box.querySelector<HTMLElement>(".pl-need-frame")!.style;
    await img.decode();
    const c = document.createElement("canvas");
    [c.width, c.height] = [img.naturalWidth, img.naturalHeight];
    const ctx = c.getContext("2d")!;
    ctx.drawImage(img, 0, 0);
    const [x, y, w, h] = [parseFloat(f.left) * c.width, parseFloat(f.top) * c.height, parseFloat(f.width) * c.width, parseFloat(f.height) * c.height].map((v) => Math.round(v / 100));
    const { data } = ctx.getImageData(x, y, w, h);
    const dark = Array.from({ length: w }, (_, a) => Array.from({ length: h }, (_, b) => data[(b * w + a) * 4]).some((v) => v < 128));
    const cut = Number(dark[0]) + Number(dark[w - 1]);
    return { whole: dark.filter((d, a) => d && !dark[a - 1]).length - cut, cut };
  });

for (const width of [375, 1440]) {
  test(`a font that does not say how wide its letters are: the frame is around the math at ${width}px, and there is no picture when its place can't be told (SAMPLE: made-up sentences)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await cantTellAny(page, "", NO_WIDTHS);
    await page.getByTestId("finish-needs").click();
    for (const [n, math] of ["45-27=18", "4x6=24", "12-4=8", "15x3=45", "13-6=7", "13-6=7"].entries()) {
      await at(page, n + 1);
      await ready(page);
      const { whole, cut } = await inFrame(page);
      expect(whole, math).toBe(math.length);
      expect(cut, math).toBeLessThanOrEqual(1);
      await press(page);
    }
    // the reader can't follow how page 2 picks its font: no picture, and "Right" takes nothing
    await at(page, 7);
    await expect(page.getByTestId("quick")).toContainText("I couldn't show this one. Look at page 2 of your file, then answer it in the list.");
    await page.waitForTimeout(TOO_SOON_MS + 50);
    await press(page);
    await at(page, 7);
    expect(await doneSoFar(page)).toContain("1 piece");
    await page.getByTestId("quick-list").click();
    await expect(page.getByTestId("needs")).toContainText("I couldn't show this one. Look at page 2 of your file.");
  });
}

test("a font that does not say how wide its letters are: the web copy keeps every word around the math (SAMPLE: made-up sentences)", async ({ page }) => {
  await cantTellAny(page, "", NO_WIDTHS);
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  const text = fs.readFileSync((await file.path())!, "utf8").replace(/<[^>]+>/g, "").replace(/\s+/g, " ");
  const math = (marks: string) => `[Math I can't tell. A person needs to check it. The file says: ${marks}]`;
  for (const line of [
    `The baker wrote ${math("45 - 27 = 18")} to find how many were left.`,
    `the total number of apples? ${math("4 x 6 = 24")}`,
    `all the little tilted trilliums if ${math("12 - 4 = 8")} lilies are left in it, Bill?`,
    `gets 3 cookies, so ${math("15 x 3 = 45")} cookies are needed.`,
    `I still will fill it if ${math("13 - 6 = 7")} is in it, till ${math("13 - 6 = 7")} is in it.`,
    "There are many apples here. Look: 4 x 6 = 24 apples is the total. [Math I can't tell. A person needs to check it.]",
  ])
    expect(text).toContain(line);
});

// Page 1: a 3 that seems to stand over the 8 of 5/8 when every letter is counted as half an em. Pages 2 and 3: nobody can say.
test("letters without widths: the math that is printed is read, or a person is asked, and no guess about letters goes into the PDF (SAMPLE: made-up pages)", async ({ page }) => {
  const formulas = async (bytes: Buffer) => {
    const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
    const task = pdfjs.getDocument({ data: Uint8Array.from(bytes), verbosity: 0 });
    const found: string[] = [];
    const walk = (node: { role?: string; alt?: string; children?: unknown[] } | null) => {
      if (node?.role === "Formula") found.push(node.alt ?? "");
      for (const c of node?.children ?? []) walk(c as Parameters<typeof walk>[0]);
    };
    for (const n of [1, 2, 3]) walk((await (await (await task.promise).getPage(n)).getStructTree()) as Parameters<typeof walk>[0]);
    await task.destroy();
    return found;
  };
  const save = async (id: string) => {
    const [d] = await Promise.all([page.waitForEvent("download"), page.getByTestId(id).click()]);
    return fs.readFileSync((await d.path())!);
  };
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(path.resolve(__dirname, "../fixtures/letters.pdf"));
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 90_000 });
  await expect(page.getByTestId("count")).toContainText("2 can't tell");
  await expect(page.getByTestId("needs")).toContainText("so I can't be sure which ones stand here.");
  expect(await formulas(await save("download-pdf"))).toEqual(["five eighths"]);
  // the teacher's own words for such a spot go into the web copy, and the page says so
  await page.getByTestId("type-answer").first().fill("two, then one third");
  await page.getByTestId("done-typed").first().click();
  await expect(page.getByTestId("note-not-fixed")).toContainText("Page 2: I could not put 1 piece of math into the PDF.", { timeout: 30_000 });
  expect(await formulas(await save("download-pdf"))).toEqual(["five eighths"]);
  const web = (await save("download-web")).toString("utf8");
  expect(web).toMatch(/Lilli will fill it 2[^]*aria-label="two, then one third"/);
  expect(web).not.toContain("two and one third");
});
