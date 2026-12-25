import { expect, type Page } from "@playwright/test";
import path from "node:path";
import { forceFirstCantTell, spoken, stubSpeech, test } from "./helpers";

// What a strict reader stumbled over on the Fix page (Dec 24, 2026): nothing said it was saved, a slow line lost the
// first press, answers were gone without a word, and the page pulled against the reader's own scrolling.
const fixture = (name: string) => path.resolve(__dirname, "../fixtures", name);
const choose = (page: Page, name: string) => page.getByTestId("file-input").setInputFiles(fixture(name));

/** SAMPLE: the page's own code comes in late, the way it does on a slow line. */
async function slowCode(page: Page, ms = 2500) {
  await page.route("**/_next/static/chunks/**", async (route) => {
    await new Promise((r) => setTimeout(r, ms));
    await route.continue().catch(() => {});
  });
}

/** SAMPLE: the first reading of each page is forced to Can't tell, and the first one is answered. */
async function mixedWithAnAnswer(page: Page, open = () => page.goto("/fix/") as Promise<unknown>) {
  await forceFirstCantTell(page);
  await stubSpeech(page);
  await open();
  await choose(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await page.getByTestId("type-answer").first().fill("zebra words");
  await page.getByTestId("done-typed").first().click();
  await expect(page.getByTestId("need").first()).toContainText("It will say: zebra words");
}

test("a press on the sample before the page's code is here is kept, and the button says so at once", async ({ page }) => {
  await stubSpeech(page);
  await slowCode(page);
  await page.goto("/fix/", { waitUntil: "commit" });
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("sample")).toContainText("Opening the New York page", { timeout: 1000 });
  await expect(page.getByTestId("headline")).toHaveText("I found 5 pieces of math.", { timeout: 60_000 });
});

test("a press on Choose a PDF before the page's code is here opens the file window, and the file is read", async ({ page }) => {
  await slowCode(page);
  await page.goto("/fix/", { waitUntil: "commit" });
  const window = page.waitForEvent("filechooser");
  await page.getByTestId("choose").click();
  await (await window).setFiles(fixture("crowded.pdf"));
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 90_000 });
});

test("saved is said on the screen under the buttons, and goes away once the answers change", async ({ page }) => {
  await mixedWithAnAnswer(page);
  await expect(page.getByTestId("saved")).toHaveCount(0);
  await expect(page.getByTestId("can-miss")).toHaveText("I can miss some. Please look before you hand this out.");
  const [headline, miss] = [(await page.locator("#pl-finish-title").boundingBox())!, (await page.getByTestId("can-miss").boundingBox())!];
  expect(miss.y, "right under the headline").toBeGreaterThanOrEqual(headline.y + headline.height);
  expect(miss.y - headline.y - headline.height).toBeLessThan(40);
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  const saved = page.getByTestId("saved");
  await expect(saved).toHaveText("Fixed PDF saved. Check your downloads.");
  const [line, button] = [(await saved.boundingBox())!, (await page.getByTestId("download-pdf").boundingBox())!];
  expect(line.y).toBeGreaterThanOrEqual(button.y + button.height);
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  await expect(saved).toHaveText("Web copy saved. Check your downloads.");
  await page.getByTestId("need").first().getByRole("button", { name: "Change" }).click();
  await expect(saved).toHaveCount(0);
});

test("answers that are in no saved file: every way out asks, and no is no", async ({ page }) => {
  const asked: string[] = [];
  let yes = false;
  page.on("dialog", (d) => {
    asked.push(`${d.type()}: ${d.message()}`);
    return yes ? d.accept() : d.dismiss();
  });
  await mixedWithAnAnswer(page);
  const kept = async (times: number) => {
    await expect.poll(() => asked.length).toBe(times);
    await expect(page).toHaveURL(/\/fix\/?$/);
    await expect(page.getByTestId("need").first()).toContainText("It will say: zebra words");
  };
  await page.getByTestId("again").click();
  await kept(1);
  expect(asked[0]).toBe("confirm: Your answers are not in a saved file yet. If you go on, they are gone.");
  await page.getByRole("link", { name: "How it works" }).first().click();
  await kept(2);
  await choose(page, "crowded.pdf");
  await kept(3);
  await page.evaluate(() => location.reload()).catch(() => {});
  await kept(4);
  expect(asked[3]).toMatch(/^beforeunload/);

  // once they are in a saved file there is nothing to ask
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  yes = true;
  await page.getByRole("link", { name: "How it works" }).first().click();
  await expect(page).toHaveURL(/\/how\/?/);
  expect(asked.length).toBe(4);
});

