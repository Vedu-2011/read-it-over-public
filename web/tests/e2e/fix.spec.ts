import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import fs from "node:fs";
import { silentVoice } from "../../lib/silent-voice";
import { forceFirstCantTell, spoken, stubSpeech, tabTo, test } from "./helpers";

/** Waits for the page's opening move and the glow-in to finish, so axe measures the resting layout. */
async function settle(page: Page) {
  await expect.poll(() => page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running" && a.effect?.getComputedTiming().iterations !== Infinity).length), { timeout: 10_000 }).toBe(0);
  await expect.poll(() => page.locator(".pl-page").first().evaluate((el) => (el as HTMLElement).style.transform || "none")).toMatch(/^(none|)$/);
  await page.waitForTimeout(400);
}

async function axeViolations(page: Page) {
  await settle(page);
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

const LIVE_CHECK = /Checked again in your browser: the same 5 readings/;

test("keyboard only: New York page shows its math in under 2 s, the live reader agrees, both downloads, nothing is sent anywhere", async ({ page, baseURL }) => {
  const requests: { method: string; url: string; body: number }[] = [];
  page.on("request", (r) => requests.push({ method: r.method(), url: r.url(), body: (r.postDataBuffer() ?? Buffer.alloc(0)).length }));
  await stubSpeech(page);

  await page.goto("/fix/");
  await expect(page.getByRole("heading", { level: 1, name: "Fix the math in a worksheet PDF" })).toHaveCount(1);
  await tabTo(page, "sample");
  const t0 = Date.now();
  await page.keyboard.press("Enter");

  const heading = page.getByRole("heading", { level: 1, name: "I found 5 pieces of math." });
  await expect(heading).toBeVisible({ timeout: 2_000 });
  await expect(page.getByTestId("math")).toHaveCount(5, { timeout: 2_000 });
  expect(Date.now() - t0).toBeLessThan(2_000);
  await expect(heading).toBeFocused();

  // The live engine runs behind the baked result and must agree with it.
  await expect(page.getByTestId("check")).toHaveText(LIVE_CHECK, { timeout: 90_000 });
  expect(await axeViolations(page)).toEqual([]);

  await tabTo(page, "download-pdf", 60); // Tab stops here even while the PDF is still being written
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  const [pdf] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
  const bytes = fs.readFileSync((await pdf.path())!);
  expect(pdf.suggestedFilename()).toMatch(/read it over\.pdf$/);
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
  expect(bytes.includes(Buffer.from("four fourths"))).toBe(true);
  expect(bytes.includes(Buffer.from("four over four"))).toBe(false);

  await tabTo(page, "download-web");
  const [web] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
  const html = fs.readFileSync((await web.path())!, "utf8");
  expect(html).toContain("<mfrac><mn>4</mn><mn>4</mn></mfrac>");

  await expect(page.getByTestId("count")).toHaveText("5 pieces found, 0 can't tell, 5 put into words, 5 in the fixed PDF.");
  // One line of this file both ways, above the downloads.
  await expect(page.getByTestId("said-before")).toContainText(/The file said[\s\S]*4 4/);
  await expect(page.getByTestId("said-before").locator("mark")).toHaveText(["?", "4 4"]); // the "?" that ran ahead has a tile, as on home
  await expect(page.getByTestId("says-now")).toContainText(/It says now[\s\S]*four fourths/);
  const below = await page.evaluate(() => {
    const top = (id: string) => document.querySelector(`[data-testid="${id}"]`)!.getBoundingClientRect().top;
    return top("download-pdf") > top("pair");
  });
  expect(below).toBe(true);

  // Network proof for "Your file stays on this computer": only GET/HEAD with no body, only this site.
  const origin = new URL(baseURL!).host;
  expect(requests.filter((r) => !["GET", "HEAD"].includes(r.method) || r.body > 0)).toEqual([]);
  const hosts = new Set(requests.filter((r) => r.url.startsWith("http")).map((r) => new URL(r.url).host));
  expect([...hosts]).toEqual([origin]);
});

test("the New York page plays at once; the Today / Fixed switch flips the same spot mid-play", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("play")).toHaveAttribute("aria-label", "Pause"); // nobody pressed play
  await expect.poll(async () => (await spoken(page)).join(" "), { timeout: 20_000 }).toContain("four fourths");
  // the quick test voice lights a piece of math for about a tenth of a second, so look on every frame
  await page.waitForFunction(() => document.querySelectorAll(".pl-math[data-now]").length === 1, null, { polling: "raf", timeout: 5_000 });

  const before = (await spoken(page)).length;
  await page.getByTestId("mode-today-side").click();
  await expect(page.getByTestId("mode-today-side")).toHaveAttribute("aria-checked", "true");
  await expect(page.getByTestId("play")).toHaveAttribute("aria-label", "Pause"); // still playing
  await expect(page.getByTestId("caption")).toContainText("The file says");
  await expect.poll(async () => (await spoken(page)).length).toBeGreaterThan(before);
  // the newest line is read the way the file stores it (digits), not the fixed words
  await expect.poll(async () => (await spoken(page)).at(-1)).toMatch(/\d/);
  const today = (await spoken(page)).at(-1)!;
  expect(today).not.toMatch(/fourths|halves|over/);

  // Arrow keys on the switch flip it back.
  await page.getByTestId("mode-today-side").focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByTestId("mode-fixed-side")).toHaveAttribute("aria-checked", "true");
  await expect(page.getByTestId("mode-fixed-side")).toBeFocused();
});

