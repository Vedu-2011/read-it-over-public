import { expect, type Page } from "@playwright/test";
import { spoken, stubSpeech, tabKey, tabTo, test } from "./helpers";

// Home is three plain screens. What the computer's voice reads from the file today (the file's own text order), and what
// it says after the fix.
const FILE_SAYS = "Which fraction is equivalent to ? 4 4 A 2 1 B 2 2 C 4 1 D 4 2";
const FIXED_SAYS = "Which fraction is equivalent to four fourths? A, two over one. B, two halves. C, four over one. D, four halves.";
const SIZES = [[375, 812], [1440, 900], [2560, 1440]] as const;
const CHANGE_MS = 1000;
const MAX_WORDS = 90;

const SEEN = "What you see";
const FILE = "What the PDF gives a screen reader";
const FIXED = "After the fix";
const ROWS = { file: ["A 2 1", "B 2 2", "C 4 1", "D 4 2"], fixed: ["A two over one", "B two halves", "C four over one", "D four halves"] };
const flat = (texts: string[]) => texts.map((t) => t.replace(/\s+/g, " ").trim());
const part = (page: Page, want: "file" | "fixed") => expect(page.getByTestId("question")).toHaveAttribute("data-part", want);

test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
});

/** Boxes of the parts of the question, and whether each fixed row is all there. */
function sceneBoxes(page: Page) {
  return page.evaluate(() => {
    const tenth = (n: number) => Math.round(n * 10) / 10; // Firefox works in sixtieths of a pixel and may give one more or less
    const box = (el: Element | Range) => { const r = el.getBoundingClientRect(); return { l: tenth(r.left), t: tenth(r.top), r: tenth(r.right), b: tenth(r.bottom) }; };
    const all = (s: string) => [...document.querySelectorAll(s)];
    return {
      seen: all(".qp-seen .qp-band").map(box), file: all(".qp-file .qp-band").map(box), fixed: all(".qp-fixed .qp-band").map(box),
      controls: all(".qs-do > *").map(box),
      // the words themselves, not their full-width rows
      words: all(".qs-do > *, .qp-label, .qp-stem > *, .qp li > *").map((el) => {
        const range = document.createRange(); range.selectNodeContents(el);
        return { ...box(range), text: el.textContent?.trim().slice(0, 40) };
      }),
      whole: all(".qp-fixed .qp-band").every((el) => getComputedStyle(el).visibility === "visible" && /^(none|inset\(0(px|%)?( 0(px|%)?)*\))$/.test(getComputedStyle(el).clipPath)),
      sideways: document.documentElement.scrollWidth - innerWidth,
    };
  });
}

/** Space between the printed fractions that sit above one another: none may touch the next. */
const fractionGaps = (page: Page) => page.evaluate(() => {
  const r = [...document.querySelectorAll(".qp-seen mfrac")].map((el) => el.getBoundingClientRect());
  const gaps: number[] = [];
  r.forEach((a, i) => r.slice(i + 1).forEach((b) => { if (b.top > a.top + 2) gaps.push(b.top - a.bottom); }));
  return gaps;
});

test("nothing speaks until a button is pressed", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1500);
  expect(await spoken(page)).toEqual([]);
});

for (const [width, height] of [...SIZES, [375, 667], [390, 844], [768, 1024], [1024, 768], [1366, 768], [1440, 810], [1920, 1080]] as const) {
  test(`home is three screens with no sideways scroll, and everything on the first one fits (${width}x${height})`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/");
    const page3 = await page.evaluate(() => ({ tall: document.documentElement.scrollHeight / innerHeight, wide: document.documentElement.scrollWidth - innerWidth, parts: document.querySelectorAll("main > section").length }));
    expect(page3.parts).toBe(3);
    expect(page3.tall).toBeLessThanOrEqual(3.02);
    expect(page3.wide).toBeLessThanOrEqual(0);
    for (const el of [page.locator("h1"), page.getByTestId("try-sample"), page.getByTestId("hero-card")]) {
      const b = (await el.boundingBox())!;
      expect(b.y).toBeGreaterThan(0);
      expect(b.y + b.height).toBeLessThanOrEqual(height);
    }
  });
}

