import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { forceFirstCantTell, spoken, stubSpeech, tabTo, test } from "./helpers";

// A worksheet with more than one page, and the files a teacher drops by mistake. The PDFs come from tests/fixtures/make.py.
const fixture = (name: string) => path.resolve(__dirname, "../fixtures", name);
const drop = (page: Page, name: string) => page.getByTestId("file-input").setInputFiles(fixture(name));

async function axe(page: Page) {
  await expect.poll(() => page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running" && a.effect?.getComputedTiming().iterations !== Infinity).length), { timeout: 10_000 }).toBe(0);
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

for (const width of [375, 1440]) {
  test(`three pages, the middle one a picture: counted, said, never skipped quietly (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await stubSpeech(page);
    await page.goto("/fix/");
    await drop(page, "mixed.pdf");

    await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
    await expect(page.getByRole("progressbar", { name: "Pages read" })).toHaveAttribute("aria-valuenow", "3");
    await expect(page.getByTestId("headline")).toHaveText("I found 10 pieces of math.");
    const card = page.getByTestId("picture-only");
    await expect(card).toHaveCount(1);
    await expect(card).toContainText("This page is a picture.");
    await expect(card).toContainText("I could not read it.");
    await expect(page.locator('.pl-leaf[data-leaf="2"]')).toHaveAttribute("data-state", "picture");
    await expect(page.getByTestId("note-picture")).toContainText("Page 2 is a picture. I could not read it.");
    expect(await axe(page)).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);

    // the voice says it too, between page 1 and page 3: start from the picture page
    await page.locator('.pl-leaf[data-leaf="2"]').evaluate((el) => window.scrollTo(0, window.scrollY + el.getBoundingClientRect().top - 150));
    await page.waitForTimeout(600);
    await page.getByTestId(width < 1024 ? "play-dock" : "play").click();
    await expect.poll(async () => (await spoken(page))[0]).toBe("Page 2 is a picture. I could not read it.");
    await expect.poll(async () => (await spoken(page)).length, { timeout: 15_000 }).toBeGreaterThan(1);

    // and so does the web copy
    const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
    expect(fs.readFileSync((await web.path())!, "utf8")).toContain("Page 2 is a picture. I could not read it.");
  });
}

test("math printed too close for a finger: big buttons under the page, and a tap on the paper finds the nearest (375px)", async ({ browser }) => {
  const page = await (await browser.newContext({ viewport: { width: 375, height: 900 }, hasTouch: true })).newPage();
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "crowded.pdf");
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 90_000 });
  const taps = page.getByTestId("crowded-math").getByRole("button");
  await expect(taps).toHaveCount(await page.locator("[data-box]").count());
  expect(await taps.count()).toBeGreaterThanOrEqual(6);
  for (const b of await taps.all()) {
    const box = (await b.boundingBox())!;
    expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(44);
  }
  expect(await axe(page)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);

  const marks = page.locator("[data-box]").nth(2);
  await marks.scrollIntoViewIfNeeded();
  const at = (await marks.boundingBox())!;
  await page.touchscreen.tap(at.x + at.width / 2, at.y + at.height / 2);
  const onPaper = await expect.poll(async () => (await spoken(page)).at(-1)).toContain("equals").then(() => spoken(page));
  await taps.nth(2).tap();
  await expect.poll(async () => (await spoken(page)).length).toBeGreaterThan(onPaper.length);
  expect((await spoken(page)).at(-1)).toBe(onPaper.at(-1)); // the same math, both ways
  await page.context().close();
});

test("while the voice plays I can scroll to the finish and it does not pull me back", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await page.getByTestId("play").click();
  await expect.poll(async () => (await spoken(page)).length, { timeout: 15_000 }).toBeGreaterThan(1);
  const again = page.getByTestId("again");
  await page.mouse.move(900, 500);
  for (let i = 0; i < 60 && !(await again.isVisible() && (await again.boundingBox())!.y < 800); i++) await page.mouse.wheel(0, 400);
  const heard = (await spoken(page)).length;
  await expect.poll(async () => (await spoken(page)).length, { timeout: 15_000 }).toBeGreaterThan(heard + 1); // still reading
  await expect(again).toBeInViewport();
  await again.click();
  await expect(page.getByTestId("choose")).toBeVisible();
});

test("keyboard only on a longer file: jump to what I can't tell, type the words, hear them, and they are in the PDF (SAMPLE: first reading forced)", async ({ page }) => {
  await forceFirstCantTell(page);
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await expect(page.getByTestId("headline")).toBeFocused();

  const left = await page.getByTestId("need").count();
  expect(left).toBeGreaterThan(0);
  await tabTo(page, "jump-needs", 6);
  await page.keyboard.press("Enter");
  await expect(page.locator("#pl-needs-title")).toBeFocused();
  await expect(page.getByTestId("need").first().locator("img")).toBeVisible(); // the marks, cut from the page

  for (let i = 0; i < left; i++) {
    await tabTo(page, "type-answer", 8);
    await page.keyboard.type(`zebra words ${i + 1}`);
    await tabTo(page, "hear-typed", 1);
    await page.keyboard.press("Enter");
    await expect.poll(async () => (await spoken(page)).at(-1)).toBe(`zebra words ${i + 1}`);
    await tabTo(page, "done-typed", 1);
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("need").nth(i)).toContainText(`It will say: zebra words ${i + 1}`);
  }
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  await tabTo(page, "download-pdf", 30);
  const [pdf] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
  const bytes = fs.readFileSync((await pdf.path())!);
  for (let i = 0; i < left; i++) expect(bytes.includes(Buffer.from(`zebra words ${i + 1}`))).toBe(true);
});

/** Where a page lands when the page glides down to it (Player.tsx LAND_MARGIN_PX). */
const LANDED_PX = 20;

/** How far a page's label sits from the top of the screen. */
const labelTop = (page: Page, n: number) => page.locator(`#pl-page-${n}`).evaluate((el) => el.getBoundingClientRect().top);

for (const [width, reducedMotion] of [[375, "no-preference"], [1440, "no-preference"], [1440, "reduce"]] as const) {
  test(`a test with a cover: the first page with math comes to me, and Play starts there (${width}px, motion ${reducedMotion})`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion });
    await stubSpeech(page);
    await page.goto("/fix/");
    await drop(page, "cover.pdf");
    await expect(page.getByTestId("page-counter")).toContainText("Read 5 of 5 pages", { timeout: 90_000 });
    // gliding down, the header slides away and the page lands near the top, the end of the page before it out of view
    await expect.poll(async () => Math.abs((await labelTop(page, 4)) - LANDED_PX), { timeout: 5_000 }).toBeLessThan(6);
    await expect(page.getByTestId("result-status")).toContainText("The first is on page 4.");
    await expect(page.getByTestId("headline")).toBeFocused(); // the eye moved, the keyboard did not
    await expect(page.locator('.pl-leaf[data-state="picture"]')).toHaveCount(1); // still there, still listed
    await expect(page.getByTestId("note-picture")).toContainText("Page 3 is a picture.");

    await page.getByTestId(width < 1024 ? "play-dock" : "play").click();
    await expect.poll(async () => (await spoken(page)).length, { timeout: 15_000 }).toBeGreaterThan(0);
    const first = (await spoken(page))[0];
    expect(first).not.toMatch(/Practice Test|Directions|picture/);
    // the header stays off the words being read, on every width
    await expect(page.locator(".site-head")).not.toBeInViewport();

    // back up to the cover: it reads the cover when that is what I am looking at
    await page.getByTestId(width < 1024 ? "play-dock" : "play").click();
    await page.getByTestId(width < 1024 ? "mode-today-dock" : "mode-today-side").click(); // a paused voice is let go
    // the way a person goes up, in many small turns: a jump by script during the glide's 1.2 s does not count as theirs, and
    // Chromium cuts one huge turn short when the page is still settling under it
    for (let turn = 0; turn < 15; turn++) {
      await page.mouse.wheel(0, -600);
      await page.waitForTimeout(40);
    }
    await expect.poll(() => page.evaluate(() => scrollY)).toBe(0);
    await page.waitForTimeout(500);
    const heard = (await spoken(page)).length;
    await page.getByTestId(width < 1024 ? "play-dock" : "play").click();
    await expect.poll(async () => (await spoken(page))[heard], { timeout: 15_000 }).toContain("Practice Test");
  });
}

test("Home during the glide to the first math goes to the top and stays there", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "cover.pdf");
  await page.waitForFunction(() => window.scrollY > 40, undefined, { polling: "raf", timeout: 90_000 }); // gliding
  await page.keyboard.press("Home");
  await page.waitForTimeout(1500); // longer than the glide
  expect(await page.evaluate(() => window.scrollY)).toBeLessThan(5);
});

