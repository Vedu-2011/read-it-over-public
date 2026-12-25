import fs from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { spoken, stubSpeech, test } from "./helpers";

// One whole visit at three sizes, for every browser: BROWSERS=webkit,firefox npx playwright test everywhere
// missed.pdf is made up (tests/fixtures/make_missed.py): one sum the app reads, one it can't tell, and math it misses.
const FILE = path.join(__dirname, "../fixtures/missed.pdf");
const SHOTS = process.env.SHOTS; // a folder for a picture of each step

/** Presses save and gives back the file's bytes. */
async function download(page: Page, id: "download-pdf" | "download-web") {
  const button = page.getByTestId(id);
  await expect(button).toBeEnabled({ timeout: 60_000 });
  await expect(button).not.toHaveAttribute("aria-disabled", "true", { timeout: 60_000 });
  const [file] = await Promise.all([page.waitForEvent("download"), button.click()]);
  return { name: file.suggestedFilename(), bytes: fs.readFileSync((await file.path())!) };
}

for (const [width, height] of [[375, 812], [768, 1024], [1440, 900]] as const) {
  test(`the whole visit at ${width}: the fix, the sample, my own PDF, a can't tell, math it missed, both files, How`, async ({ page, context, browserName }) => {
    test.setTimeout(240_000);
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    const step = async (name: string) => {
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), `${name}: sideways scroll`).toBeLessThanOrEqual(0);
      expect(errors, name).toEqual([]);
      if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${browserName}-${width}-${name}.png`) });
    };
    await page.setViewportSize({ width, height });

    await page.goto("/");
    await expect(page.locator("h1")).toBeVisible();
    await step("1-home");

    await page.getByTestId("show-fix").click();
    await expect(page.getByTestId("question")).toHaveAttribute("data-part", "fixed");
    await page.getByTestId("hear-it").click();
    await expect.poll(async () => (await spoken(page)).join(" ")).toContain("equivalent to four fourths?");
    await step("2-show-the-fix");

    await page.getByTestId("try-sample").click();
    await page.waitForURL("**/fix/**");
    await expect.poll(async () => (await spoken(page)).join(" "), { timeout: 30_000 }).toContain("A two over one");
    await expect(page.getByTestId("no-voice")).toHaveCount(0);
    await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 90_000 });
    await step("3-sample");

    await page.goto("/fix/");
    await page.getByTestId("file-input").setInputFiles(FILE);
    await expect(page.getByTestId("page-counter").first()).toContainText("Read 2 of 2 pages", { timeout: 90_000 });
    await expect(page.getByTestId("count")).toContainText("2 pieces found, 1 can't tell, 1 put into words, 1 in the fixed PDF");
    await step("4-own-pdf");

    await page.getByTestId("type-answer").first().fill("two to the power three");
    await page.getByTestId("done-typed").first().click();
    await expect(page.getByTestId("need").first()).toContainText("It will say: two to the power three");
    await step("5-cant-tell");

    await (width < 1024 ? page.getByTestId("add-open-page").first() : page.getByTestId("add-open")).click();
    const lines = await page.getByTestId("add-line").locator("option").allInnerTexts();
    await page.getByTestId("add-line").selectOption({ index: lines.findIndex((t) => t.includes("5n and 3k")) });
    await page.getByTestId("add-part").selectOption({ label: "5n" });
    await expect(page.getByTestId("add-parts")).toHaveCount(0, { timeout: 60_000 });
    await page.getByTestId("add-words").fill("five n");
    await page.getByTestId("add-save").click();
    await expect(page.getByTestId("add-last")).toContainText("It is in the PDF", { timeout: 60_000 });
    await step("6-add-math");
    await page.getByTestId("add-close").click();

    const pdf = await download(page, "download-pdf");
    expect(pdf.name).toMatch(/\.pdf$/);
    expect(pdf.bytes.subarray(0, 5).toString()).toBe("%PDF-");
    for (const words of ["five n", "two to the power three"]) expect(pdf.bytes.includes(Buffer.from(words)), words).toBe(true);
    if (SHOTS) fs.writeFileSync(path.join(SHOTS, `${browserName}-${width}-saved.pdf`), pdf.bytes);
    await step("7-download");

    const web = await download(page, "download-web");
    expect(web.name).toMatch(/\.html$/);
    const copy = await context.newPage();
    await copy.setViewportSize({ width, height });
    await copy.setContent(web.bytes.toString("utf8"));
    await expect(copy.locator("body")).toContainText("The sides are");
    expect(web.bytes.toString("utf8")).toContain("five n");
    expect(await copy.locator("math").count()).toBeGreaterThan(0);
    expect(await copy.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    if (SHOTS) await copy.screenshot({ path: path.join(SHOTS, `${browserName}-${width}-8-web-copy.png`) });
    await copy.close();

    await page.goto("/how/");
    await expect(page.locator("h1")).toBeVisible();
    await step("9-how");
  });
}

/** An iPhone's rule for voices: nothing is said until speak() has been called once inside a press. After that, anything goes. */
async function iPhoneVoice(page: Page) {
  await stubSpeech(page);
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "vendor", { get: () => "Apple Computer, Inc." });
    const synth = window.speechSynthesis; // already the silent one
    const say = synth.speak.bind(synth);
    let pressed = false;
    let awake = false;
    window.addEventListener("click", () => { pressed = true; setTimeout(() => { pressed = false; }, 0); }, true);
    synth.speak = (u) => { awake ||= pressed; if (awake) say(u); };
  });
}

for (const from of ["home", "the fixer"]) {
  test(`an iPhone lets a page speak only after a press started the voice: the sample opened from ${from} is still heard`, async ({ page }) => {
    await iPhoneVoice(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(from === "home" ? "/" : "/fix/");
    await page.locator(`[data-testid="${from === "home" ? "try-sample" : "sample"}"]:visible`).first().click();
    await expect.poll(async () => (await spoken(page)).join(" "), { timeout: 30_000 }).toContain("four fourths");
    await expect(page.getByTestId("no-voice")).toHaveCount(0);
  });
}

test.describe("with a finger", () => {
  test.use({ hasTouch: true, viewport: { width: 375, height: 812 } });
  test("a tap on the paper drops a box, the words go in, and the PDF holds them", async ({ page }) => {
    await page.goto("/fix/");
    await page.getByTestId("file-input").setInputFiles(FILE);
    await expect(page.getByTestId("page-counter").first()).toContainText("Read 2 of 2 pages", { timeout: 90_000 });
    await page.getByTestId("add-open-page").first().tap();
    const paper = page.locator('[data-testid="add-layer"][data-page="1"]');
    // the fraction drawn as shapes: 80 to 110 across and 352 to 406 up a 612 by 792 page
    const spot = async () => { const r = (await paper.boundingBox())!; return [r.x + (95 / 612) * r.width, r.y + ((792 - 379) / 612) * r.width] as const; };
    await page.evaluate((by) => window.scrollBy(0, by), (await spot())[1] - 260);
    await page.waitForTimeout(400);
    await page.touchscreen.tap(...(await spot()));
    await expect(page.getByTestId("add-box")).toBeVisible();
    await expect(page.getByTestId("add-crop")).toHaveAttribute("aria-busy", "false", { timeout: 60_000 });
    await page.getByTestId("add-words").fill("three eighths");
    await page.getByTestId("add-save").tap();
    await expect(page.getByTestId("add-last")).toContainText("It is in the PDF: three eighths", { timeout: 60_000 });
    await page.getByTestId("add-close").tap();
    expect((await download(page, "download-pdf")).bytes.includes(Buffer.from("three eighths"))).toBe(true);
  });
});
