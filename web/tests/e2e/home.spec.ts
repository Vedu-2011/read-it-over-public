import { expect, type Page } from "@playwright/test";
import { spoken, stubSpeech, tabTo, test } from "./helpers";

// What the computer's voice reads from the file today (the file's own text order), and what it says after the fix.
const HERO_BEFORE = "Which fraction is equivalent to ? 4 4";
const HERO_AFTER = "Which fraction is equivalent to four fourths?";
const FILE_SAYS = "Which fraction is equivalent to ? 4 4 A 2 1 B 2 2 C 4 1 D 4 2";
const FIXED_SAYS = "Which fraction is equivalent to four fourths? A, two over one. B, two halves. C, four over one. D, four halves.";

test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
});

test("nothing speaks until a button is pressed", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1500);
  expect(await spoken(page)).toEqual([]);
});

test("keyboard only: skip link, the fraction, both play buttons, a reel tile, then the way to /fix", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toHaveText("Skip to main content");

  await tabTo(page, "hear-fraction");
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page), { timeout: 10_000 }).toEqual([HERO_BEFORE, HERO_AFTER]);

  await tabTo(page, "hear-file");
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page)).toEqual([HERO_BEFORE, HERO_AFTER, FILE_SAYS]);

  await tabTo(page, "hear-fixed");
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page)).toEqual([HERO_BEFORE, HERO_AFTER, FILE_SAYS, FIXED_SAYS]);

  await tabTo(page, "reel-tile", 40);
  await page.keyboard.press("Enter");
  await expect.poll(async () => (await spoken(page)).length).toBe(5);

  await tabTo(page, "fix-cta", 40);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/fix\/$/);
});

test("fast tabbing through Question 16 reaches both play buttons and never leaves the focus off the screen", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.waitForTimeout(1500);
  await tabTo(page, "show-fix", 8);
  await tabTo(page, "hear-file", 1);
  await tabTo(page, "hear-fixed", 1);
  await page.keyboard.press("Tab"); // the link in the next section, while the scene is still gliding
  await page.waitForTimeout(2500);
  await expect(page.locator(":focus")).toHaveText("How I counted");
  await expect(page.locator(":focus")).toBeInViewport();
});

test("on a phone the fraction still plays and Question 16 is one scene that can be heard", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByTestId("hear-fraction-narrow").click();
  await expect.poll(() => spoken(page), { timeout: 10_000 }).toEqual([HERO_BEFORE, HERO_AFTER]);
  await expect(page.locator(".qs-pin")).toHaveAttribute("data-part", "file");
  await page.getByTestId("show-fix").click();
  await expect(page.locator(".qs-pin")).toHaveAttribute("data-part", "fixed");
  await page.getByTestId("hear-fixed").click({ timeout: 15_000 });
  await expect.poll(async () => (await spoken(page)).at(-1)).toBe(FIXED_SAYS);
});

const SEEN = "What you see";
const FILE = "What the PDF gives a screen reader";
const FIXED = "After Read It Over";
const ROWS = { file: ["A 2 1", "B 2 2", "C 4 1", "D 4 2"], fixed: ["A two over one", "B two halves", "C four over one", "D four halves"] };
const flat = (texts: string[]) => texts.map((t) => t.replace(/\s+/g, " ").trim());

/** Boxes of the visible parts of the scene, and what is clipped away. */
function sceneBoxes(page: Page) {
  return page.evaluate(() => {
    const box = (el: Element | Range) => { const r = el.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom }; };
    const all = (s: string) => [...document.querySelectorAll(s)];
    return {
      seen: all(".qp-seen .qp-band").map(box), file: all(".qp-file .qp-band").map(box), fixed: all(".qp-fixed .qp-band").map(box),
      // the words themselves, not their full-width rows
      words: all(".qs-title, .qs-do > *, .qp-label, .qp-stem > *, .qp-row > *, .qp-note").filter((el) => el.getClientRects().length).map((el) => {
        const range = document.createRange(); range.selectNodeContents(el);
        return { ...box(range), text: el.textContent?.trim().slice(0, 40) };
      }),
      hidden: all(".qp-fixed .qp-band").map((el) => /inset\([^)]*\b100%/.test(getComputedStyle(el).clipPath)),
      // whole = nothing at all cut off the row
      whole: all(".qp-fixed .qp-band").map((el) => /^(none|inset\(0(px|%)?( 0(px|%)?)*\))$/.test(getComputedStyle(el).clipPath)),
      sideways: document.documentElement.scrollWidth - innerWidth,
    };
  });
}