test("the page map: one mark per page, one Tab stop, arrows move, a press takes me there", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "cover.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 5 of 5 pages", { timeout: 90_000 });
  const map = page.getByTestId("map");
  const marks = map.getByRole("button");
  await expect(marks).toHaveCount(5);
  await expect(map.locator('[data-kind="picture"][data-mark="3"]')).toHaveCount(1);
  await expect(map.locator('button[data-kind="math"]')).toHaveCount(2);
  await expect(marks.nth(3)).toHaveAttribute("aria-current", "true"); // it landed on page 4
  await expect(map).toBeInViewport({ ratio: 1 });

  await expect(map.locator('button[tabindex="0"]')).toHaveCount(1);
  await marks.nth(3).focus();
  await page.keyboard.press("ArrowLeft");
  await expect(marks.nth(2)).toBeFocused();
  await page.keyboard.press("Home");
  await expect(marks.nth(0)).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#pl-page-1")).toBeFocused();
  await expect.poll(async () => Math.abs((await labelTop(page, 1)) - 120)).toBeLessThan(60); // the top of the file
  await expect(marks.nth(0)).toHaveAttribute("aria-current", "true");
  await marks.nth(2).click();
  await expect.poll(async () => Math.abs((await labelTop(page, 3)) - LANDED_PX)).toBeLessThan(6);
});

