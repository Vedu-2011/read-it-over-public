import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { spoken, stubSpeech, tabKey, tabTo, test } from "./helpers";

// "Add math it missed": missed.pdf is made up (tests/fixtures/make_missed.py). The app reads one sum on it, is not sure
// of another, and misses the rest: two short pieces in one sentence, a fraction drawn as shapes, a power in a picture.
const FILE = path.join(__dirname, "../fixtures/missed.pdf");
const bytesOf = () => new Uint8Array(fs.readFileSync(FILE));
type Box = [number, number, number, number]; // PDF points, from the bottom left
const SHAPES: Box = [80, 352, 110, 406];
const PICTURE: Box = [76, 208, 228, 276];
const FIVE_N: Box = [175, 484, 193.5, 506];
const THREE_K: Box = [224.5, 484, 242.5, 506];

async function open(page: Page, width = 1440, height = 900, file = FILE) {
  await page.setViewportSize({ width, height });
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.locator('input[type="file"]').first().setInputFiles(file);
  if (file === FILE) await expect(page.getByTestId("page-counter").first()).toContainText("Read 2 of 2 pages", { timeout: 90_000 });
  await expect(page.getByTestId("add-open").first()).toBeEnabled({ timeout: 90_000 });
}

const layer = (page: Page, n = 1) => page.locator(`[data-testid="add-layer"][data-page="${n}"]`);

/** Where a box of PDF points is on the screen. Page 1 only: it is upright. */
async function onScreen(page: Page, [x0, y0, x1, y1]: Box) {
  const r = (await layer(page).boundingBox())!;
  const k = r.width / 612;
  return { x0: r.x + x0 * k, y0: r.y + (792 - y1) * k, x1: r.x + x1 * k, y1: r.y + (792 - y0) * k };
}

async function drag(page: Page, box: Box) {
  let s = await onScreen(page, box);
  const { width, height } = page.viewportSize()!;
  if (s.y0 < 100 || s.y1 > height - 40) {
    await page.evaluate((by) => window.scrollBy(0, by), (s.y0 + s.y1) / 2 - height / 2);
    await page.waitForTimeout(300);
    s = await onScreen(page, box);
  }
  expect(s.x1).toBeLessThan(width);
  await page.mouse.move(s.x0, s.y0);
  await page.mouse.down();
  await page.mouse.move((s.x0 + s.x1) / 2, (s.y0 + s.y1) / 2);
  await page.mouse.move(s.x1, s.y1);
  await page.mouse.up();
}

const looked = (page: Page) => expect(page.getByTestId("add-crop")).toHaveAttribute("aria-busy", "false", { timeout: 60_000 });

async function add(page: Page, box: Box, words: string) {
  await drag(page, box);
  await looked(page);
  await page.getByTestId("add-words").fill(words);
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-last")).toContainText(words, { timeout: 60_000 });
  await expect(page.getByTestId("add-last")).not.toContainText("Writing", { timeout: 60_000 });
}