for (const [width, height] of [[375, 812], [1440, 900], [2560, 1440]]) {
  test(`Question 16 fits one ${width}x${height} screen, its rows line up, and a press fixes it in place`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/");
    await page.waitForTimeout(1500);
    await page.evaluate(() => window.scrollTo(0, document.querySelector(".qs")!.getBoundingClientRect().top + scrollY));
    await page.waitForTimeout(1000);
    const pin = page.locator(".qs-pin");
    await expect(pin).toHaveAttribute("data-part", "file");
    await expect(page.getByRole("group", { name: SEEN }).locator("mfrac")).toHaveCount(5);
    const file = page.getByRole("group", { name: FILE });
    expect(flat(await file.locator("p").allInnerTexts())).toEqual(["Which fraction is equivalent to ? 4 4", "The fractions are gone. Just loose numbers."]);
    expect(flat(await file.locator("li").allInnerTexts())).toEqual(ROWS.file);

    const before = await sceneBoxes(page);
    expect(before.hidden).toEqual(Array(7).fill(true));
    expect(before.sideways).toBeLessThanOrEqual(0);
    expect(before.words.filter((w) => w.l < 0 || w.r > width || w.t < 0 || w.b > height), "words off the screen").toEqual([]);
    // the fixed rows lie exactly on the file's rows; beside each other, the printed rows are level with both
    const tops = (rows: { t: number }[]) => rows.map((r) => Math.round(r.t));
    expect(tops(before.fixed)).toEqual(tops(before.file));
    if (width > height) expect(tops(before.seen)).toEqual(tops(before.file));

    const y = await page.evaluate(() => scrollY);
    await page.getByTestId("show-fix").click();
    await expect(pin).toHaveAttribute("data-part", "fixed");
    await expect.poll(async () => (await sceneBoxes(page)).whole).toEqual(Array(7).fill(true));
    const fixed = page.getByRole("group", { name: FIXED });
    expect(flat(await fixed.locator("li").allInnerTexts())).toEqual(ROWS.fixed);
    expect(flat(await fixed.locator("p").allInnerTexts())[0]).toBe("Which fraction is equivalent to four fourths?");
    expect(await page.evaluate(() => scrollY)).toBe(y);
    await page.getByTestId("show-fix").click();
    await expect(pin).toHaveAttribute("data-part", "file");
  });
}

/** The printed fractions of the question, top to bottom: none may touch the next. */
const fractionGaps = (page: Page) => page.evaluate(() => {
  const r = [...document.querySelectorAll(".qp-seen mfrac")].map((el) => el.getBoundingClientRect());
  return r.slice(1).map((b, i) => b.top - r[i].bottom);
});

test("on a short phone scrolling never changes Question 16 by itself; the button does", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/");
  await expect(page.locator(".qs")).toHaveAttribute("data-short", "true");
  const top = () => page.evaluate(() => document.querySelector(".qs")!.getBoundingClientRect().top + scrollY);
  const pin = page.locator(".qs-pin");
  for (const more of [0, 100, 200]) {
    await page.evaluate((y) => window.scrollTo(0, y), (await top()) + more);
    await page.waitForTimeout(700);
    await expect(pin).toHaveAttribute("data-part", "file");
  }
  expect(Math.min(...(await fractionGaps(page)))).toBeGreaterThan(0);
  await expect(page.getByTestId("show-fix")).toHaveText(/Show the fix/);
  await page.getByTestId("show-fix").click();
  await expect.poll(async () => (await sceneBoxes(page)).whole).toEqual(Array(7).fill(true));
});

test("Question 16 starts broken again after you scroll up and away from it", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.evaluate(() => window.scrollTo(0, document.querySelector(".qs")!.getBoundingClientRect().top + scrollY));
  await page.getByTestId("show-fix").click();
  await expect(page.locator(".qs-pin")).toHaveAttribute("data-part", "fixed");
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect(page.locator(".qs-pin")).toHaveAttribute("data-part", "file");
});

test("reduced motion on a phone: the printed fractions keep clear of each other", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const height of [667, 812]) {
    await page.setViewportSize({ width: 375, height });
    await page.goto("/");
    expect(Math.min(...(await fractionGaps(page)))).toBeGreaterThan(0);
  }
});

test("one clean headline for screen readers, and the question is real MathML", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("h1")).toHaveCount(1);
  await expect(page.locator("h1")).toHaveText("Math you can hear.");
  expect(await page.locator("main math mfrac").count()).toBeGreaterThanOrEqual(5);
  await expect(page.locator("main")).not.toContainText("4? 4");
});

test("reduced motion: the page is finished and still, nothing pinned", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  // all three states of Question 16 at once, side by side, none covered or cut
  for (const name of [SEEN, FILE, FIXED]) await expect(page.getByRole("group", { name })).toBeVisible();
  const { seen, file, fixed, whole } = await sceneBoxes(page);
  expect(whole).toEqual(Array(7).fill(true));
  expect(seen[0].r).toBeLessThanOrEqual(file[0].l + 1);
  expect(file[0].r).toBeLessThanOrEqual(fixed[0].l + 1);
  await expect(page.getByTestId("show-fix")).toBeHidden();
  await expect(page.locator(".pin-spacer")).toHaveCount(0);
});