test("math the engine has no words for: the page stays up, and asks for the words", async ({ page }) => {
  await forceFirstCantTell(page, true);
  await stubSpeech(page);
  const broke: string[] = [];
  page.on("pageerror", (err) => broke.push(err.message));
  await page.goto("/fix/");
  await choose(page, "mixed.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  const need = page.getByTestId("need").first();
  await expect(need).toContainText("I don't have a guess for this one.");
  await expect(need).toContainText("There's a symbol here I don't know yet.");
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  await need.getByTestId("type-answer").fill("zebra words");
  await need.getByTestId("done-typed").click();
  await expect(need).toContainText("It will say: zebra words");
  expect(broke).toEqual([]);
});

test("saying fractions another way after saving is no reason to ask: the answers are in the file", async ({ page }) => {
  const asked: string[] = [];
  page.on("dialog", (d) => (asked.push(d.message()), d.dismiss()));
  await mixedWithAnAnswer(page);
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  await page.getByTestId("style-over").check({ force: true });
  await expect(page.getByTestId("saved")).toHaveCount(0); // that file says fractions the old way
  await page.getByRole("link", { name: "How it works" }).first().click();
  await expect(page).toHaveURL(/\/how\/?/);
  expect(asked).toEqual([]);
});

test("the browser's Back asks too, when I came from the home page", async ({ page }) => {
  await mixedWithAnAnswer(page, async () => {
    await page.goto("/");
    await page.getByRole("link", { name: "Fix a worksheet" }).first().click();
  });
  const asked = page.waitForEvent("dialog").then(async (d) => (await d.dismiss(), d.message()));
  await page.evaluate(() => window.history.back());
  expect(await asked).toContain("not in a saved file yet");
  await expect(page).toHaveURL(/\/fix\/?$/);
  await expect(page.getByTestId("need").first()).toContainText("It will say: zebra words");
});

test("two files dropped together: the first PDF opens, and the page says so", async ({ page }) => {
  await page.goto("/fix/");
  await expect(page.getByTestId("drop-size")).toHaveText("up to 25 MB");
  const files = ["not-a.pdf", "crowded.pdf"];
  const bytes = (await import("node:fs")).readFileSync(fixture("crowded.pdf")).toString("base64");
  await page.evaluate(([names, b64]) => {
    const data = Uint8Array.from(atob(b64 as string), (c) => c.charCodeAt(0));
    const dt = new DataTransfer();
    dt.items.add(new File(["hello"], "notes.txt", { type: "text/plain" }));
    for (const n of names as string[]) dt.items.add(new File([data], n, { type: "application/pdf" }));
    for (const type of ["dragenter", "dragover", "drop"]) window.dispatchEvent(new DragEvent(type, { dataTransfer: dt, bubbles: true, cancelable: true }));
  }, [files, bytes] as const);
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 90_000 });
  await expect(page.locator(".pl-file")).toHaveText("not-a.pdf");
  await expect(page.getByTestId("one-at-a-time")).toHaveText("I open one PDF at a time, so I opened the first. Drop the next one after.");
});

for (const width of [375, 1440]) {
  test(`my own scrolling wins while the voice reads, until I press Play again (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await stubSpeech(page);
    await page.goto("/fix/");
    await choose(page, "mixed.pdf");
    await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
    const play = page.getByTestId(width < 1024 ? "play-dock" : "play");
    await play.click();
    await expect.poll(async () => (await spoken(page)).length, { timeout: 15_000 }).toBeGreaterThan(1);
    await page.mouse.move(width / 2, 300);
    await page.mouse.wheel(0, 700);
    await expect.poll(async () => page.evaluate(() => window.scrollY)).toBeGreaterThan(0); // a busy computer scrolls late
    await page.waitForTimeout(300);
    const at = await page.evaluate(() => window.scrollY);
    const heard = (await spoken(page)).length;
    await expect.poll(async () => (await spoken(page)).length, { timeout: 15_000 }).toBeGreaterThan(heard + 2); // it reads on
    expect(await page.evaluate(() => window.scrollY)).toBe(at); // and the page stays where I put it
    await play.click();
    await play.click();
    await expect.poll(async () => page.evaluate(() => window.scrollY), { timeout: 15_000 }).not.toBe(at);
  });
}

test("a calm page: soft shadows only under paper, cards and buttons, no blur, and nothing moves by itself", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  const loud = () =>
    page.evaluate(() => {
      const found = new Set<string>();
      for (const el of document.querySelectorAll<HTMLElement>("main *")) {
        const s = getComputedStyle(el);
        const name = el.className?.toString().split(" ")[0] || el.tagName;
        // the worksheet, its cards and the buttons lie on the colored fields (the Dec 24 design); nothing else may lift off the page
        const lies = el.matches(".btn, .pl-show, .pl-page, .pl-play, .pl-bubble, .pl-style, .pl-dock");
        for (const shadow of s.boxShadow.split(/,(?![^(]*\))/)) {
          const [x, y, blur, spread] = (shadow.replace(/rgba?\([^)]*\)|color\([^)]*\)|oklch\([^)]*\)|inset/g, "").match(/-?[\d.]+px/g) ?? []).map(parseFloat);
          if (lies && !x && y > 0 && spread <= 0) continue; // falls straight down and never spreads: a shadow, not a glow
          if (blur > 0 || x || y) found.add(`${name} shadow ${shadow.trim()}`);
        }
        if (s.filter !== "none" || s.backdropFilter !== "none") found.add(`${name} filter`);
        if (s.textShadow !== "none") found.add(`${name} text shadow`);
      }
      for (const a of document.getAnimations()) found.add(`moves: ${(a.effect as KeyframeEffect).target?.className}`);
      return [...found];
    });
  expect(await loud()).toEqual([]);
  await page.getByTestId("sample").click();
  await expect.poll(async () => (await spoken(page)).length, { timeout: 15_000 }).toBeGreaterThan(1);
  expect(await loud()).toEqual([]);
  await page.getByTestId("finish").scrollIntoViewIfNeeded();
  expect(await loud()).toEqual([]);
});