/** The words of every Formula tag of a page in the order a reader follows, and the page's plain text, both by pdf.js. */
async function readBack(bytes: Uint8Array, n: number) {
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  const task = pdfjs.getDocument({ data: bytes.slice(), verbosity: 0 });
  const doc = await task.promise;
  const page = await doc.getPage(n);
  const formulas: string[] = [];
  const walk = (node: { role?: string; alt?: string; children?: unknown[] } | null) => {
    if (node?.role === "Formula") formulas.push(node.alt ?? "");
    for (const c of node?.children ?? []) walk(c as Parameters<typeof walk>[0]);
  };
  walk((await page.getStructTree()) as Parameters<typeof walk>[0]);
  const text = (await page.getTextContent()).items.map((i) => ("str" in i ? i.str : "")).join("").replace(/\s+/g, "");
  await task.destroy();
  return { formulas, text };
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

test("a worksheet the app half reads is finished by hand, and every added piece is in the PDF in reading order", async ({ page }) => {
  await open(page);
  await expect(page.getByTestId("count")).toContainText("2 pieces found, 1 can't tell, 1 put into words, 1 in the fixed PDF");
  await page.getByTestId("add-open").click();
  await add(page, SHAPES, "three eighths"); // out of order on purpose
  await add(page, THREE_K, "three k");
  await add(page, FIVE_N, "five n"); // two on one line
  await add(page, PICTURE, "x squared plus five");
  await page.getByTestId("add-close").click();
  await expect(page.getByTestId("add-open")).toBeFocused();

  await expect(page.getByTestId("count-added")).toHaveText("4 more added by you");
  await expect(page.getByTestId("count")).toContainText("2 pieces found, 1 can't tell, 1 put into words, 1 in the fixed PDF"); // the app's own count stays
  await expect(page.getByTestId("added-item")).toHaveCount(4);
  for (const item of await page.getByTestId("added-item").all()) await expect(item).toContainText("In the PDF.");

  const bytes = await download(page, "download-pdf");
  const now = await readBack(bytes, 1);
  expect(now.formulas).toEqual(["three fourths plus one fourth equals blank", "five n", "three k", "three eighths", "x squared plus five"]);
  expect(now.text).toBe((await readBack(bytesOf(), 1)).text);

  const html = new TextDecoder().decode(await download(page, "download-web"));
  for (const words of ["five n", "three k", "three eighths", "x squared plus five"]) expect(html).toContain(words);
  expect(html).toMatch(/The sides are/);
  expect(html).toMatch(/long\./);
});

test("the sentence is spoken with the added words in their place, and the words beside them stay", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await add(page, FIVE_N, "five n");
  await page.getByTestId("add-close").click();
  await page.locator('button[data-id="p1-a1"]').first().click();
  await expect.poll(async () => (await spoken(page)).join(" ")).toContain("five n");
});

test("keyboard only: a line from the list, one part of it, the words, the shortcut, and back to the button", async ({ page }) => {
  await open(page);
  await tabTo(page, "add-open", 40);
  await page.keyboard.press("Enter");
  await expect(page.locator("#pl-add-title")).toBeFocused();
  await tabTo(page, "add-line", 6);
  const at = await page.getByTestId("add-line").locator("option").allInnerTexts();
  await page.getByTestId("add-line").selectOption({ index: at.findIndex((t) => t.includes("5n and 3k")) }); // the browser's own list
  await looked(page);
  await expect(page.getByTestId("add-parts")).toContainText("What you type replaces all of it.");
  await expect(page.getByTestId("add-parts").locator("option")).toHaveText(["All of it", "2.", "The", "sides", "are", "5n", "and", "3k", "long."]);
  await expect(page.locator("#pl-add-title")).toBeFocused(); // the list is gone: the keyboard goes on from the top
  await page.getByTestId("add-part").selectOption({ label: "3k" });
  await expect(page.getByTestId("add-parts")).toHaveCount(0, { timeout: 60_000 });
  await looked(page);
  await expect(page.locator("#pl-add-title")).toBeFocused();
  await expect(page.getByTestId("add-label")).toHaveText("My guess. Is this right?");
  await expect(page.getByTestId("add-words")).toHaveValue("three k");
  await tabTo(page, "add-words", 6);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("add-last")).toContainText("It is in the PDF: three k", { timeout: 60_000 });
  await expect(page.locator("#pl-add-title")).toBeFocused();

  // the arrow keys: move the box onto the drawn fraction, size it, and use the fraction shortcut
  await tabTo(page, "add-keys", 8);
  await page.keyboard.press("Enter");
  const box = page.getByTestId("add-box");
  await expect(box).toBeFocused();
  const spot = async () => {
    const [r, b] = [(await layer(page).boundingBox())!, (await box.boundingBox())!];
    const k = 612 / r.width;
    return { left: (b.x - r.x) * k, top: (b.y - r.y) * k, right: (b.x + b.width - r.x) * k, bottom: (b.y + b.height - r.y) * k };
  };
  const want = { left: 78, top: 792 - 406, right: 112, bottom: 792 - 350 };
  const press = async (key: string, times: number) => {
    for (let i = 0; i < Math.max(0, Math.round(times)); i++) await page.keyboard.press(key);
  };
  let s = await spot();
  await press("ArrowLeft", (s.left - want.left) / 4);
  await press("ArrowDown", (want.top - s.top) / 4);
  s = await spot();
  await press("Shift+ArrowLeft", (s.right - want.right) / 4);
  await press("Shift+ArrowDown", (want.bottom - s.bottom) / 4);
  await looked(page);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("add-words")).toBeFocused();
  await tabTo(page, "short-fraction", 3);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("short-field-0")).toBeFocused();
  for (const box of ["add-words", "short-field-0"]) await expect(page.getByTestId(box)).toHaveAttribute("spellcheck", "false"); // see fix.spec.ts
  await page.keyboard.type("3");
  await page.keyboard.press(tabKey(page));
  await page.keyboard.type("8");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("add-words")).toHaveValue("three eighths", { timeout: 60_000 });
  await expect(page.getByTestId("add-words")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("add-last")).toContainText("It is in the PDF: three eighths", { timeout: 60_000 });
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("add-panel")).toHaveCount(0);
  await expect(page.getByTestId("add-open")).toBeFocused();
  expect((await readBack(await download(page, "download-pdf"), 1)).formulas).toEqual(["three fourths plus one fourth equals blank", "three k", "three eighths"]);
});

