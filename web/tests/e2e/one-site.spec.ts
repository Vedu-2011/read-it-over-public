import fs from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { forceFirstCantTell, spoken, test } from "./helpers";

// The whole site as one visit: home, the worksheet player and How, walked the way a judge would.
const FIRST_WORDS_MS = 10_000;
const PAGES = ["/", "/fix/", "/how/"];

/** Rolls down the open page like a hand on a wheel, to the end. */
async function scrollThrough(page: Page) {
  for (let i = 0; i < 60; i++) {
    await page.mouse.wheel(0, 700);
    await page.waitForTimeout(40);
    if (await page.evaluate(() => window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 4)) return;
  }
}

/** Drops crowded.pdf (7 pieces of math) on the open home page. */
async function dropOnHome(page: Page) {
  const file = fs.readFileSync(path.join(__dirname, "..", "fixtures", "crowded.pdf")).toString("base64");
  await page.evaluate((b64) => {
    const dt = new DataTransfer();
    dt.items.add(new File([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], "crowded.pdf", { type: "application/pdf" }));
    window.dispatchEvent(new DragEvent("drop", { dataTransfer: dt, bubbles: true, cancelable: true }));
  }, file);
}

for (const [width, height] of [[1440, 900], [375, 812]]) {
  test(`a judge's visit at ${width}: show the fix, hear it, open the fixer, first words within 10 seconds, answer a can't tell, download (SAMPLE: first reading forced)`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    await forceFirstCantTell(page);
    await page.setViewportSize({ width, height });

    await page.goto("/");
    await page.getByTestId("show-fix").click();
    await page.getByTestId("hear-it").click();
    await expect.poll(async () => (await spoken(page)).join(" ")).toContain("Which fraction is equivalent to four fourths?");
    await page.mouse.move(width / 2, height / 2);
    await scrollThrough(page);
    await expect(page.getByTestId("choose-own")).toBeInViewport();
    await page.evaluate(() => window.scrollTo(0, 0));

    const before = (await spoken(page)).length;
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Fix a worksheet" }).click();
    await page.waitForURL("**/fix/");
    const opened = Date.now();
    await page.locator('[data-testid="sample"]:visible').first().click();
    await expect.poll(async () => (await spoken(page)).length, { intervals: [50] }).toBeGreaterThan(before);
    expect(Date.now() - opened).toBeLessThan(FIRST_WORDS_MS);
    await expect(page.locator(".pl-caption-word:visible").first()).toBeVisible(); // a word is lit

    await page.getByTestId("type-answer").first().fill("four out of four", { timeout: 90_000 });
    await page.getByTestId("done-typed").first().click();
    await expect(page.getByTestId("need").first()).toContainText("It will say: four out of four");
    const save = page.getByTestId("download-pdf");
    await expect(save).toBeEnabled({ timeout: 60_000 });
    const [pdf] = await Promise.all([page.waitForEvent("download"), save.click()]);
    expect(fs.readFileSync((await pdf.path())!).includes(Buffer.from("four out of four"))).toBe(true);

    // and on to How, and home again: nowhere to get stuck
    await page.evaluate(() => window.scrollTo(0, 0));
    // on a phone the header has room for two links, so How is in the footer
    await page.getByRole(width > 860 ? "navigation" : "contentinfo").getByRole("link", { name: "How it works" }).click();
    await page.waitForURL("**/how/");
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Home" }).click();
    await expect(page.getByTestId("try-sample")).toBeVisible();
    expect(errors).toEqual([]);
  });
}

test("a PDF dropped on the home page opens in the fixer and is read", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.waitForLoadState("networkidle");
  await dropOnHome(page);
  await page.waitForURL("**/fix/");
  await expect(page.locator(".pl-file")).toHaveText("crowded.pdf", { timeout: 60_000 });
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 60_000 });
});

test("a PDF chosen on the home page opens in the fixer and is read", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("own-input").setInputFiles(path.join(__dirname, "..", "fixtures", "crowded.pdf"));
  await page.waitForURL("**/fix/");
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 60_000 });
});

test("one site: the same header, footer, letters and paper on every page", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const looks = [];
  for (const url of PAGES) {
    await page.goto(url);
    looks.push(await page.evaluate(() => {
      const nav = document.querySelectorAll("nav");
      const css = (el: Element) => { const s = getComputedStyle(el); return [s.fontFamily, s.color, s.backgroundColor].join(" | "); };
      return {
        navs: nav.length,
        links: [...nav[0].querySelectorAll("a")].map((a) => a.getAttribute("href")),
        foot: document.querySelector(".site-foot")?.textContent,
        body: css(document.body),
        h1: getComputedStyle(document.querySelector("h1")!).fontFamily,
      };
    }));
  }
  expect(looks[0].navs).toBe(1);
  expect(looks[1]).toEqual(looks[0]);
  expect(looks[2]).toEqual(looks[0]);
});

