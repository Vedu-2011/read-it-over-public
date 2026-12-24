import fs from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { spoken, stubSpeech, test } from "./helpers";

// The things a judge does to break it: refresh, two tabs, Back and Forward, odd files, no sound, odd settings.
// Runs in every browser: BROWSERS=webkit,firefox npx playwright test judge
const fixture = (name: string) => path.join(__dirname, "../fixtures", name);
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64");

/** A made-up worksheet with this many pages, one stacked sum on each. */
function longPdf(pages: number): Buffer {
  const objects: string[] = [`<< /Type /Catalog /Pages 2 0 R >>`, `<< /Type /Pages /Count ${pages} /Kids [${Array.from({ length: pages }, (_, i) => `${4 + i * 2} 0 R`).join(" ")}] >>`, `<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>`];
  const text = (x: number, y: number, s: string) => `BT /F1 15 Tf ${x} ${y} Td (${s}) Tj ET\n`;
  const stacked = (x: number, a: string, b: string) => `${text(x, 581, a)}${text(x, 561, b)}${x - 2} 575.6 13 0.9 re f\n`;
  for (let i = 0; i < pages; i++) {
    const body = text(60, 716, `Made-up worksheet, page ${i + 1}`) + text(60, 620, "1.  Add the two fractions.") + stacked(84, "3", "4") + text(108, 572, "+") + stacked(130, "1", "4") + text(154, 572, "= ____");
    objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents ${5 + i * 2} 0 R >>`, `<< /Length ${body.length} >>\nstream\n${body}\nendstream`);
  }
  let out = "%PDF-1.4\n";
  const at = objects.map((o, i) => { const here = out.length; out += `${i + 1} 0 obj\n${o}\nendobj\n`; return here; });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${at.map((n) => `${String(n).padStart(10, "0")} 00000 n \n`).join("")}trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, "latin1");
}

const give = (page: Page, file: Parameters<ReturnType<Page["getByTestId"]>["setInputFiles"]>[0]) => page.getByTestId("file-input").setInputFiles(file);
const sideways = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
/** Words cut in two by the end of a line, which fit the page and still can't be read. Web addresses and file names may be cut. */
const cutWords = (page: Page) => page.evaluate(() => {
  const cut: string[] = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walk.nextNode(); node; node = walk.nextNode()) {
    const el = node.parentElement!;
    if (!el.checkVisibility() || el.closest(".sr-only, math, script, style")) continue;
    for (const { 0: word, index } of (node as Text).data.matchAll(/[^\s\-–—]+/g)) {
      if (word.length > 20 || /\w[./]\w|:\/\//.test(word)) continue;
      const range = document.createRange();
      range.setStart(node, index); range.setEnd(node, index + word.length);
      if (new Set([...range.getClientRects()].filter((r) => r.width > 0).map((r) => Math.round(r.top))).size > 1) cut.push(word);
    }
  }
  return cut;
});
/** Text that ends past the right edge of the screen, of a card that clips it, or of the column its table is in. The page clips it, so its scroll width says nothing. */
const pastEdge = (page: Page) => page.evaluate(() => {
  const past: string[] = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walk.nextNode(); node; node = walk.nextNode()) {
    const text = (node as Text).data.trim(), el = node.parentElement!;
    if (!text || !el.checkVisibility() || el.closest(".sr-only, math, script, style, [aria-hidden=true]")) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    let edge = document.documentElement.clientWidth;
    for (let box: Element | null = el; box && box !== document.body; box = box.parentElement) {
      if (box.clientWidth === 1) edge = Infinity; // kept for screen readers, hidden on purpose
      else if (/hidden|clip/.test(getComputedStyle(box).overflowX) || box.querySelector(":scope > table")) edge = Math.min(edge, box.getBoundingClientRect().right);
    }
    const over = range.getBoundingClientRect().right - edge;
    if (over > 0.5) past.push(`"${text.slice(0, 24)}" is ${Math.round(over)}px past the edge`);
  }
  return past;
});
const readAll = (page: Page, n: number) => expect(page.getByTestId("page-counter").first()).toContainText(`Read ${n} of ${n} pages`, { timeout: 90_000 });

test("refresh in the middle of reading: the fixer starts clean and the same file reads again", async ({ page }) => {
  page.on("dialog", (d) => void d.accept());
  await page.goto("/fix/");
  await give(page, fixture("mixed.pdf"));
  await expect(page.locator(".pl-file")).toHaveText("mixed.pdf");
  await page.reload();
  await expect(page.getByTestId("choose")).toBeVisible();
  await give(page, fixture("mixed.pdf"));
  await readAll(page, 3);
});

test("two tabs with two files: each keeps its own", async ({ page, context }) => {
  const other = await context.newPage();
  await Promise.all([page.goto("/fix/"), other.goto("/fix/")]);
  await give(page, fixture("mixed.pdf"));
  await give(other, fixture("missed.pdf"));
  await Promise.all([readAll(page, 3), readAll(other, 2)]);
  await expect(page.locator(".pl-file")).toHaveText("mixed.pdf");
  await expect(other.locator(".pl-file")).toHaveText("missed.pdf");
  await expect(other.getByTestId("headline")).toHaveText("I found 2 pieces of math.");
});

test("Back and Forward in the middle of the sample: no error, no voice left talking, and it opens again", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto("/");
  await page.getByTestId("try-sample").click();
  await expect(page.getByTestId("headline")).toHaveText("I found 5 pieces of math.", { timeout: 30_000 });
  await page.goBack();
  await expect(page.getByTestId("try-sample")).toBeVisible();
  await page.waitForTimeout(500);
  const said = (await spoken(page)).length;
  await page.waitForTimeout(1500);
  expect((await spoken(page)).length).toBe(said);
  await page.goForward();
  await expect(page).toHaveURL(/\/fix\//);
  await page.locator('[data-testid="sample"]:visible, [data-testid="headline"]:visible').first().waitFor();
  if (await page.getByTestId("sample").isVisible()) await page.getByTestId("sample").click();
  await expect(page.getByTestId("headline")).toHaveText("I found 5 pieces of math.", { timeout: 30_000 });
  expect(errors).toEqual([]);
});

for (const [what, file, words] of [
  ["a 0 byte file", { name: "sheet.pdf", mimeType: "application/pdf", buffer: Buffer.alloc(0) }, /That file is empty/],
  ["a picture renamed to .pdf", { name: "photo.pdf", mimeType: "application/pdf", buffer: PNG }, /That file isn't a PDF/],
  ["a password PDF", fixture("password.pdf"), /locked with a password/],
] as const) {
  test(`${what}: a plain sentence, and the next file still works`, async ({ page }) => {
    await page.goto("/fix/");
    await give(page, file);
    await expect(page.getByTestId("problem")).toContainText(words, { timeout: 30_000 });
    await page.getByTestId("problem-sample").click();
    await expect(page.getByTestId("headline")).toHaveText("I found 5 pieces of math.", { timeout: 30_000 });
  });
}

test("a 200 page PDF: the count moves, every page is read, and it saves", async ({ page }) => {
  test.setTimeout(300_000);
  await page.goto("/fix/");
  await give(page, { name: "long.pdf", mimeType: "application/pdf", buffer: longPdf(200) });
  const count = page.getByTestId("page-counter").first();
  await expect(count).toContainText(/Reading page \d+ of 200/, { timeout: 60_000 });
  await expect(count).toContainText("Read 200 of 200 pages", { timeout: 200_000 });
  await expect(page.getByTestId("headline")).toHaveText("I found 200 pieces of math.");
  await expect(page.getByTestId("download-pdf")).not.toHaveAttribute("aria-disabled", "true", { timeout: 60_000 });
  const [pdf] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  expect(fs.readFileSync((await pdf.path())!).toString("latin1").split("three fourths plus one fourth").length - 1).toBeGreaterThanOrEqual(200);
});

for (const [what, broken] of [["the browser blocks sound", "blocked"], ["no voices on the machine", "none"], ["a browser with no speech at all", "gone"]] as const) {
  test(`${what}: the words still light up, and the page says there is no sound`, async ({ page }) => {
    await stubSpeech(page);
    await page.addInitScript((how) => {
      const synth = window.speechSynthesis; // already the silent one
      if (how === "blocked") synth.speak = (u) => void setTimeout(() => u.onerror?.(Object.assign(new Event("error"), { error: "not-allowed" }) as SpeechSynthesisErrorEvent), 5);
      if (how === "none") synth.getVoices = () => [];
      if (how === "gone") for (const k of ["speechSynthesis", "SpeechSynthesisUtterance"]) delete (window as unknown as Record<string, unknown>)[k];
    }, broken);
    await page.goto("/fix/");
    await page.locator('[data-testid="sample"]:visible').first().click();
    await expect(page.getByTestId("no-voice").first()).toBeVisible({ timeout: 30_000 });
    await expect(page.locator(".pl-caption-word:visible").first()).toBeVisible();
    await expect(page.getByTestId("download-pdf")).not.toHaveAttribute("aria-disabled", "true", { timeout: 90_000 });
  });
}

test("a very long file name: nothing runs off a phone, and it saves under a name a computer takes", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/fix/");
  await give(page, { name: `${"Worksheet_".repeat(24)}.pdf`, mimeType: "application/pdf", buffer: fs.readFileSync(fixture("missed.pdf")) });
  await readAll(page, 2);
  expect(await sideways(page)).toBeLessThanOrEqual(0);
  const button = page.getByTestId("download-pdf");
  await expect(button).not.toHaveAttribute("aria-disabled", "true", { timeout: 60_000 });
  const [pdf] = await Promise.all([page.waitForEvent("download"), button.click()]);
  expect(pdf.suggestedFilename()).toMatch(/\.pdf$/);
  expect(Buffer.byteLength(pdf.suggestedFilename())).toBeLessThanOrEqual(255); // the most a Mac or Windows takes
  await expect(page.getByTestId("saved")).toBeVisible();
  const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  expect(Buffer.byteLength(web.suggestedFilename())).toBeLessThanOrEqual(255);
  const html = fs.readFileSync((await web.path())!, "utf8");
  await page.setContent(html);
  expect(await sideways(page)).toBeLessThanOrEqual(0);
});

test("storage turned off: the sample still opens and saves", async ({ page }) => {
  await page.addInitScript(() => {
    for (const k of ["localStorage", "sessionStorage", "indexedDB", "caches"]) Object.defineProperty(window, k, { configurable: true, get() { throw new DOMException("denied", "SecurityError"); } });
  });
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto("/");
  await page.getByTestId("try-sample").click();
  await expect(page.getByTestId("headline")).toHaveText("I found 5 pieces of math.", { timeout: 30_000 });
  await expect(page.getByTestId("download-pdf")).not.toHaveAttribute("aria-disabled", "true", { timeout: 90_000 });
  expect(errors).toEqual([]);
});

const SHOTS = process.env.SHOTS;
for (const [what, size, dark, big] of [["zoom 200 percent", [720, 450], false, false], ["dark mode", [1440, 900], true, false], ["large text on a phone", [375, 812], false, true], ["large text on the smallest phone", [320, 568], false, true], ["large text on a laptop", [1440, 900], false, true]] as const) {
  test(`${what}: every step still fits and can be read`, async ({ page, browserName }) => {
    await page.emulateMedia({ colorScheme: dark ? "dark" : "light" });
    await page.setViewportSize({ width: size[0], height: size[1] });
    if (big) await page.addInitScript(() => document.addEventListener("DOMContentLoaded", () => { document.documentElement.style.fontSize = "200%"; }));
    const shot = async (name: string) => {
      expect(await sideways(page), name).toBeLessThanOrEqual(0);
      expect.soft(await cutWords(page), `${name}: no word is cut in two`).toEqual([]);
      if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `odd-${browserName}-${what.replaceAll(" ", "-")}-${name}.png`) });
    };
    await page.goto("/");
    await expect(page.locator("h1")).toBeVisible();
    await shot("home");
    await page.goto("/fix/");
    await shot("fix");
    // the two buttons stay inside the panel they sit in
    const well = (await page.locator(".pl-well").boundingBox())!, last = (await page.locator(".pl-well .pl-go").last().boundingBox())!;
    expect(last.y + last.height).toBeLessThanOrEqual(well.y + well.height + 0.5);
    await give(page, fixture("missed.pdf"));
    await readAll(page, 2);
    await shot("read");
    await page.getByTestId("type-answer").first().fill("two thirds plus one third");
    await shot("cant-tell");
    await page.getByTestId("done-typed").first().click();
    await (await page.getByTestId("add-open").isVisible() ? page.getByTestId("add-open") : page.getByTestId("add-open-page").first()).click();
    await expect(page.getByTestId("add-panel")).toBeVisible();
    await shot("add");
    await page.getByTestId("add-close").click();
    await expect(page.getByTestId("download-pdf")).not.toHaveAttribute("aria-disabled", "true", { timeout: 60_000 });
    await page.getByTestId("download-pdf").click();
    await expect(page.getByTestId("saved")).toBeVisible();
    await shot("saved");
    await page.goto("/how/");
    await shot("how");
  });
}

test("a slow line: while the reader comes down, the wait shows a percentage, and it stays up between files", async ({ page, context }) => {
  let letGo = () => {};
  const held = new Promise<void>((done) => (letGo = done));
  await context.route("**/py/*.whl", async (route) => { await held; await route.continue(); }); // stuck after the first big files
  await page.goto("/fix/");
  await give(page, fixture("missed.pdf"));
  const wait = page.getByTestId("fix-wait");
  const beside = page.locator(".pl-side");
  await expect(beside).toContainText(/setting up the PDF tools, \d+%/, { timeout: 60_000 }); // the next step says a number before its files move
  const stuck = Number((await wait.textContent())?.match(/(\d+)%/)?.[1] ?? 0);
  expect(stuck).toBeGreaterThan(50);
  expect(stuck).toBeLessThan(70);
  await expect(beside).toContainText(`${stuck}%`);
  letGo();
  await readAll(page, 2);
  await expect(wait.filter({ hasText: "%" })).toHaveCount(0); // it is here now, so no number is left
});

test("the Add panel's list of kinds is a box a finger can hit, in Safari too", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/fix/");
  await give(page, fixture("missed.pdf"));
  await readAll(page, 2);
  await (await page.getByTestId("add-open").isVisible() ? page.getByTestId("add-open") : page.getByTestId("add-open-page").first()).click();
  const list = page.locator(".pl-add select").first();
  await expect(list).toBeVisible();
  expect((await list.boundingBox())!.height).toBeGreaterThanOrEqual(44);
  expect(await list.evaluate((el) => getComputedStyle(el).borderRadius)).not.toBe("0px");
});

/** Every width at every text size from normal to double: what goes past the edge, and what is cut in two. */
async function everySize(page: Page) {
  await page.evaluate(async () => {
    await document.fonts.ready;
    document.querySelectorAll("details").forEach((d) => { d.open = true; });
  });
  const bad: string[] = [];
  for (const percent of [100, 115, 125, 137, 150, 165, 180, 200]) {
    await page.evaluate((p) => { document.documentElement.style.fontSize = `${p}%`; }, percent);
    for (const width of [320, 360, 375, 390, 414, 430, 600, 768, 900, 970, 1044, 1118, 1204, 1266, 1440]) {
      await page.setViewportSize({ width, height: 800 });
      const wrong = [...await pastEdge(page), ...await cutWords(page)];
      if (wrong.length) bad.push(`${width}px, ${percent}%: ${wrong.slice(0, 4).join(" | ")}`);
    }
  }
  return bad;
}
for (const url of ["/", "/fix/", "/how/"]) {
  test(`${url} on every width, with text from 100 to 200 percent: nothing past the edge, no word cut in two`, async ({ page }) => {
    await page.goto(url);
    expect(await everySize(page)).toEqual([]);
  });
}
test("a finished file on every width, with text from 100 to 200 percent: nothing past the edge, no word cut in two", async ({ page }) => {
  test.setTimeout(300_000); // 240 sizes, on a busy computer
  await page.goto("/fix/");
  await give(page, fixture("missed.pdf"));
  await readAll(page, 2);
  expect.soft(await everySize(page), "read").toEqual([]);
  await (await page.getByTestId("add-open").isVisible() ? page.getByTestId("add-open") : page.getByTestId("add-open-page").first()).click();
  await expect(page.getByTestId("add-panel")).toBeVisible();
  expect(await everySize(page), "add").toEqual([]);
});