test("a font that does not say how wide its letters are: the words go on the math in the box, or stay out of the PDF (SAMPLE: made-up sentences)", async ({ page }) => {
  await open(page, 1440, 900, path.join(__dirname, "../fixtures/add-fonts.pdf")); // made by tests/fixtures/make_add_fonts.py, which prints this box
  await page.getByTestId("add-open").first().click();
  await add(page, [243.3, 694, 264, 714], "three fourths");
  await expect(page.getByTestId("add-last")).toContainText("It is in the PDF");
  await add(page, [243.3, 634, 264, 654], "three quarters");
  await expect(page.getByTestId("add-last")).toContainText("In the web copy only: three quarters");
  await expect(page.getByTestId("add-last")).toContainText("I can't be sure which letters stand here.");

  // the marks inside the one tag, as they are written in the file
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  const task = pdfjs.getDocument({ data: (await download(page, "download-pdf")).slice(), verbosity: 0 });
  const fixed = await (await task.promise).getPage(1);
  const tags: { alt?: string; id?: string }[] = [];
  const walk = (node: { role?: string; alt?: string; id?: string; children?: unknown[] } | null, alt?: string) => {
    const words = node?.role === "Formula" ? node.alt : alt;
    if (node?.id && words) tags.push({ alt: words, id: node.id });
    for (const c of node?.children ?? []) walk(c as Parameters<typeof walk>[0], words);
  };
  walk((await fixed.getStructTree()) as Parameters<typeof walk>[0]);
  let around: (string | undefined)[] = [];
  const inside: Record<string, string> = {};
  for (const it of (await fixed.getTextContent({ includeMarkedContent: true })).items as { type?: string; id?: string; str?: string }[]) {
    if (it.type === "endMarkedContent") around = around.slice(0, -1);
    else if (it.type) around = [...around, it.id];
    else for (const id of around) if (id) inside[id] = (inside[id] ?? "") + it.str;
  }
  await task.destroy();
  expect(tags.map((t) => [t.alt, inside[t.id!].trim()])).toEqual([["three fourths", "3/4"]]);

  const html = new TextDecoder().decode(await download(page, "download-web"));
  expect(html).toContain("three quarters");
  expect(html.replace(/<[^>]+>/g, "")).toContain("tilted lilies till three fourths of it is full, or will Bill fill 2/5 of it?");
});

test("the app's own guess is offered as a question, and Hear it says it", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await drag(page, [78, 95, 166, 136]); // the sum it was not sure of
  await looked(page);
  await expect(page.getByTestId("add-label")).toHaveText("My guess. Is this right?");
  await expect(page.getByTestId("add-words")).toHaveValue("two thirds plus one third equals");
  await page.getByTestId("add-hear").click();
  await expect.poll(async () => (await spoken(page)).join(" ")).toContain("two thirds plus one third equals");
  await page.getByTestId("add-words").fill("two thirds plus one third equals what");
  await expect(page.getByTestId("add-label")).toHaveText("What does it say?");
  await page.getByTestId("add-save").click();
  await page.getByTestId("add-close").click();
  await expect(page.getByTestId("count")).toContainText("2 pieces found, 1 put into words, 1 in the fixed PDF, 1 page to check by hand"); // not counted as read by the app; the power in a picture is still to do
  await page.getByTestId("added-remove").click();
  await expect(page.getByTestId("count")).toContainText("2 pieces found, 1 can't tell, 1 put into words, 1 in the fixed PDF"); // it waits again
});