test("the page map on a phone: Pages opens it by the thumb, a tap goes there and closes it", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  const page = await context.newPage();
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "cover.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 5 of 5 pages", { timeout: 90_000 });
  await page.waitForTimeout(1300);
  const open = page.getByTestId("open-map");
  await open.tap();
  const map = page.getByTestId("map-dock");
  await expect(map.getByRole("button")).toHaveCount(5);
  await expect(map).toBeInViewport({ ratio: 1 });
  for (const b of await map.getByRole("button").all()) {
    const box = (await b.boundingBox())!;
    expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(44);
  }
  await page.keyboard.press("Escape");
  await expect(map).toHaveCount(0);
  await expect(open).toBeFocused();
  await open.tap();
  await map.getByRole("button", { name: "Page 3, a picture, check by hand" }).tap();
  await expect(map).toHaveCount(0);
  await expect.poll(async () => Math.abs((await labelTop(page, 3)) - 120)).toBeLessThan(6);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBe(0);
  await context.close();
});

test("the page map on a phone held sideways (844x390): the page I tap is the page it marks", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true });
  const page = await context.newPage();
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "cover.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 5 of 5 pages", { timeout: 90_000 });
  await page.waitForTimeout(1300);
  const open = page.getByTestId("open-map");
  await open.tap();
  await page.getByTestId("map-dock").getByRole("button", { name: /^Page 3,/ }).tap();
  await expect.poll(async () => Math.abs((await labelTop(page, 3)) - 120)).toBeLessThan(6);
  await open.tap();
  await expect(page.getByTestId("map-dock").locator("[aria-current]")).toHaveAccessibleName(/^Page 3,/);
  await context.close();
});

test("a thumb does all of it at 390: land on the math, answer, both sentences, the fraction setting, save (SAMPLE: first reading forced)", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, acceptDownloads: true });
  const page = await context.newPage();
  await forceFirstCantTell(page);
  await stubSpeech(page);
  /** Every button, link and field on the screen right now is big enough for a thumb. The marks on the paper have their own big buttons. */
  const small = () =>
    page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>(".pl-more button, .pl-more textarea, .pl-more .pl-style-opt, .pl-side button, .pl-dock button")]
        .map((el) => ({ el, box: el.getBoundingClientRect() }))
        .filter(({ box }) => box.width > 0 && (box.width < 44 || box.height < 43.5 || box.right > innerWidth + 0.5 || box.left < -0.5))
        .map(({ el, box }) => `${el.dataset.testid ?? el.textContent} ${Math.round(box.width)}x${Math.round(box.height)}`),
    );
  await page.goto("/fix/");
  await drop(page, "cover.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 5 of 5 pages", { timeout: 90_000 });
  await page.waitForTimeout(1300);
  expect(await small()).toEqual([]);

  await page.getByTestId("open-map").tap();
  await page.getByTestId("map-dock").getByRole("button", { name: /can't tell/ }).first().tap();
  // landed on the math, the top of the page is out of sight: what I found, and the way to the open ones, sit over the play button
  await expect(page.getByTestId("dock-found")).toHaveText("10 found. Answer the 2 I can't tell");
  await expect(page.getByTestId("count")).toHaveText(/^10 pieces found, 2 can't tell, 8 put into words, 8 in the fixed PDF/); // the same numbers as the finish
  await page.getByTestId("dock-needs").tap();
  const need = page.getByTestId("need").first();
  await expect(need).toBeInViewport();
  await need.getByTestId("type-answer").tap();
  await need.getByTestId("type-answer").fill("three out of four");
  expect(await small()).toEqual([]);
  await need.getByTestId("done-typed").tap();
  await expect(page.getByTestId("says-now")).toContainText("three out of four");
  const [said, now] = await Promise.all(["said-before", "says-now"].map(async (id) => (await page.getByTestId(id).boundingBox())!));
  expect(now.y).toBeGreaterThan(said.y + said.height); // one above the other on a phone

  await page.getByTestId("style-over").tap();
  await expect(page.getByTestId("style-over")).toBeChecked();
  await expect(page.getByTestId("says-now")).toContainText("three out of four", { timeout: 60_000 }); // words I typed stay
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  expect(await small()).toEqual([]);
  const [pdf] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").tap()]);
  expect(fs.readFileSync((await pdf.path())!).includes(Buffer.from("three out of four"))).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBe(0);
  await context.close();
});

test("I scrolled while it was reading: the page stays where I put it", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "cover.pdf");
  await expect(page.locator(".pl-leaf")).toHaveCount(5, { timeout: 30_000 });
  await page.mouse.move(1000, 500);
  await page.mouse.wheel(0, 300);
  await expect(page.getByTestId("page-counter")).toContainText("Read 5 of 5 pages", { timeout: 90_000 });
  await page.waitForTimeout(1500);
  const y = await page.evaluate(() => window.scrollY);
  expect(y).toBeGreaterThan(40);
  expect(y).toBeLessThan(420);
});