/** A voice that behaves like a real one in a bad moment. It makes no sound: it only writes down what was asked of it. */
async function troubledVoice(page: Page, breaks: boolean) {
  await page.addInitScript((broken) => {
    const calls: string[] = [];
    Object.assign(window, { __calls: calls });
    const synth = window.speechSynthesis; // already the silent one
    let last: SpeechSynthesisUtterance | null = null;
    const report = (u: SpeechSynthesisUtterance, error: string) => setTimeout(() => u.onerror?.(Object.assign(new Event("error"), { error }) as SpeechSynthesisErrorEvent), 20);
    synth.speak = (u) => {
      if (!u.text) return; // the empty line that wakes the voice in Safari says nothing
      calls.push(`speak ${u.text}`);
      last = u;
      if (broken) report(u, "synthesis-failed");
    };
    synth.cancel = () => {
      calls.push("cancel");
      if (last) report(last, "canceled");
      last = null;
    };
  }, breaks);
}
const calls = (page: Page) => page.evaluate(() => (window as unknown as { __calls: string[] }).__calls);

test("one press right after another on home: the late goodbye of the first line never cuts off the second", async ({ page }) => {
  await troubledVoice(page, false);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const press = (id: string) => page.getByTestId(id).evaluate((el: HTMLElement) => el.click());
  await press("hear-it");
  await press("show-fix"); // stops the first line
  await press("hear-it");
  await page.waitForTimeout(300);
  const heard = await calls(page);
  expect(heard.filter((c) => c.startsWith("speak"))).toHaveLength(2);
  expect(heard.at(-1)).toMatch(/^speak/);
  await expect(page.getByTestId("hear-it")).toHaveText("Stop"); // and the button still knows it is talking
});

test("a voice that breaks: the words keep lighting up one by one and the page says why there is no sound", async ({ page }) => {
  await troubledVoice(page, true);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/fix/");
  await page.evaluate(() => {
    const lit: string[] = [];
    Object.assign(window, { __lit: lit });
    new MutationObserver(() => {
      const word = document.querySelector('[data-testid="caption"] .pl-caption-word')?.textContent;
      if (word && word !== lit.at(-1)) lit.push(word);
    }).observe(document.body, { subtree: true, childList: true, characterData: true });
  });
  await page.getByTestId("sample").click(); // it plays at once
  await expect(page.getByTestId("no-voice").first()).toBeVisible();
  // word by word along the first line, not racing down the page
  await expect.poll(() => page.evaluate(() => (window as unknown as { __lit: string[] }).__lit.join(" ")), { timeout: 20_000 }).toContain("16 Which fraction is equivalent to four fourths ?"); // the sample starts at Question 16
  expect((await calls(page)).filter((c) => c.startsWith("speak"))).toHaveLength(1);
  // the voice is back: the next press on the math clears the message
  await page.evaluate(() => { window.speechSynthesis.speak = (u) => void setTimeout(() => u.onstart?.(new Event("start") as SpeechSynthesisEvent), 20); });
  await page.locator('.pl-math:visible').first().click();
  await expect(page.getByTestId("no-voice")).toHaveCount(0);
});

test("leaving /fix in the middle of a file and dropping another on home: only the new one is read", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(path.join(__dirname, "..", "fixtures", "mixed.pdf"));
  await expect(page.locator(".pl-file")).toHaveText("mixed.pdf");
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Home" }).click();
  await expect(page.getByTestId("try-sample")).toBeVisible();
  await dropOnHome(page);
  await expect(page.locator(".pl-file")).toHaveText("crowded.pdf", { timeout: 60_000 });
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 60_000 });
});

test("leaving /fix while a slow file is still coming off the disk: it never reaches the reader", async ({ page }) => {
  await page.addInitScript(() => {
    const opened: string[] = [];
    let release = () => {};
    const held = new Promise<void>((r) => (release = r));
    Object.assign(window, { __opened: opened, __release: () => release() });
    const read = File.prototype.arrayBuffer;
    File.prototype.arrayBuffer = async function (this: File) {
      if (this.name === "mixed.pdf") await held; // a file in the cloud
      return read.call(this);
    };
    const post = Worker.prototype.postMessage;
    Worker.prototype.postMessage = function (this: Worker, m: { cmd?: string; name?: string }, t: StructuredSerializeOptions) {
      if (m.cmd === "open") opened.push(m.name!);
      post.call(this, m, t);
    } as typeof post;
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(path.join(__dirname, "..", "fixtures", "mixed.pdf"));
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Home" }).click();
  await expect(page.getByTestId("try-sample")).toBeVisible();
  await dropOnHome(page);
  await expect(page.locator(".pl-file")).toHaveText("crowded.pdf", { timeout: 60_000 });
  await page.evaluate(() => (window as unknown as { __release: () => void }).__release());
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 60_000 });
  await page.waitForTimeout(500);
  expect(await page.evaluate(() => (window as unknown as { __opened: string[] }).__opened)).toEqual(["crowded.pdf"]);
});