test("marks that already have words are never taken twice, and the panel says so", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await drag(page, [78, 555, 205, 598]);
  await looked(page);
  await expect(page.getByTestId("add-taken")).toHaveText("This already has words: “three fourths plus one fourth equals blank”. Move the box to math that isn’t marked yet.");
  await expect(page.getByTestId("add-save")).toHaveCount(0);
});

test("a spot this PDF can't take says so, and the words go in the web copy only", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await drag(page, [78, 208, 130, 276]); // half of the picture
  await looked(page);
  await expect(page.getByTestId("add-why")).toHaveText("This PDF can't take words here: this is part of a bigger picture. Your words can still go in the web copy, a page any browser can open.");
  await expect(page.getByTestId("add-save")).toHaveText("Add to the web copy");
  await page.getByTestId("add-words").fill("x squared");
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-last")).toContainText("In the web copy only: x squared", { timeout: 60_000 });
  await page.getByTestId("add-close").click();
  await expect(page.getByTestId("added-item")).toContainText("In the web copy only.");
  expect((await readBack(await download(page, "download-pdf"), 1)).formulas).not.toContain("x squared");
  // the PDF alone does not hold my words, so leaving still asks; the web copy does
  const asked: string[] = [];
  page.on("dialog", (d) => (asked.push(d.message()), d.dismiss()));
  const how = page.getByRole("link", { name: "How it works" }).first();
  await how.click();
  await expect(page).toHaveURL(/\/fix\/?$/);
  expect(asked).toEqual(["Some of your answers did not go into the PDF. Save the web copy to keep them. If you go on, they are gone."]);
  expect(new TextDecoder().decode(await download(page, "download-web"))).toContain("x squared");
  await how.click();
  await expect(page).toHaveURL(/\/how\/?/);
  expect(asked.length).toBe(1);
});

/** Everything the page says out loud through its status line. */
async function heard(page: Page): Promise<() => Promise<string[]>> {
  await page.evaluate(() => {
    const el = document.querySelector('[data-testid="status"]')!;
    const said: string[] = ((window as unknown as { heard: string[] }).heard = []);
    new MutationObserver(() => said.push(el.textContent ?? "")).observe(el, { childList: true, characterData: true, subtree: true });
  });
  return () => page.evaluate(() => (window as unknown as { heard: string[] }).heard);
}

test("going through the list with the arrow keys chooses nothing until Enter (SAMPLE: Windows, where each step is a choice)", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  const list = page.getByTestId("add-line");
  await list.focus();
  for (const index of [1, 2]) {
    await list.dispatchEvent("keydown", { key: "ArrowDown" });
    await list.selectOption({ index });
  }
  await expect(page.getByTestId("add-crop")).toHaveCount(0);
  await expect(page.getByTestId("add-line-use")).toHaveText("Use this line");
  await list.dispatchEvent("keydown", { key: "Enter" });
  await looked(page);
  await expect(page.locator("#pl-add-title")).toBeFocused();
});

test("a box over one mark of a sum it was not sure of leaves the sum waiting", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await add(page, [78, 114, 90, 136], "two"); // the top of the first fraction only
  await page.getByTestId("add-close").click();
  await expect(page.getByTestId("added-item")).toContainText("In the PDF.");
  await expect(page.getByTestId("count")).toContainText("2 pieces found, 1 can't tell, 1 put into words, 1 in the fixed PDF");
});

test("Add with no words says what is missing, and an undo is never followed by 'It is in the PDF'", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  const said = await heard(page);
  await drag(page, PICTURE);
  await looked(page);
  await page.getByTestId("add-save").click({ force: true }); // it is marked as not ready, but a mouse can still press it
  await expect(page.getByTestId("add-words")).toBeFocused();
  expect((await said()).at(-1)).toBe("Type the words first.");
  await page.getByTestId("add-words").fill("x squared");
  await page.getByTestId("add-save").click();
  // on a slow computer the PDF can be written before the undo, and then "It is in the PDF" was true when it was said:
  // the moment of the undo goes into the list, and what counts is what comes after it
  await page.evaluate(() => {
    const log = (window as unknown as { heard: string[] }).heard;
    document.querySelector('[data-testid="add-undo"]')!.addEventListener("click", () => log.push("(undo)"), { capture: true });
  });
  await page.getByTestId("add-undo").click();
  await page.getByTestId("add-close").click();
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  await page.waitForTimeout(1500); // long enough for a late message
  const all = await said();
  expect(all).toContain("(undo)");
  expect(all.slice(all.indexOf("(undo)")).filter((t) => t.includes("It is in the PDF"))).toEqual([]);
});