for (const [width, height] of SIZES) {
  test(`Question 16 fits one ${width}x${height} screen, its rows line up, and a press fixes it in place`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/");
    await page.getByTestId("question").evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + scrollY));
    await part(page, "file");
    await expect(page.getByRole("group", { name: SEEN }).locator("mfrac")).toHaveCount(5);
    const file = page.getByRole("group", { name: FILE });
    expect(flat(await file.locator("p").allInnerTexts())).toEqual(["Which fraction is equivalent to ? 4 4"]);
    expect(flat(await file.locator("li").allInnerTexts())).toEqual(ROWS.file);
    await expect(page.getByRole("group", { name: FIXED })).toHaveCount(0); // not there yet, for a screen reader either

    const before = await sceneBoxes(page);
    expect(before.whole).toBe(false);
    expect(before.words.filter((w) => w.l < 0 || w.r > width || w.t < 0 || w.b > height), "words off the screen").toEqual([]);
    // the fixed rows lie exactly on the file's rows; beside each other, the printed rows are level with both
    const tops = (rows: { t: number }[]) => rows.map((r) => Math.round(r.t));
    expect(tops(before.fixed)).toEqual(tops(before.file));
    if (width > height) expect(tops(before.seen)).toEqual(tops(before.file));
    expect(Math.min(...(await fractionGaps(page)))).toBeGreaterThan(2);

    const y = await page.evaluate(() => scrollY);
    await page.getByTestId("show-fix").click();
    await part(page, "fixed");
    await expect.poll(async () => (await sceneBoxes(page)).whole).toBe(true);
    const fixed = page.getByRole("group", { name: FIXED });
    expect(flat(await fixed.locator("li").allInnerTexts())).toEqual(ROWS.fixed);
    expect(flat(await fixed.locator("p").allInnerTexts())).toEqual(["Which fraction is equivalent to four fourths?"]);
    await expect(page.getByRole("group", { name: FILE })).toHaveCount(0);
    const after = await sceneBoxes(page);
    expect(await page.evaluate(() => scrollY)).toBe(y);
    expect(after.seen).toEqual(before.seen); // nothing else moved
    expect(after.controls).toEqual(before.controls);
    await expect(page.getByTestId("show-fix")).toHaveText("Show it broken");
    await page.getByTestId("show-fix").click();
    await part(page, "file");
  });
}

test("the change is row by row and over in under one second", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByTestId("show-fix").scrollIntoViewIfNeeded();
  await page.getByTestId("show-fix").click();
  const ends = await page.locator(".qp-fixed .qp-band").evaluateAll((els) => els.flatMap((el) => el.getAnimations().map((a) => Number(a.effect!.getComputedTiming().endTime))));
  expect(ends).toHaveLength(6);
  expect([...ends].sort((a, b) => a - b)).toEqual(ends); // top row first
  expect(Math.max(...ends)).toBeLessThan(CHANGE_MS);
});

test("it is the only thing on home that moves", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.waitForLoadState("networkidle");
  const moving = () => page.evaluate(() => document.getAnimations().length);
  expect(await moving()).toBe(0);
  for (let i = 0; i < 8; i++) {
    await page.mouse.wheel(0, 400);
    await page.waitForTimeout(60);
    expect(await moving()).toBe(0);
  }
  await expect(page.locator("canvas, video, .pin-spacer")).toHaveCount(0);
});

test("scrolling never flips Question 16, and the page moves exactly as far as the wheel", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  await page.mouse.move(700, 450);
  await page.mouse.wheel(0, 300);
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(300);
  for (let y = 0; y <= total; y += 150) {
    await page.evaluate((to) => window.scrollTo(0, to), y);
    await part(page, "file");
  }
  await page.getByTestId("show-fix").click();
  for (let y = total; y >= 0; y -= 150) {
    await page.evaluate((to) => window.scrollTo(0, to), y);
    await part(page, "fixed");
  }
});

test("Hear it reads whichever side is showing, and stops when the side changes", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const hear = page.getByTestId("hear-it");
  await hear.click();
  await expect.poll(() => spoken(page)).toEqual([FILE_SAYS]);
  await expect(hear).toHaveText("Stop");
  await page.getByTestId("show-fix").click();
  await expect(hear).toHaveText("Hear it");
  await hear.click();
  await expect.poll(() => spoken(page)).toEqual([FILE_SAYS, FIXED_SAYS]);
});