test("explore a fraction by keyboard: Enter goes in, arrows move, Escape comes out", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  const first = page.getByTestId("math").first();
  await expect(first).toBeVisible({ timeout: 5_000 });
  await first.focus();
  const status = page.getByTestId("status");
  await page.keyboard.press("Enter");
  await expect(status).toHaveText(/top: four/);
  await page.keyboard.press("ArrowDown");
  await expect(status).toHaveText("bottom: four");
  await page.keyboard.press("Escape");
  await expect(status).toHaveText(/Out of the fraction\. four fourths/);
  expect((await spoken(page)).join(" | ")).toContain("bottom: four");
});

test("Can't tell (SAMPLE: first live reading forced) is marked, waits for the teacher, and a typed answer is used", async ({ page }) => {
  await forceFirstCantTell(page);
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();

  await expect(page.getByTestId("math-unsure")).toHaveCount(1, { timeout: 90_000 });
  const need = page.getByTestId("need");
  await expect(need).toHaveCount(1);
  await expect(page.getByTestId("count")).toHaveText("5 pieces found, 1 can't tell, 4 put into words, 4 in the fixed PDF.");

  // Enter on the marked math takes the teacher to its card.
  await page.getByTestId("math-unsure").focus();
  await page.keyboard.press("Enter");
  await expect(need).toBeFocused();

  await need.getByTestId("hear-guess").click();
  await expect.poll(async () => (await spoken(page)).join(" | ")).toContain("four fourths");

  await expect(need.getByTestId("type-answer")).toHaveAttribute("spellcheck", "false"); // some spell checkers send what is typed to a company
  await need.getByTestId("type-answer").fill("four out of four");
  await need.getByTestId("done-typed").click();
  await expect(need).toContainText("It will say: four out of four");
  await expect(page.getByTestId("count")).toHaveText("5 pieces found, 0 can't tell, 5 put into words, 5 in the fixed PDF.");
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 }); // the fix re-runs with the typed words
  await expect(page.getByTestId("says-now")).toContainText("four out of four"); // the finish shows the words just typed
  expect(await axeViolations(page)).toEqual([]);

  const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  const html = fs.readFileSync((await web.path())!, "utf8");
  expect(html).toContain('aria-label="four out of four"');
});

test("the fraction setting changes what is said and what goes into the downloaded PDF", async ({ page }) => {
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("check")).toHaveText(LIVE_CHECK, { timeout: 90_000 });
  await expect(page.getByTestId("style-teacher")).toBeChecked();

  await page.getByTestId("style-over").check();
  await expect(page.getByTestId("status")).toHaveText(/four over four/);
  await expect(page.getByTestId("check")).toHaveText(LIVE_CHECK, { timeout: 90_000 });
  await expect(page.getByTestId("says-now")).toContainText("four over four");
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  const [pdf] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  const bytes = fs.readFileSync((await pdf.path())!);
  expect(bytes.includes(Buffer.from("four over four"))).toBe(true);
  expect(bytes.includes(Buffer.from("four fourths"))).toBe(false);
});