test("the PDF could not be written: the panel and the finish say that, not that the spot is wrong (SAMPLE: writing fails)", async ({ page }) => {
  await page.route("**/engine-worker.js", async (route) => {
    const res = await route.fetch();
    const code = await res.text();
    const find = 'if (cmd === "fixOpen") {';
    expect(code).toContain(find);
    await route.fulfill({ response: res, body: code.replace(find, `${find} if (msg.added && msg.added.length) throw new Error("SAMPLE failure");`) });
  });
  await open(page);
  await page.getByTestId("add-open").click();
  const said = await heard(page);
  await drag(page, FIVE_N);
  await looked(page);
  await page.getByTestId("add-words").fill("five n");
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-last")).toContainText("In the web copy only: five n", { timeout: 60_000 });
  await expect(page.getByTestId("add-last")).toContainText("I couldn't write the PDF this time.");
  expect((await said()).at(-1)).toBe("It is in the web copy only. I couldn't write the PDF this time.");
  await page.getByTestId("add-close").click();
  await expect(page.getByTestId("added-item")).toContainText("I couldn't write the PDF this time.");
});

test("a box that touches the next word leaves its letters alone, and says so", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  const said = await heard(page);
  await drag(page, [THREE_K[0], THREE_K[1], THREE_K[2] + 6.5, THREE_K[3]]);
  await looked(page);
  await expect(page.getByTestId("add-left")).toHaveText("I left out “long”, because the box only touches it.");
  expect((await said()).at(-1)).toContain("I left out “long”");
  await page.getByTestId("add-words").fill("three k");
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-last")).toContainText("It is in the PDF: three k", { timeout: 60_000 });
});

test("a box on a part of a picture: one press takes the whole picture, and the words go in the PDF", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await drag(page, [78, 208, 130, 276]);
  await looked(page);
  await page.getByTestId("add-whole").click();
  await looked(page);
  await expect(page.getByTestId("add-why")).toHaveCount(0);
  await expect(page.getByTestId("add-whole")).toHaveCount(0);
  await expect(page.locator("#pl-add-title")).toBeFocused();
  await page.getByTestId("add-words").fill("x squared plus five");
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-last")).toContainText("It is in the PDF: x squared plus five", { timeout: 60_000 });
  await page.getByTestId("add-close").click();
  await expect(page.getByTestId("sub-added")).toHaveText("You added 1.");
  await expect(page.getByTestId("headline")).toHaveText("I found 2 pieces of math."); // my own count stays mine
  expect((await readBack(await download(page, "download-pdf"), 1)).formulas).toContain("x squared plus five");
});

test("a new box while changing a piece says that the words move", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await add(page, FIVE_N, "five n");
  await page.getByTestId("add-close").click();
  await page.getByTestId("added-change").click();
  await looked(page);
  await expect(page.getByTestId("add-moves")).toHaveCount(0);
  await expect(page.getByTestId("add-save")).toHaveText("Save");
  await drag(page, THREE_K);
  await looked(page);
  await expect(page.getByTestId("add-moves")).toBeVisible();
  await expect(page.getByTestId("add-save")).toHaveText("Move the words here");
});

test("change, remove and undo", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await add(page, FIVE_N, "five m");
  await page.getByTestId("add-undo").click();
  await expect(page.getByTestId("add-last")).toHaveCount(0);
  await add(page, FIVE_N, "five m");
  await page.getByTestId("add-close").click();

  await page.getByTestId("added-change").click();
  await expect(page.getByTestId("add-words")).toHaveValue("five m", { timeout: 60_000 });
  await looked(page);
  await expect(page.getByTestId("add-taken")).toHaveCount(0); // its own marks are not "taken"
  await page.getByTestId("add-words").fill("five n");
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-panel")).toHaveCount(0);
  await expect(page.getByTestId("added-change")).toBeFocused();
  await expect(page.getByTestId("added-item")).toContainText("five n");

  await page.getByTestId("added-remove").click();
  await expect(page.getByTestId("added-item")).toHaveCount(0);
  await expect(page.getByTestId("count-added")).toHaveCount(0);
  await expect(page.locator("#pl-added-title")).toBeFocused();
  await page.getByTestId("added-undo").click();
  await expect(page.getByTestId("added-item")).toContainText("five n");
  expect((await readBack(await download(page, "download-pdf"), 1)).formulas).toContain("five n");
});

