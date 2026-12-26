import { expect, type Page } from "@playwright/test";
import { spoken, stubSpeech, tabKey, tabTo, test } from "./helpers";

// Home is three plain screens. What the computer's voice reads from the file today (the file's own text order), and what
// it says after the fix.
const FILE_SAYS = "Which fraction is equivalent to ? 4 4 A 2 1 B 2 2 C 4 1 D 4 2";
const FIXED_SAYS = "Which fraction is equivalent to four fourths? A, two over one. B, two halves. C, four over one. D, four halves.";
const SIZES = [[375, 812], [1440, 900], [2560, 1440]] as const;
const CHANGE_MS = 1000;
const READING_MS = 4100;
/** At this width and under, everything is in one column. */
const PHONE = 1023;
const MAX_WORDS = 90;

const SEEN = "What you see";
const FILE = "The file’s text, as it’s stored";
const FIXED = "After the fix";
const ROWS = { file: ["A 2 1", "B 2 2", "C 4 1", "D 4 2"], fixed: ["A two over one", "B two halves", "C four over one", "D four halves"] };
const flat = (texts: string[]) => texts.map((t) => t.replace(/\s+/g, " ").trim());
const part = (page: Page, want: "file" | "fixed") => expect(page.getByTestId("question")).toHaveAttribute("data-part", want);

test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
});

/** Boxes of the parts of the question, and whether the words of every row are all there (and the loose tiles gone). */
function sceneBoxes(page: Page) {
  return page.evaluate(() => {
    const tenth = (n: number) => Math.round(n * 10) / 10; // Firefox works in sixtieths of a pixel and may give one more or less
    const box = (el: Element | Range) => { const r = el.getBoundingClientRect(); return { l: tenth(r.left), t: tenth(r.top), r: tenth(r.right), b: tenth(r.bottom) }; };
    const all = (s: string) => [...document.querySelectorAll(s)];
    return {
      seen: all(".see .row").map(box), file: all(".got .row").map(box),
      controls: all(".qs-do > *").map(box),
      // the words themselves, not their full-width rows
      words: all(".qs-do > *, .lab, .qs .row > *").map((el) => {
        const range = document.createRange(); range.selectNodeContents(el);
        return { ...box(range), text: el.textContent?.trim().slice(0, 40) };
      }),
      whole: all(".got .word").every((el) => { const c = getComputedStyle(el); return c.visibility === "visible" && c.opacity === "1" && /^(none|matrix\(1, 0, 0, 1, 0, 0\))$/.test(c.transform); })
        && all(".got .tiles").every((el) => getComputedStyle(el).visibility === "hidden"),
      sideways: document.documentElement.scrollWidth - innerWidth,
    };
  });
}

/** Space between the printed fractions that sit above one another: none may touch the next. */
const fractionGaps = (page: Page) => page.evaluate(() => {
  const r = [...document.querySelectorAll(".see mfrac")].map((el) => el.getBoundingClientRect());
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
    expect(page3.tall).toBeLessThanOrEqual(width > PHONE ? 3.6 : 3250 / height); // the height of the design, and no more
    expect(page3.wide).toBeLessThanOrEqual(0);
    // on a phone or tablet the worksheet comes after the words and the button
    for (const el of [page.locator("h1"), page.getByTestId("try-sample"), ...(width > PHONE ? [page.getByTestId("hero-card")] : [])]) {
      const b = (await el.boundingBox())!;
      expect(b.y).toBeGreaterThan(0);
      expect(b.y + b.height).toBeLessThanOrEqual(height);
    }
  });
}

for (const [width, height] of SIZES) {
  test(`Question 16 at ${width}x${height}: its rows line up, and a press fixes it in place`, async ({ page }) => {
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
    expect(before.words.filter((w) => w.l < 0 || w.r > width || (width > PHONE && (w.t < 0 || w.b > height))), "words off the screen").toEqual([]);
    // beside each other, the printed rows are level with the file's rows
    const tops = (rows: { t: number }[]) => rows.map((r) => Math.round(r.t));
    if (width > height) tops(before.seen).forEach((t, i) => expect(Math.abs(t - tops(before.file)[i])).toBeLessThanOrEqual(1));
    expect(Math.min(...(await fractionGaps(page)))).toBeGreaterThan(2);

    const y = await page.evaluate(() => scrollY);
    const icon = () => page.getByTestId("show-fix").locator("path").getAttribute("d");
    const arrow = await icon();
    await page.getByTestId("show-fix").click();
    await part(page, "fixed");
    await expect.poll(async () => (await sceneBoxes(page)).whole).toBe(true);
    const fixed = page.getByRole("group", { name: FIXED });
    expect(flat(await fixed.locator("li").allInnerTexts())).toEqual(ROWS.fixed);
    expect(flat(await fixed.locator("p").allInnerTexts())).toEqual(["Which fraction is equivalent to four fourths?"]);
    await expect(page.getByRole("group", { name: FILE })).toHaveCount(0);
    await page.mouse.move(2, height / 2); // off the button, which lifts a little under the pointer
    if (width > PHONE) expect(await page.evaluate(() => scrollY)).toBe(y);
    // on a phone the card that changes is under the buttons: the press brings all of it on screen
    else await expect.poll(async () => (await sceneBoxes(page)).words.filter((w) => w.t < 0 || w.b > height).map((w) => w.text)).toEqual([]);
    // nothing else moved: every box is where it was on the page
    const onPage = async (part: "controls" | "seen" | "file") => {
      const boxes = (await sceneBoxes(page))[part];
      const by = (await page.evaluate(() => scrollY)) - y;
      return boxes.map((r) => [r.l, r.t + by, r.r, r.b + by].map((n) => Math.round(n)));
    };
    for (const part of ["controls", "seen", "file"] as const)
      await expect.poll(() => onPage(part)).toEqual(before[part].map((r) => [r.l, r.t, r.r, r.b].map((n) => Math.round(n))));
    await expect(page.getByTestId("show-fix")).toHaveText("Show it broken");
    expect(await icon(), "the way back has its own icon").not.toBe(arrow); // its size and place are measured just above
    await page.getByTestId("show-fix").click();
    await part(page, "file");
  });
}