test("a voice that breaks: the words still light up one by one, then the button is ready again", async ({ page }) => {
  await page.addInitScript(() => {
    window.speechSynthesis.speak = (u) => void setTimeout(() => u.onerror?.(new Event("error") as SpeechSynthesisErrorEvent), 20);
  });
  await page.goto("/");
  await page.evaluate(() => {
    const lit: string[] = [];
    Object.assign(window, { __lit: lit });
    new MutationObserver((seen) => seen.forEach(({ target }) => {
      const el = target as HTMLElement;
      if (el.dataset.on === "true") lit.push(el.textContent!);
    })).observe(document.querySelector(".qp-file")!, { subtree: true, attributeFilter: ["data-on"] });
  });
  await page.getByTestId("hear-it").click();
  await expect(page.getByTestId("hear-it")).toHaveText("Stop");
  await expect(page.getByTestId("hear-it")).toHaveText("Hear it", { timeout: 20_000 });
  const lit = await page.evaluate(() => (window as unknown as { __lit: string[] }).__lit);
  // a busy computer may skip a short word, but they go in order, from the first to the last
  let from = 0;
  const words = FILE_SAYS.split(" ");
  for (const w of lit) from = words.indexOf(w, from) + 1 || words.length + 1;
  expect(from, lit.join(" ")).toBe(words.length);
  expect(lit[0]).toBe("Which");
  expect(lit.length).toBeGreaterThanOrEqual(12);
  await expect(page.locator('.qp-file [data-on="true"]')).toHaveCount(0);
});

test("keyboard only: skip link, the sample button, the fix, the voice, then your own PDF", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.keyboard.press(tabKey(page));
  await expect(page.locator(":focus")).toHaveText("Skip to main content");
  await expect(page.locator(":focus")).toBeInViewport({ ratio: 1 });
  await tabTo(page, "try-sample", 5);
  await tabTo(page, "show-fix", 1);
  await expect(page.locator(":focus")).toBeInViewport();
  await page.keyboard.press("Enter");
  await part(page, "fixed");
  await expect(page.getByTestId("show-fix")).toBeFocused();
  await tabTo(page, "hear-it", 1);
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page)).toEqual([FIXED_SAYS]);
  await tabTo(page, "choose-own", 1);
  // listen first and let the browser hear about it: a listener added together with the key press was too late in 4 of 25 tries
  const opened = page.waitForEvent("filechooser", { timeout: 15_000 });
  await page.waitForTimeout(100);
  await page.keyboard.press("Enter");
  const chooser = await opened;
  expect(chooser.isMultiple()).toBe(false);
});

test("one clean headline for screen readers, and the question is real MathML", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("h1")).toHaveCount(1);
  await expect(page.locator("h1")).toHaveText("Math you can hear.");
  expect(await page.locator("main math mfrac").count()).toBeGreaterThanOrEqual(5);
  await expect(page.locator("main")).not.toContainText("4? 4");
});

test("the proof line has its source, and the source is on the How page", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("proof")).toContainText("I measured 74 state math test PDFs. I found math words for a screen reader in only 24.");
  await page.getByTestId("proof").getByRole("link", { name: "Source" }).click();
  await expect(page).toHaveURL(/\/how\/#survey$/);
  await expect(page.locator("#survey")).toBeInViewport();
  await expect(page.locator("#survey")).toContainText("24 of 74");
});

test("reduced motion: the fix is there at once, nothing slides", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByTestId("show-fix").click();
  expect((await sceneBoxes(page)).whole).toBe(true);
});

test(`few words: at most ${MAX_WORDS} on home outside the question itself`, async ({ page }) => {
  await page.goto("/");
  const words = await page.evaluate(() => {
    const seen = document.querySelector("main")!.cloneNode(true) as HTMLElement;
    seen.querySelectorAll(".qp, .hero-card, .sr-only, .note, input").forEach((el) => el.remove());
    return (seen.textContent ?? "").split(/\s+/).filter((w) => /[\p{L}\d]/u.test(w)).length;
  });
  expect(words).toBeGreaterThan(20);
  expect(words).toBeLessThanOrEqual(MAX_WORDS);
});