/** Drops a file on the open page, the way a teacher does with a second worksheet. */
async function dropOver(page: Page, name: string) {
  await page.evaluate(([b64, n]) => {
    const dt = new DataTransfer();
    dt.items.add(new File([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], n, { type: "application/pdf" }));
    window.dispatchEvent(new DragEvent("drop", { dataTransfer: dt, bubbles: true, cancelable: true }));
  }, [fs.readFileSync(fixture(name)).toString("base64"), name]);
}

test("two files in a row: words typed for the first never reach the second, even typed while it opens (SAMPLE: first reading forced)", async ({ page }) => {
  await forceFirstCantTell(page);
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });

  // the second file is slow to come off the disk, so the first one is still there to be answered
  await page.evaluate(() => {
    const real = File.prototype.arrayBuffer;
    File.prototype.arrayBuffer = async function () {
      await new Promise((r) => setTimeout(r, 2500));
      return real.call(this);
    };
  });
  await dropOver(page, "crowded.pdf");
  await page.getByTestId("type-answer").first().fill("zebra words");
  await page.getByTestId("done-typed").first().click();
  await expect(page.getByTestId("need").first()).toContainText("It will say: zebra words");
  await expect(page.getByTestId("need").first()).toBeFocused(); // the button went away; the keyboard did not

  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 60_000 });
  await expect(page.locator(".pl-file")).toHaveText("crowded.pdf");
  await expect(page.getByTestId("need").first()).toContainText("Can't tell, page 1");
  await expect(page.locator("body")).not.toContainText("zebra words");
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  const [pdf] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  expect(fs.readFileSync((await pdf.path())!).includes(Buffer.from("zebra"))).toBe(false);

  await page.getByTestId("again").click();
  await expect(page.getByTestId("choose")).toBeFocused();
  await expect(page.getByTestId("status")).toHaveText("Ready for another worksheet.");
});

test("a new fraction style while the next file opens: that file still comes, read in the new style", async ({ page }) => {
  // SAMPLE: the second file takes 2.5 s to open inside the page library
  await page.addInitScript(() => {
    const real = Worker.prototype.postMessage;
    let files = 0;
    Worker.prototype.postMessage = function (this: Worker, ...args: unknown[]) {
      const send = () => (real as (...a: unknown[]) => void).apply(this, args);
      if ((args[0] as { action?: string })?.action !== "GetDocRequest" || ++files !== 2) return send();
      (window as unknown as { __slow: boolean }).__slow = true;
      setTimeout(send, 2500);
    };
  });
  await page.goto("/fix/");
  await drop(page, "crowded.pdf");
  await expect(page.getByTestId("page-counter").or(page.getByTestId("headline"))).toContainText("I found 7", { timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  await dropOver(page, "mixed.pdf");
  await page.waitForFunction(() => (window as unknown as { __slow?: boolean }).__slow);
  await page.getByTestId("style-over").check();
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  const bytes = fs.readFileSync((await web.path())!).toString("latin1");
  expect(bytes).toMatch(/ over (two|three|four|five|six|eight)/);
  expect(bytes).not.toMatch(/(halves|thirds|fourths|fifths|sixths|eighths)/);
});

test("the New York page fails to load after I dropped my own file: my file stays", async ({ page }) => {
  await page.route("**/samples/*.pdf", async (route) => {
    await new Promise((r) => setTimeout(r, 4000));
    await route.abort();
  });
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await dropOver(page, "crowded.pdf");
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 90_000 });
  await page.waitForTimeout(4500);
  await expect(page.getByTestId("problem")).toHaveCount(0);
  await expect(page.locator(".pl-file")).toHaveText("crowded.pdf");
});

test("a file that is refused while the New York page is still loading: the refusal stays, no other page appears", async ({ page }) => {
  await page.route("**/samples/*.pdf", async (route) => { // SAMPLE: slow internet
    await new Promise((r) => setTimeout(r, 3000));
    await route.continue();
  });
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await page.evaluate(() => {
    const big = new File([new Uint8Array(26 * 1024 * 1024)], "big.pdf", { type: "application/pdf" });
    const dt = new DataTransfer();
    dt.items.add(big);
    window.dispatchEvent(new DragEvent("drop", { dataTransfer: dt, bubbles: true, cancelable: true }));
  });
  await expect(page.getByTestId("problem")).toContainText("25 MB");
  await page.waitForTimeout(5000);
  await expect(page.getByTestId("problem")).toContainText("25 MB");
  await expect(page.getByTestId("headline")).toHaveCount(0);
});