test("a file that isn't a PDF gets a kind message and the New York page", async ({ page }) => {
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles({ name: "notes.pdf", mimeType: "application/pdf", buffer: Buffer.from("hello, not a pdf") });
  const problem = page.getByTestId("problem");
  await expect(problem).toBeVisible();
  await expect(problem).not.toContainText(/Error:|stack|undefined/);
  await page.getByTestId("problem-sample").click();
  await expect(page.getByTestId("math")).toHaveCount(5, { timeout: 5_000 });
});

test("reduced motion: a finished still page, no sweep, nothing waiting on an animation", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/fix/");
  expect(await page.evaluate(() => document.documentElement.classList.contains("mw"))).toBe(false);
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("math")).toHaveCount(5, { timeout: 2_000 });
  await expect(page.locator(".pl-mark")).toHaveCount(0);
  const anims = await page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running").length);
  expect(anims).toBe(0);
});

for (const width of [375, 1440]) {
  test(`axe after opening the New York page at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/fix/");
    await page.getByTestId("sample").click();
    await expect(page.getByTestId("math")).toHaveCount(5, { timeout: 5_000 });
    expect(await axeViolations(page)).toEqual([]);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });
}

/** Every box inside `inside` (or the window) that runs past its right or left side, as "class text" lines. */
async function cutOff(page: Page, sel: string, within: string | null) {
  return page.evaluate(
    ({ sel, within }) => {
      const vw = document.documentElement.clientWidth;
      const out: string[] = [];
      for (const el of document.querySelectorAll<HTMLElement>(sel)) {
        const r = el.getBoundingClientRect();
        if (!r.width || getComputedStyle(el).visibility === "hidden") continue;
        const box = within ? el.closest(within)?.getBoundingClientRect() : null;
        const [left, right] = box ? [box.left, box.right] : [0, vw];
        const tall = box && el.matches(".pl-bubble") && (r.top < box.top - 1 || r.bottom > box.bottom + 1); // the lit words: whole from top to bottom too
        if (r.right > right + 1 || r.left < left - 1 || tall) out.push(`${el.className.split(" ")[0]} "${(el.textContent ?? "").trim().slice(0, 30)}"`);
      }
      return out;
    },
    { sel, within },
  );
}

/** Every tag or bubble that lies over math on another row, as "words over words" lines. */
async function onOtherMath(page: Page) {
  return page.evaluate(() => {
    const boxes = [...document.querySelectorAll<HTMLElement>("[data-box]")].map((el) => el.getBoundingClientRect());
    return [...document.querySelectorAll<HTMLElement>(".pl-tag, .pl-bubble")].flatMap((el) => {
      const t = el.getBoundingClientRect();
      const middle = t.top + t.height / 2;
      const hit = boxes.filter((b) => (b.bottom < middle || b.top > middle) && b.left < t.right - 1 && b.right > t.left + 1 && b.top < t.bottom - 3 && b.bottom > t.top + 3);
      return hit.length ? [`"${el.textContent}" covers math on another row`] : [];
    });
  });
}

for (const [width, height] of [
  [375, 812],
  [1366, 768],
  [1440, 810],
  [1920, 1080],
]) {
  test(`at ${width}x${height} the headline fits the window and every tag stays on its paper and off the other rows`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.addInitScript(silentVoice, { pace: "calm" as const }); // slow enough that each lit bubble stays up to be measured
    await page.goto("/fix/");
    await expect.poll(() => page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running").length), { timeout: 10_000 }).toBe(0);
    expect(await cutOff(page, ".pl-head, .pl-head *", null)).toEqual([]);

    await page.getByTestId("sample").click();
    await expect(page.getByTestId("math")).toHaveCount(5, { timeout: 5_000 });
    for (const mode of ["fixed", "today"]) {
      // on a phone the dock with the switch rests under the pages, above the finish: back up to it, as a person would
      if (mode === "today") await page.evaluate(() => window.scrollTo(0, 0));
      if (mode === "today") await page.getByTestId(width < 1024 ? "mode-today-dock" : "mode-today-side").click();
      for (const math of await page.getByTestId("math").all()) {
        await math.click();
        // the words are always in the caption; on the paper too, when there is room beside the math
        await expect(page.getByTestId(width < 1024 ? "caption-dock" : "caption")).toContainText(/\S/);
        await page.waitForTimeout(350); // the lit bubble grows in
        expect(await cutOff(page, ".pl-tag, .pl-bubble", ".pl-page")).toEqual([]);
        expect(await onOtherMath(page)).toEqual([]);
        expect(await page.locator(".pl-page").evaluate((el) => el.scrollTop), "the print never moves inside its frame").toBe(0);
      }
    }
  });
}

test("while the voice reads, the page never zooms: all of its math stays inside its paper (375px)", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.addInitScript(silentVoice, { pace: "calm" as const });
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(path.resolve(__dirname, "../fixtures/mixed.pdf"));
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  const measure = () =>
    page.evaluate(() => {
      const marks = [...document.querySelectorAll<HTMLElement>(".pl-page button[data-id]")];
      const boxes = marks.map((m) => [m.getBoundingClientRect(), m.closest(".pl-page")!.getBoundingClientRect()]);
      return {
        outside: Math.max(...boxes.map(([b, f]) => Math.max(f.left - b.left, b.right - f.right, f.top - b.top, b.bottom - f.bottom))),
        sizes: boxes.map(([b]) => `${Math.round(b.width)}x${Math.round(b.height)}`).join(" "),
      };
    });
  const before = await measure();
  await page.getByTestId("play-dock").click();
  for (let k = 0; k < 40; k++) {
    const now = await measure();
    expect(now.outside, "no math leaves its paper").toBeLessThanOrEqual(12); // a finger's tap area may hang a little over the edge
    expect(now.sizes, "and none of it changes size").toBe(before.sizes);
    await page.waitForTimeout(100);
  }
  await expect(page.getByTestId("play-dock")).toHaveAccessibleName("Pause"); // it was reading all along
});

test("on a phone the play bar never lies on the finish headline or its numbers, and stays in reach (375px)", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.addInitScript(silentVoice, { pace: "calm" as const });
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(path.resolve(__dirname, "../fixtures/mixed.pdf")); // three pages: the voice goes on for the whole walk
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await expect(page.getByTestId("count-pdf")).toBeVisible({ timeout: 60_000 });
  await page.waitForTimeout(1300); // the glide to the first math is over
  /** Goes down past the finish in small steps, from where the bar still lies over the pages: how much of the headline and numbers the bar covers at worst, and where the bar can be pressed. */
  const walk = () =>
    page.evaluate(async () => {
      const play = document.querySelector<HTMLElement>("[data-testid=play-dock]")!;
      const bar = document.querySelector(".pl-dock")!;
      const seen = { covered: 0, reached: 0, afterFinish: 0, steps: 0 };
      const from = scrollY + document.querySelector(".pl-band-top")!.getBoundingClientRect().top - innerHeight - 400;
      const end = document.documentElement.scrollHeight - innerHeight;
      for (let y = Math.max(0, from); y <= end; y += 40) {
        window.scrollTo({ top: y, behavior: "instant" });
        await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
        const b = bar.getBoundingClientRect();
        const said = document.querySelector(".pl-band-top")!.getBoundingClientRect();
        const p = play.getBoundingClientRect();
        const hit = document.elementFromPoint(p.x + p.width / 2, p.y + p.height / 2);
        const reached = !!hit && play.contains(hit);
        seen.steps++;
        seen.covered = Math.max(seen.covered, Math.min(b.bottom, said.bottom, innerHeight) - Math.max(b.top, said.top, 0));
        if (reached) seen.reached++;
        if (reached && said.bottom < b.top) seen.afterFinish++;
      }
      return seen;
    });
  const quiet = await walk();
  expect(quiet.covered, "quiet: nothing covered").toBeLessThanOrEqual(0);
  expect(quiet.reached, "the bar is there until it has scrolled off above the finish").toBeGreaterThan(5);

  await page.evaluate(() => window.scrollTo(0, 0));
  await page.getByTestId("play-dock").click();
  const reading = await walk();
  await expect(page.getByTestId("play-dock")).toHaveAccessibleName("Pause"); // it was reading all along
  expect(reading.covered, "while it reads: nothing covered").toBeLessThanOrEqual(0);
  expect(reading.afterFinish, "Pause is still in reach below the numbers").toBeGreaterThan(0);
});
