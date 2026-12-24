import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { spoken, stubSpeech, tabTo, test } from "./helpers";

// "I can't read 4 spots on this page." drawn.pdf is made up (tests/fixtures/make_drawn.py): page 1 has one typed fraction
// the app reads and four spots drawn as outlines, page 2 a sum in a picture, page 3 nothing, page 4 one spot, turned.
const fixture = (name: string) => path.join(__dirname, "../fixtures", name);
const ONE = "I can’t read 4 spots on this page. They are drawn, not typed.";

async function open(page: Page, { file = "drawn.pdf", width = 1440, height = 900 } = {}) {
  await page.setViewportSize({ width, height });
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.locator('input[type="file"]').first().setInputFiles(fixture(file));
  // a file of one page has no page counter: its finish says so once the page is read
  if (file === "drawn.pdf") await expect(page.getByTestId("page-counter").first()).toContainText("Read 4 of 4 pages", { timeout: 90_000 });
  else await expect(page.locator("#pl-finish-title")).toContainText(/math I|can’t read/, { timeout: 90_000 });
}

const line = (page: Page, n: number) => page.locator(`[data-testid="unread"]:has(#pl-unread-${n})`);
const looked = (page: Page) => expect(page.getByTestId("add-crop")).toHaveAttribute("aria-busy", "false", { timeout: 60_000 });

async function type(page: Page, words: string) {
  await looked(page);
  await page.getByTestId("add-words").fill(words);
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-last")).toContainText(words, { timeout: 60_000 });
  await expect(page.getByTestId("add-last")).not.toContainText("Writing", { timeout: 60_000 });
}

/** The words of every Formula tag of a page, in the order a reader follows, by pdf.js. */
async function formulas(bytes: Uint8Array, n: number) {
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  const task = pdfjs.getDocument({ data: bytes.slice(), verbosity: 0 });
  const found: string[] = [];
  const walk = (node: { role?: string; alt?: string; children?: unknown[] } | null) => {
    if (node?.role === "Formula") found.push(node.alt ?? "");
    for (const c of node?.children ?? []) walk(c as Parameters<typeof walk>[0]);
  };
  walk((await (await (await task.promise).getPage(n)).getStructTree()) as Parameters<typeof walk>[0]);
  await task.destroy();
  return found;
}

async function download(page: Page, id: "download-pdf" | "download-web") {
  await expect(page.getByTestId(id)).toBeEnabled({ timeout: 60_000 });
  await expect(page.getByTestId(id)).not.toHaveAttribute("aria-disabled", "true", { timeout: 60_000 });
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByTestId(id).click()]);
  return new Uint8Array(fs.readFileSync((await file.path())!));
}