test("changing my mind while it speaks: the page never keeps the old words, and the card shows what is printed next to the math (SAMPLE: first reading forced)", async ({ page }) => {
  await forceFirstCantTell(page);
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  const mark = page.getByTestId("math-unsure").first();
  const id = await mark.getAttribute("data-id");
  const need = page.locator(`#pl-need-${id}`);
  const picture = need.locator("img");
  await expect(picture).toBeVisible();
  // at least three times what the first version of this card did, which was 1.2 pixels for each point of the page
  const size = await picture.evaluate((i: HTMLImageElement) => ({ shown: i.getBoundingClientRect().width, tall: i.getBoundingClientRect().height, real: i.naturalWidth }));
  const marksPt = await page.locator(`[data-box="${id}"]`).evaluate((el) => (parseFloat((el as HTMLElement).style.height) / 100) * 792);
  expect(size.tall).toBeGreaterThan(3 * 1.2 * marksPt);
  expect(size.real).toBeGreaterThanOrEqual(Math.floor(size.shown));

  // no main button until I type (a guess is never the loud choice), and Enter in an empty box never takes my guess by accident
  await expect(need.locator(".pl-btn")).toHaveCount(0);
  await expect(need.getByTestId("use-guess")).toBeVisible();
  await need.getByTestId("type-answer").press("Enter");
  await expect(need).toContainText("Can't tell");

  await need.getByTestId("type-answer").fill("zebra words that take a good long while to say out loud so I can press change");
  await expect(need.locator(".pl-btn")).toHaveCount(1); // now my words are the one main button
  await expect(need.getByTestId("done-typed")).toHaveClass(/(^| )pl-btn( |$)/);
  await need.getByTestId("done-typed").click();
  const same = page.locator(`[data-id="${id}"]`).first();
  await same.evaluate((el: HTMLElement) => el.click());
  // too long for one clear line on the paper, so they are in the caption, not over the print
  await expect(page.getByTestId("caption")).toContainText("zebra words");
  await need.getByRole("button", { name: "Change" }).evaluate((el: HTMLElement) => el.click());
  await expect(page.locator(".pl-bubble")).toHaveCount(0);
  await expect(page.getByTestId("caption").filter({ hasText: "zebra words" })).toHaveCount(0);
});

test("a page that hangs in one file does not take the next file down with it", async ({ page }) => {
  // SAMPLE: the first file's pages never come back
  await page.route("**/engine-worker.js", async (route) => {
    const res = await route.fetch();
    const code = await res.text();
    const hook = 'if (cmd === "readPage") {';
    expect(code).toContain(hook);
    await route.fulfill({ response: res, body: code.replace(hook, `${hook} if (msg.doc === 1) await new Promise(() => {});`) });
  });
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Reading page 1 of 3", { timeout: 90_000 });
  await dropOver(page, "crowded.pdf");
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
});