test("a piece removed while it is being changed: Save keeps the typed words", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await add(page, FIVE_N, "five m");
  await page.getByTestId("add-close").click();
  await page.getByTestId("added-change").click();
  await looked(page);
  await page.getByTestId("add-words").fill("five n");
  await page.getByTestId("added-remove").click();
  await expect(page.getByTestId("added-item")).toHaveCount(0);
  await looked(page);
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("added-item")).toContainText("five n");
  await expect(page.getByRole("button", { name: "Undo the last one" })).toBeVisible();
});

test("a shortcut that answers late keeps what was typed since, and never lands in the next piece (SAMPLE: a slow answer)", async ({ page }) => {
  await page.route("**/engine-worker.js", async (route) => {
    const res = await route.fetch();
    const code = await res.text();
    const find = 'if (cmd === "phrase") {';
    expect(code).toContain(find);
    await route.fulfill({ response: res, body: code.replace(find, `${find} await new Promise((r) => setTimeout(r, 1500));`) });
  });
  await open(page);
  await page.getByTestId("add-open").click();
  await drag(page, FIVE_N);
  await looked(page);
  const words = page.getByTestId("add-words");
  const half = async () => {
    await page.getByTestId("short-fraction").click();
    await page.getByTestId("short-field-0").fill("1");
    await page.getByTestId("short-field-1").fill("2");
    await page.getByTestId("short-go").click();
  };
  await words.fill("five n");
  await half();
  await words.fill("five n plus");
  await expect(words).toHaveValue("five n plus one half", { timeout: 60_000 });
  await half();
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-last")).toContainText("five n plus one half", { timeout: 60_000 });
  await drag(page, THREE_K);
  await looked(page);
  await words.fill("three k");
  await page.waitForTimeout(2500); // longer than the slow answer
  await expect(words).toHaveValue("three k");
});

test("a page that is turned: the box lands on the same marks", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await layer(page, 2).scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  const r = (await layer(page, 2).boundingBox())!;
  const k = r.width / 792; // turned a quarter: the PDF's x runs down the screen, and its y runs across
  const at = { x0: r.x + 710 * k, x1: r.x + 732 * k, y0: r.y + 175 * k, y1: r.y + 193.5 * k };
  await page.mouse.move(at.x0, at.y0);
  await page.mouse.down();
  await page.mouse.move(at.x1, at.y1, { steps: 4 });
  await page.mouse.up();
  await looked(page);
  await page.getByTestId("add-words").fill("five n");
  await page.getByTestId("add-save").click();
  await expect(page.getByTestId("add-last")).toContainText("It is in the PDF: five n", { timeout: 60_000 });
  await page.getByTestId("add-close").click();
  await expect(page.getByTestId("added-item")).toContainText("Page 2.");
  await expect(page.getByTestId("map").locator('[data-mark="2"]')).toHaveAttribute("aria-label", "Page 2, 1 piece of math read"); // it said "no math found"
  const now = await readBack(await download(page, "download-pdf"), 2);
  expect(now.formulas).toEqual(["five n"]);
  expect(now.text).toBe((await readBack(bytesOf(), 2)).text);
});

test("a new file starts with nothing added", async ({ page }) => {
  await open(page);
  await page.getByTestId("add-open").click();
  await add(page, SHAPES, "three eighths");
  await page.getByTestId("add-close").click();
  page.once("dialog", (d) => d.accept()); // what I added is in no saved file yet, so it asks
  await page.getByTestId("again").click();
  await page.locator('input[type="file"]').first().setInputFiles(FILE);
  await expect(page.getByTestId("page-counter").first()).toContainText("Read 2 of 2 pages", { timeout: 90_000 });
  await expect(page.getByTestId("added-item")).toHaveCount(0);
  await expect(page.getByTestId("add-panel")).toHaveCount(0);
});