async function axe(page: Page) {
  await expect.poll(() => page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running" && a.effect?.getComputedTiming().iterations !== Infinity).length), { timeout: 10_000 }).toBe(0);
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

test("each page with drawn math says so once, a page without it says nothing, and the finish never says every piece", async ({ page }) => {
  await open(page);
  await expect(line(page, 1).locator("p")).toHaveText(ONE);
  await expect(line(page, 2).locator("p")).toHaveText("I can’t read 1 spot on this page. It is a picture, not typed.");
  await expect(line(page, 3)).toHaveCount(0);
  await expect(line(page, 4).locator("p")).toHaveText("I can’t read 1 spot on this page. It is drawn, not typed.");
  await expect(page.getByRole("button", { name: /^Show me/ })).toHaveCount(3);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("I could read 1 piece of math."); // not "found": there is more
  await expect(page.getByTestId("unread-spot")).toHaveCount(0); // nothing is drawn on the page until asked

  await expect(page.locator("#pl-finish-title")).toHaveText(/The one piece of math I could read is in words in the fixed PDF\.\s*I can’t read 6 more spots\./, { timeout: 60_000 });
  await expect(page.locator("#pl-finish-title")).not.toContainText(/every|all /i);
  await expect(page.getByTestId("note-unread")).toHaveText("Pages 1, 2 and 4 have 6 spots I can’t read. Until you add them, they have no words in the fixed PDF or the web copy.");
});

test("a worksheet with no such spots keeps its finish as it was", async ({ page }) => {
  await open(page, { file: "../../public/samples/ny2023-grade3-page9.pdf" });
  await expect(page.getByTestId("unread")).toHaveCount(0);
  await expect(page.locator("#pl-finish-title")).toContainText("of math I found", { timeout: 60_000 });
  await expect(page.locator("#pl-finish-title")).not.toContainText("can’t read");
});

test("Show me opens the first spot, Next goes on through every page, and the typed words are in the PDF in order", async ({ page }) => {
  await open(page);
  await line(page, 1).getByTestId("unread-show").click();
  await looked(page);
  await expect(page.locator('[data-page="1"] [data-testid="unread-spot"]')).toHaveCount(4);
  await expect(page.getByTestId("unread-show")).toHaveCount(0); // the panel is open: its own button goes on
  await type(page, "two and one fourth");
  await expect(page.getByTestId("add-last")).toContainText("It is in the PDF: two and one fourth");
  await expect(line(page, 1).locator("p")).toHaveText("I can’t read 3 spots on this page. They are drawn, not typed.");
  for (const words of ["three fourths", "five sixths plus two thirds equals", "thirty-six"]) {
    await expect(page.getByTestId("add-next")).toHaveText("Next spot I can’t read");
    await page.getByTestId("add-next").click();
    await type(page, words);
    await expect(page.getByTestId("add-last")).toContainText("It is in the PDF");
  }
  await expect(line(page, 1)).toHaveCount(0);
  await expect(page.getByTestId("add-next")).toHaveText("Next spot I can’t read, on page 2");
  await page.getByTestId("add-next").click();
  await type(page, "x plus twenty-five equals eighty");
  await expect(page.getByTestId("add-next")).toHaveText("Next spot I can’t read, on page 4");
  await page.getByTestId("add-next").click();
  await type(page, "three fourths of a cup");
  await expect(page.getByTestId("add-next")).toHaveCount(0);
  await page.getByTestId("add-close").click();

  await expect(page.getByTestId("unread")).toHaveCount(0);
  await expect(page.getByTestId("note-unread")).toHaveCount(0);
  await expect(page.locator("#pl-finish-title")).not.toContainText("can’t read");
  const bytes = await download(page, "download-pdf");
  expect(await formulas(bytes, 1)).toEqual(["two and one fourth", "three fourths", "three eighths", "five sixths plus two thirds equals", "thirty-six"]);
  expect(await formulas(bytes, 2)).toEqual(["x plus twenty-five equals eighty"]);
  expect(await formulas(bytes, 4)).toEqual(["three fourths of a cup"]);
});

test("a spot the teacher leaves as it is does not come back until the others were shown", async ({ page }) => {
  await open(page);
  await line(page, 1).getByTestId("unread-show").click();
  await looked(page);
  const at = async () => (await page.getByTestId("add-box").boundingBox())!;
  const first = await at();
  await page.getByTestId("add-close").click(); // Cancel: say a logo, not math
  await expect(line(page, 1).locator("p")).toHaveText(ONE); // nothing was added, so the line stays
  await page.getByTestId("add-open").click();
  await expect(page.getByTestId("add-next")).toHaveText("Next spot I can’t read");
  await page.getByTestId("add-next").click();
  await looked(page);
  const second = await at();
  expect(Math.abs(second.x - first.x) + Math.abs(second.width - first.width) + Math.abs(second.height - first.height)).toBeGreaterThan(8);
  await type(page, "three fourths");
  await expect(page.getByTestId("add-next")).toHaveText("Next spot I can’t read");
});

test("Show me moves on from a spot the teacher left as it is", async ({ page }) => {
  await open(page);
  const seen: string[] = [];
  for (let k = 0; k < 5; k++) {
    await line(page, 1).getByTestId("unread-show").click();
    await looked(page);
    seen.push(await page.getByTestId("add-box").evaluate((e) => e.getAttribute("style")!));
    await page.getByTestId("add-close").click();
  }
  expect(new Set(seen.slice(0, 4)).size).toBe(4); // each of the four once,
  expect(seen[4]).toBe(seen[0]); // and then the one left longest ago
});

test("after Next led to another page, closing puts the keyboard on that page's button", async ({ page }) => {
  await open(page);
  await line(page, 2).getByTestId("unread-show").click();
  await type(page, "one half plus one fourth");
  await page.getByTestId("add-next").click(); // page 2 has no other: on to page 4
  await looked(page);
  await page.keyboard.press("Escape");
  await expect(page.locator("#pl-show-4")).toBeFocused();
});

test("a tap on an outlined spot takes all of it, and Undo brings the line back", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  const spot = page.locator('[data-page="1"] [data-testid="unread-spot"]').nth(2); // 5/6 + 2/3 =
  const b = (await spot.boundingBox())!;
  await page.mouse.click(b.x + 3, b.y + b.height / 2);
  await looked(page);
  const box = (await page.getByTestId("add-box").boundingBox())!;
  expect(box.width).toBeGreaterThanOrEqual(b.width - 2);
  await type(page, "five sixths plus two thirds");
  await expect(line(page, 1).locator("p")).toContainText("I can’t read 3 spots");
  await page.getByTestId("add-last").getByRole("button", { name: /Undo/ }).click();
  await expect(line(page, 1).locator("p")).toHaveText(ONE, { timeout: 60_000 });
});

test("a drawn spot no tag can go around says why, and its words go in the web copy", async ({ page }) => {
  await open(page, { file: "drawn-stuck.pdf" });
  await line(page, 1).getByTestId("unread-show").click();
  await looked(page);
  await expect(page.getByTestId("add-why")).toContainText("This PDF can't take words here");
  await type(page, "three fourths");
  await expect(page.getByTestId("add-last")).toContainText("In the web copy only: three fourths");
  await page.getByTestId("add-close").click();
  await expect(line(page, 1)).toHaveCount(0);
  await expect(page.locator("#pl-finish-title")).not.toContainText(/in the fixed PDF/);
  expect(new TextDecoder().decode(await download(page, "download-web"))).toContain("three fourths");
});

test("keyboard only: Show me, the words, the next spot, and the focus comes back to the page", async ({ page }) => {
  await open(page);
  await tabTo(page, "unread-show", 60);
  await expect(page.locator("#pl-show-1")).toBeFocused();
  await expect(page.locator("#pl-show-1")).toHaveAccessibleDescription(ONE); // three buttons say Show me: each names its spots
  await page.keyboard.press("Enter");
  await looked(page);
  if (!(await page.getByTestId("add-words").evaluate((e) => e === document.activeElement))) await tabTo(page, "add-words", 8);
  await page.keyboard.type("two and one fourth");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("add-last")).toContainText("It is in the PDF", { timeout: 60_000 });
  await tabTo(page, "add-next", 6);
  await page.keyboard.press("Enter");
  await looked(page);
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("add-panel")).toHaveCount(0);
  await expect(page.locator("#pl-show-1")).toBeFocused();
  expect(await spoken(page)).toEqual([]); // nothing is read out unless asked
});

for (const [width, height] of [[375, 812], [1440, 900]]) {
  test(`axe and layout with spots I can't read (${width}x${height})`, async ({ page }) => {
    const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    await open(page, { width, height });
    await expect(page.getByTestId("note-unread")).toBeVisible({ timeout: 60_000 });
    expect(await axe(page)).toEqual([]);
    await fits();
    const show = page.locator("#pl-show-1");
    await show.scrollIntoViewIfNeeded();
    expect((await show.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    await show.click();
    await looked(page);
    await expect(page.locator('[data-page="1"] [data-testid="unread-spot"]').first()).toBeInViewport();
    expect(await axe(page)).toEqual([]);
    await fits();
    await type(page, "two and one fourth");
    await expect(page.getByTestId("add-next")).toBeInViewport();
    expect(await axe(page)).toEqual([]);
    await fits();
  });
}