test("a Can't tell nobody answered is never called fixed: on the page, out loud, and in the web copy (SAMPLE: first reading forced)", async ({ page }) => {
  await forceFirstCantTell(page);
  await stubSpeech(page);
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  const mark = page.getByTestId("math-unsure").first();
  await mark.click();
  await expect(page.locator(".pl-bubble-tag").first()).toHaveText("can't tell yet");
  await expect(page.getByTestId("caption").locator(".pl-caption-tag")).toHaveText("Can't tell yet");
  await expect.poll(async () => (await spoken(page)).at(-1)).toMatch(/^I can't tell yet\. The file says: /);
  const save = async () => {
    const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
    return fs.readFileSync((await web.path())!, "utf8");
  };
  const left = await page.getByTestId("need").count();
  expect((await save()).split("[Math I can't tell.").length - 1).toBe(left);

  // typed words are said as typed, and Enter does not go inside a shape I was not sure of
  const id = await mark.getAttribute("data-id");
  await page.locator(`#pl-need-${id}`).getByTestId("type-answer").fill("zebra words");
  await page.locator(`#pl-need-${id}`).getByTestId("done-typed").click();
  const button = page.locator(`button[data-id="${id}"]`);
  await expect(button).toHaveAttribute("aria-label", "Math: zebra words");
  await button.focus();
  await page.keyboard.press("Enter");
  await expect.poll(async () => (await spoken(page)).at(-1)).toBe("zebra words");
  await expect(page.locator(".pl-part")).toHaveCount(0);
  expect((await save()).split("[Math I can't tell.").length - 1).toBe(left - 1);
});

/** SAMPLE: changes one line of the reader's worker, so a test can have a page or a failure no small file here has. */
async function hookReader(page: Page, ...swaps: [find: string, put: string][]) {
  await page.route("**/engine-worker.js", async (route) => {
    const res = await route.fetch();
    let code = await res.text();
    for (const [find, put] of swaps) {
      expect(code).toContain(find);
      code = code.replace(find, put);
    }
    await route.fulfill({ response: res, body: code });
  });
}
const PAGE_RESULT = "return { ...JSON.parse(out), page: msg.page, engineSha };";

test("a file whose own reading tags have no room for the math: I never claim what it said, and the web copy leads (SAMPLE: every page tagged)", async ({ page }) => {
  // the reader and the writer both say every page has its own tags, the way they do for a real tagged file
  await hookReader(
    page,
    [PAGE_RESULT, "const was = JSON.parse(out); return { ...was, facts: { ...was.facts, tagged: true }, page: msg.page, engineSha };"],
    ["report: JSON.parse(pair.get(1)), engineSha };", "report: { ...JSON.parse(pair.get(1)), formulas_written: [], pages_already_tagged: [1, 2, 3] }, engineSha }; console.log('SAMPLE written');"],
  );
  const written = page.waitForEvent("console", { predicate: (m) => m.text() === "SAMPLE written", timeout: 90_000 });
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await written; // the finish must stay the same once the writer has reported
  await page.waitForTimeout(500);
  await expect(page.locator("main")).toContainText("This PDF came with its own reading tags, and I found no safe place in them for the math, so it goes in a web copy."); // said at Check, not only at the end
  await expect(page.getByTestId("finish").getByTestId("note-tagged").first()).toBeVisible();
  await expect(page.getByTestId("pair")).toHaveCount(0);
  await expect(page.getByTestId("download-pdf")).toHaveCount(0);
  await expect(page.getByTestId("not-every-program")).toHaveCount(0); // no words in the PDF, so no line about them
  await expect(page.getByTestId("download-web")).toBeEnabled();
});

test("the PDF could not be written: the finish says so and leads with the web copy (SAMPLE: writing fails)", async ({ page }) => {
  await hookReader(page, ['if (cmd === "fixOpen") {', 'if (cmd === "fixOpen") { throw new Error("SAMPLE failure");']);
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("finish").getByRole("alert")).toContainText("I couldn't write the fixed PDF.", { timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toHaveCount(0);
  await expect(page.locator("#pl-finish-title")).not.toContainText("in the fixed PDF");
  await expect(page.getByTestId("finish")).not.toContainText("It says now");
  await expect(page.getByTestId("finish")).not.toContainText("The words are in the PDF");
  const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  expect(web.suggestedFilename()).toContain("web copy");
});

test("I can't tell any of the math: the PDF is never called fixed until one is answered (SAMPLE: every piece can't tell)", async ({ page }) => {
  await hookReader(page, [PAGE_RESULT, "const was = JSON.parse(out); return { ...was, readings: was.readings.map((r) => ({ ...r, status: 'cant_tell' })), page: msg.page, engineSha };"]);
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("no-words-yet")).toHaveText("I put no new math words in this PDF. The pieces you answer go in where they fit.", { timeout: 90_000 });
  await expect(page.getByTestId("not-every-program")).toHaveCount(0);
  await expect(page.getByTestId("download-pdf")).toHaveText("Download the PDF"); // nothing in it is fixed
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  await expect(page.getByTestId("saved")).toHaveText("PDF saved, but I put no new math words in it. Check your downloads.");
  await expect(page.getByTestId("status")).toHaveText("PDF saved, but I put no new math words in it. Check your downloads."); // heard, not only seen
  await page.getByTestId("type-answer").first().fill("zebra words");
  await page.getByTestId("done-typed").first().click();
  await expect(page.getByTestId("not-every-program")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId("no-words-yet")).toHaveCount(0);
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  await expect(page.getByTestId("saved")).toHaveText("Fixed PDF saved. Check your downloads.");
  await expect(page.getByTestId("status")).toHaveText("Fixed PDF saved: 1 math piece tagged. Check your downloads.");
});

test("a PDF this site already fixed, dropped again: it already has the words, so it is not called fixed a second time", async ({ page }) => {
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("not-every-program")).toBeVisible({ timeout: 90_000 });
  const [first] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  await expect(page.getByTestId("saved")).toHaveText("Fixed PDF saved. Check your downloads.");
  const buffer = fs.readFileSync(await first.path());
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles({ name: "again.pdf", mimeType: "application/pdf", buffer });
  await expect(page.getByTestId("note-spoken")).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toHaveText("Download the PDF"); // nothing in it is fixed
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  await expect(page.getByTestId("saved")).toHaveText("PDF saved, but I put no new math words in it. Check your downloads.");
  await expect(page.getByTestId("status")).toHaveText("PDF saved, but I put no new math words in it. Check your downloads.");
  // the other fraction style and back: the saved line may come back, but never as "Fixed"
  const lines = page.evaluate(() => new Promise<string[]>((done) => {
    const seen = new Set<string>();
    const look = setInterval(() => seen.add(document.querySelector('[data-testid="saved"]')?.textContent ?? ""), 5);
    setTimeout(() => { clearInterval(look); done([...seen]); }, 12_000);
  }));
  await page.getByTestId("style-over").check();
  await expect(page.getByTestId("fix-wait")).toHaveCount(0, { timeout: 60_000 });
  await page.getByTestId("style-teacher").check();
  expect((await lines).filter((l) => l.startsWith("Fixed"))).toEqual([]);
});