test("the change is row by row and over in about one second", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByTestId("show-fix").scrollIntoViewIfNeeded();
  await page.getByTestId("show-fix").click();
  const rows = await page.locator(".got .slot").evaluateAll((els) => els.map((el) => {
    const t = el.getAnimations({ subtree: true }).map((a) => a.effect!.getComputedTiming());
    return { from: Math.min(...t.map((x) => Number(x.delay))), to: Math.max(...t.map((x) => Number(x.endTime))) };
  }));
  expect(rows).toHaveLength(5);
  for (let i = 1; i < rows.length; i++) {
    expect(rows[i].from).toBeGreaterThan(rows[i - 1].from); // top row first
    expect(rows[i].to).toBeGreaterThan(rows[i - 1].to);
  }
  expect(Math.max(...rows.map((r) => r.to))).toBeLessThanOrEqual(CHANGE_MS + 100);
});

test("the reading plays once, in about four seconds, then nothing on home moves", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const moving = () => page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running").map((a) => ({ end: Number(a.effect!.getComputedTiming().endTime), where: (a.effect as KeyframeEffect).target?.closest(".stage") ? "stage" : (a.effect as KeyframeEffect).target?.className })));
  const reading = await moving();
  expect(reading.length).toBeGreaterThan(0);
  expect(reading.filter((a) => a.where !== "stage")).toEqual([]);
  expect(Math.max(...reading.map((a) => a.end))).toBeLessThanOrEqual(READING_MS); // a loop would be endless
  await expect.poll(moving, { timeout: 15_000 }).toEqual([]);
  // it ends in the finished state: every fraction marked, every word there
  expect(await page.locator(".stage .say").evaluateAll((els) => els.map((el) => getComputedStyle(el).opacity))).toEqual(["1", "1", "1", "1", "1"]);
  await page.mouse.move(5, 450); // the margin: nothing to hover
  for (let i = 0; i < 8; i++) {
    await page.mouse.wheel(0, 400);
    await page.waitForTimeout(60);
    expect(await moving()).toEqual([]);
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
    })).observe(document.querySelector(".got")!, { subtree: true, attributeFilter: ["data-on"] });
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
  await expect(page.locator('.got [data-on="true"]')).toHaveCount(0);
});

test("keyboard only: skip link, the sample button, the fix, the voice, then your own PDF", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.keyboard.press(tabKey(page));
  await expect(page.locator(":focus")).toHaveText("Skip to main content");
  await expect(page.locator(":focus")).toBeInViewport({ ratio: 1 });
  await tabTo(page, "try-sample", 5);
  await tabTo(page, "own-link", 1);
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
  // what the app does, and no promise about what a student's own program passes on (docs/evidence/WHAT-THE-BROWSER-HANDS-OVER.md)
  await expect(page.locator(".hero .lead")).toHaveText("Helps teachers write the math into worksheet PDFs as words, for blind and low-vision students.");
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
  expect(await page.evaluate(() => document.getAnimations().filter((a) => a.playState !== "finished").length)).toBe(0); // the worksheet is already read
  await page.getByTestId("show-fix").click();
  expect((await sceneBoxes(page)).whole).toBe(true);
});

test(`few words: at most ${MAX_WORDS} on home outside the question itself`, async ({ page }) => {
  await page.goto("/");
  const words = await page.evaluate(() => {
    const seen = document.querySelector("main")!.cloneNode(true) as HTMLElement;
    seen.querySelectorAll(".see, .got, .stage, .sr-only, .note, input").forEach((el) => el.remove());
    return (seen.textContent ?? "").split(/\s+/).filter((w) => /[\p{L}\d]/u.test(w)).length;
  });
  expect(words).toBeGreaterThan(20);
  expect(words).toBeLessThanOrEqual(MAX_WORDS);
});

test("Use your own PDF goes to the last screen, and a press anywhere on its card opens the file picker", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByTestId("own-link").click();
  await expect(page.getByTestId("choose-own")).toBeInViewport();
  const opened = page.waitForEvent("filechooser", { timeout: 15_000 });
  await page.waitForTimeout(100);
  await page.locator(".drop p").click();
  await opened;
});

for (const width of [870, 1024, 1180, 1440]) {
  test(`the big words stay whole inside the peach at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 768 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    const cut = await page.evaluate(() => {
      const stage = document.querySelector(".stage")!.getBoundingClientRect();
      return [...document.querySelectorAll(".stage .say, .stage .whole")].filter((el) => { const r = el.getBoundingClientRect(); return r.right > stage.right || r.top < stage.top; }).map((el) => el.textContent);
    });
    expect(cut).toEqual([]);
  });
}

for (const width of [375, 1440]) {
  test(`what VoiceOver gave shows with the fixed side of Question 16 only, and moves nothing at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    const line = page.getByTestId("q16-checked");
    const choose = () => page.locator("#own").getByRole("button").first().evaluate((e) => Math.round(e.getBoundingClientRect().top + window.scrollY));
    await expect(line).toBeHidden();
    const before = await choose();
    await page.getByTestId("show-fix").click();
    await expect(line).toBeVisible();
    await expect(line).toHaveText("Checked in Preview: VoiceOver gives “four fourths”.");
    expect(await choose()).toBe(before);
    await page.getByTestId("show-fix").click();
    await expect(line).toBeHidden();
  });
}