for (const [width, height] of [[375, 812], [1440, 900]] as const) {
  test(`axe and layout at each step (${width}x${height})`, async ({ page }) => {
    await open(page, width, height);
    await (width < 1024 ? page.getByTestId("add-open-page").first() : page.getByTestId("add-open")).click();
    await expect(page.getByTestId("add-panel")).toBeVisible();
    expect(await axe(page)).toEqual([]);
    const at = await page.getByTestId("add-line").locator("option").allInnerTexts();
    await page.getByTestId("add-line").selectOption({ index: at.findIndex((t) => t.includes("5n and 3k")) });
    await looked(page);
    await page.getByTestId("short-mixed").click();
    await expect(page.getByTestId("short-field-2")).toBeVisible();
    expect(await axe(page)).toEqual([]);
    const [box, panel] = [(await page.getByTestId("add-box").boundingBox())!, (await page.getByTestId("add-panel").boundingBox())!];
    expect(box.y).toBeGreaterThan(70); // under the site's top bar
    if (width < 1024) expect(box.y + box.height).toBeLessThanOrEqual(panel.y); // never under the panel
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    await page.getByTestId("add-part").selectOption({ label: "5n" });
    await expect(page.getByTestId("add-parts")).toHaveCount(0, { timeout: 60_000 });
    await page.getByTestId("add-words").fill("five n");
    await page.getByTestId("add-save").click();
    await expect(page.getByTestId("add-last")).toContainText("It is in the PDF", { timeout: 60_000 });
    expect(await axe(page)).toEqual([]);
    await page.getByTestId("add-close").click();
    await page.getByTestId("added").scrollIntoViewIfNeeded();
    expect(await axe(page)).toEqual([]);
  });
}

test.describe("with a finger", () => {
  test.use({ hasTouch: true, isMobile: true, viewport: { width: 375, height: 812 } });
  test.skip(({ browserName }) => browserName !== "chromium", "only Chromium lets a test drag a finger; everywhere.spec.ts taps in the others");
  test("a finger across draws a box, a tap drops one, a corner sizes it, up and down still scrolls", async ({ page }) => {
    await open(page, 375, 812);
    await page.getByTestId("add-open-page").first().tap();
    const client = await page.context().newCDPSession(page);
    const swipe = async (from: [number, number], to: [number, number]) => {
      await client.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: from[0], y: from[1] }] });
      for (let i = 1; i <= 8; i++)
        await client.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: from[0] + ((to[0] - from[0]) * i) / 8, y: from[1] + ((to[1] - from[1]) * i) / 8 }] });
      await client.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    };
    await page.evaluate((by) => window.scrollBy(0, by), (await onScreen(page, PICTURE)).y0 - 260);
    await page.waitForTimeout(300);
    const p = await onScreen(page, PICTURE);
    await swipe([p.x0 - 4, p.y0 - 14], [p.x1 + 4, p.y1 + 4]);
    await looked(page);
    await expect(page.getByTestId("add-why")).toHaveCount(0); // the whole picture is in the box now
    await page.getByTestId("add-words").fill("x squared plus five");
    await page.getByTestId("add-save").tap();
    await expect(page.getByTestId("add-last")).toContainText("It is in the PDF: x squared plus five", { timeout: 60_000 });

    const f = await onScreen(page, SHAPES);
    await page.touchscreen.tap((f.x0 + f.x1) / 2 + 60, (f.y0 + f.y1) / 2);
    await expect(page.getByTestId("add-box")).toBeVisible();
    const was = (await page.getByTestId("add-box").boundingBox())!;
    const c = (await page.getByTestId("add-corner-se").boundingBox())!;
    await swipe([c.x + 14, c.y + 14], [c.x + 54, c.y + 14]);
    await expect.poll(async () => Math.round((await page.getByTestId("add-box").boundingBox())!.width - was.width)).toBe(40);

    const before = await page.evaluate(() => window.scrollY);
    await swipe([340, 300], [340, 160]);
    await expect.poll(() => page.evaluate(() => window.scrollY)).not.toBe(before);
    expect(Math.round((await page.getByTestId("add-box").boundingBox())!.width - was.width)).toBe(40); // scrolling draws nothing
  });
});