test("a PDF with some words in it already: the note counts the pieces, and never says all of the math has them", async ({ page }) => {
  await page.goto("/fix/");
  await drop(page, "crowded.pdf"); // one piece is left for the teacher
  await expect(page.getByTestId("not-every-program")).toBeVisible({ timeout: 90_000 });
  const [first] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  const buffer = fs.readFileSync(await first.path());
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles({ name: "again.pdf", mimeType: "application/pdf", buffer });
  await expect(page.getByTestId("note-spoken")).toHaveText(/^This PDF already had words for \d+ of these pieces\. I left those as they were and did not check the words\.$/, { timeout: 90_000 });
});

test("a fixed PDF opened again counts the pieces a teacher answered, and never says an answer goes in where it fits", async ({ page }) => {
  await page.goto("/fix/");
  await drop(page, "crowded.pdf");
  await expect(page.getByTestId("not-every-program")).toBeVisible({ timeout: 90_000 });
  await page.getByTestId("type-answer").first().fill("zebra words");
  await page.getByTestId("done-typed").first().click();
  await expect(page.getByTestId("finish")).toContainText(/7\s*in the fixed PDF/, { timeout: 60_000 }); // all of them
  await expect(page.getByTestId("fix-wait")).toHaveCount(0, { timeout: 60_000 });
  const [first] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  const buffer = fs.readFileSync(await first.path());
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles({ name: "again.pdf", mimeType: "application/pdf", buffer });
  await expect(page.getByTestId("note-spoken")).toHaveText("This PDF already had words for the math I found, so I left it as it was. I did not check those words. That counts one I can't tell. If you answer it, your words go in the web copy only.", { timeout: 90_000 });
  await expect(page.getByTestId("no-words-yet")).toHaveText("I put no new math words in this PDF.");
});

test("no math in the file: the next worksheet is the one thing to do (SAMPLE: nothing found)", async ({ page }) => {
  await hookReader(page, [PAGE_RESULT, "return { ...JSON.parse(out), readings: [], page: msg.page, engineSha };"]);
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("headline")).toHaveText("I didn't find any math here.", { timeout: 90_000 });
  // never "there were none": it can miss some, and the way to add one is named and on the screen
  await expect(page.locator("main")).toContainText("I can miss some. Please look before you hand this out. If you see math, press Add math it missed.");
  await expect(page.locator("main")).not.toContainText("There were no");
  // the voice of a screen reader gets the same words, not only the eyes
  await expect(page.getByRole("status").filter({ hasText: "I didn't find any math here. I can miss some. Please look before you hand this out." })).toHaveCount(1);
  await expect(page.getByTestId("finish").getByTestId("can-miss")).toHaveText("I can miss some. Please look before you hand this out.");
  await expect(page.getByTestId("add-open")).toHaveText("Add math it missed");
  await expect(page.getByTestId("add-open")).toBeVisible();
  await expect(page.getByTestId("style-teacher")).toHaveCount(0);
  await expect(page.getByTestId("download-pdf")).toHaveCount(0);
  await page.getByTestId("again").click();
  await expect(page.getByTestId("choose")).toBeVisible();
});

for (const [width, height] of [[1280, 720], [1366, 768], [1024, 768]]) {
  test(`the page map on a laptop screen (${width}x${height}): whole when it lands, back again after a pause`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await stubSpeech(page);
    await page.goto("/fix/");
    await drop(page, "cover.pdf");
    await expect(page.getByTestId("page-counter")).toContainText("Read 5 of 5 pages", { timeout: 90_000 });
    const marks = page.getByTestId("map").getByRole("button");
    await expect(marks.nth(0)).toBeInViewport({ ratio: 1 });
    await page.getByTestId("play").click();
    await expect.poll(async () => (await spoken(page)).length, { timeout: 15_000 }).toBeGreaterThan(0);
    await page.getByTestId("play").click();
    for (const m of await marks.all()) await expect(m).toBeInViewport({ ratio: 1 });
  });
}

test("the keyboard is on the first-math button when reading ends: it goes on from the headline (SAMPLE: a slow last page)", async ({ page }) => {
  await hookReader(page, ['if (cmd === "readPage") {', 'if (cmd === "readPage") { if (msg.page === 5) await new Promise((r) => setTimeout(r, 4000));']);
  await page.goto("/fix/");
  await drop(page, "cover.pdf");
  await page.getByTestId("jump-math").focus({ timeout: 90_000 });
  await expect(page.getByTestId("page-counter")).toContainText("Read 5 of 5 pages", { timeout: 90_000 });
  await expect(page.getByTestId("jump-math")).toHaveCount(0);
  await expect(page.getByTestId("headline")).toBeFocused();
});

const BAD: [file: string, says: RegExp, todo: RegExp][] = [
  ["scan.pdf", /can't find any text/, /save that as a PDF and drop it here/],
  ["password.pdf", /locked with a password/, /save a copy without one/],
  ["protected.pdf", /This PDF is encrypted, so I can't fix it/, /print it to a new PDF/],
  ["protected-new.pdf", /This PDF is encrypted, so I can't fix it/, /print it to a new PDF/],
  ["empty.pdf", /That file is empty/, /save the worksheet again/],
  ["word-renamed.pdf", /Word or Office file, not a PDF/, /choose Save as PDF/],
  ["cut-off.pdf", /couldn't open this PDF/, /Save it again/],
];
for (const [file, says, todo] of BAD) {
  test(`bad file, ${file}: one plain sentence and what to do`, async ({ page }) => {
    await page.goto("/fix/");
    await drop(page, file);
    const problem = page.getByTestId("problem");
    await expect(problem).toBeVisible({ timeout: 60_000 });
    await expect(problem.getByRole("heading", { level: 1 })).toHaveText(says);
    await expect(problem).toContainText(todo);
    await expect(problem).not.toContainText(/Error:|Traceback|undefined|null/);
    await expect(problem).toBeFocused();
    expect(await axe(page)).toEqual([]);
    // nobody is stuck: the New York page is one press away, and another file still works
    await expect(page.getByTestId("problem-sample")).toHaveText("Use the New York page");
    await page.getByTestId("problem-again").click();
    await expect(page.getByTestId("sample")).toBeVisible();
  });
}

for (const [what, url] of [
  ["the math reader", "**/pyodide/**"],
  ["the page library", "**/pdf.worker.min.mjs"],
  ["the math reader's own file", "**/engine-worker.js"],
  ["the biggest file of the math reader", "**/pyodide.asm.wasm"],
  ["the PDF library for Python", "**/py/*.whl"],
  ["the last files of the math reader", "**/engine/*.py"],
]) {
  test(`the internet drops before ${what} is here: I blame the connection, not the file, and trying again works`, async ({ page }) => {
    await page.route(url, (r) => r.abort());
    await page.goto("/fix/");
    await drop(page, "mixed.pdf");
    const problem = page.getByTestId("problem");
    await expect(problem).toContainText("Check your internet connection and try again.", { timeout: 60_000 });
    await expect(problem).not.toContainText(/damaged/);
    await page.unroute(url);
    await page.getByTestId("problem-again").click();
    await drop(page, "mixed.pdf");
    await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  });
}

for (const [what, url, type, body] of [
  ["a school filter sends its own page in place of the reader's files", "**/engine/manifest.json", "text/html", "<h1>Blocked by your school</h1>"],
  ["the computer has no memory left for the math reader", "**/pyodide.mjs", "text/javascript",
    'export const loadPyodide = async () => { throw new RangeError("WebAssembly.Memory(): could not allocate memory"); };'],
]) {
  test(`${what}: I never blame the file, and trying again works`, async ({ page }) => {
    await page.route(url, (r) => r.fulfill({ contentType: type, headers: { "access-control-allow-origin": "*" }, body }));
    await page.goto("/fix/");
    await drop(page, "mixed.pdf");
    await expect(page.getByTestId("problem")).toContainText("I couldn't download the math reader.", { timeout: 60_000 });
    await page.unroute(url);
    await page.getByTestId("problem-again").click();
    await drop(page, "mixed.pdf");
    await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  });
}

test("the page library breaks off halfway: I blame the connection, not the file, and trying again works", async ({ page }) => {
  await page.addInitScript(() => {
    const plain = window.fetch;
    let cut = false;
    window.fetch = async (what, options) => {
      if (cut || !String(what).endsWith("pdf.worker.min.mjs")) return plain(what, options);
      cut = true;
      // the first bytes come, then the line goes; Firefox has its own words for this
      const half = new ReadableStream({
        start: (c) => c.enqueue(new Uint8Array(1000)),
        pull: (c) => c.error(new TypeError("Error in input stream")),
      }, { highWaterMark: 2 });
      return new Response(half);
    };
  });
  await page.goto("/fix/");
  await drop(page, "mixed.pdf");
  const problem = page.getByTestId("problem");
  await expect(problem).toContainText("Check your internet connection and try again.", { timeout: 60_000 });
  await expect(problem).not.toContainText(/damaged/);
  await page.getByTestId("problem-again").click();
  await drop(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
});
