import AxeBuilder from "@axe-core/playwright";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { HERO_AFTER, HERO_BEFORE } from "../../lib/hear";
import { forceFirstCantTell, spoken, stubSpeech, tabTo, test } from "./helpers";

// The Fix page is a tool: what it does, a real result and a sample that plays are all on the first screen.
// And the home page's first screen: / has one sentence and one button, /?first=a is the headline alone.
const SIZES = [[375, 812], [390, 844], [768, 1024], [1024, 768], [1366, 768], [1440, 810], [1920, 1080]] as const;
const PHONE_FOLD_PX = 812;

const still = (page: Page) =>
  expect.poll(() => page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running" && a.effect?.getComputedTiming().iterations !== Infinity).length), { timeout: 10_000 }).toBe(0);
const axe = async (page: Page) => {
  await still(page);
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
};
const sideways = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

for (const [width, height] of SIZES) {
  test(`the tool, the sample and the result are all on the first screen (${width}x${height})`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/fix/");
    await still(page);
    for (const id of ["steps", "choose", "sample", "limits", "preview", "preview-play"]) {
      const box = (await page.getByTestId(id).boundingBox())!;
      expect(box.y + box.height, `${id} ends below the first screen`).toBeLessThanOrEqual(Math.max(height, PHONE_FOLD_PX) + 1);
    }
    const [choose, sample] = [(await page.getByTestId("choose").boundingBox())!, (await page.getByTestId("sample").boundingBox())!];
    expect(Math.abs(choose.width - sample.width)).toBeLessThan(2); // the sample is as big as the file button
    expect(Math.abs(choose.height - sample.height)).toBeLessThan(2);
    expect(await sideways(page)).toBeLessThanOrEqual(0);
  });
}

test("the result before any file: the marks in the file's own order next to the fixed words, and one button plays both", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  const show = page.getByTestId("preview");
  await expect(show.locator(".pl-show-was")).toHaveText(/The file says\s*\? 4 4\s*$/);
  await expect(show.locator(".pl-show-now")).toHaveText(/After Read It Over\s*four fourths\s*$/);
  await expect(page.locator("main")).not.toContainText(/screen readers? (says?|reads?)/i); // no screen reader was tested
  await tabTo(page, "preview-play");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("preview-play")).toHaveText("Stop");
  await expect.poll(() => spoken(page), { timeout: 20_000 }).toEqual([HERO_BEFORE, HERO_AFTER]);
  await expect(page.getByTestId("preview-play")).toHaveText("Hear both", { timeout: 20_000 });
});

test("the three steps say where I am: add, check, download", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 810 });
  await page.goto("/fix/");
  const here = page.getByTestId("steps").locator('[aria-current="step"]');
  await expect(page.getByTestId("steps").locator("li")).toHaveText([/Add a PDF/, /Check/, /Download/]);
  await expect(here).toHaveText(/Add a PDF/);
  await page.getByTestId("sample").click();
  await expect(here).toHaveText(/Check/);
  await page.getByTestId("download-pdf").scrollIntoViewIfNeeded();
  await expect(here).toHaveText(/Download/);
});

test("under the drop area: the file stays here, and what I can't read yet", async ({ page }) => {
  await page.goto("/fix/");
  await expect(page.getByTestId("limits")).toHaveText("Your file stays on this computer. I can’t read graphs, tables or scanned pages yet. If a PDF already has reading tags, I keep them and add math where it’s safe.");
});

test("another file after the sample does not start talking by itself", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect.poll(async () => (await spoken(page)).length).toBeGreaterThan(0);
  await page.getByTestId("again").click();
  await page.waitForTimeout(400);
  const heard = (await spoken(page)).length;
  await page.getByTestId("file-input").setInputFiles(path.join(__dirname, "..", "fixtures", "crowded.pdf"));
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 90_000 });
  await page.waitForTimeout(1500);
  expect((await spoken(page)).length).toBe(heard);
});

test("a file picked while the sample opens behind the file window still arrives", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  const chooser = page.waitForEvent("filechooser");
  await page.getByTestId("choose").click();
  const picked = await chooser; // the file window is up
  await page.getByTestId("sample").dispatchEvent("click");
  await expect(page.getByTestId("headline")).toHaveText("I found 5 pieces of math.", { timeout: 30_000 });
  await picked.setFiles(path.join(__dirname, "..", "fixtures", "crowded.pdf"));
  await expect(page.getByTestId("headline")).toHaveText("I found 7 pieces of math.", { timeout: 90_000 });
});

test("home: opening the sample in a new tab leaves nothing behind in this one", async ({ page, context }) => {
  await stubSpeech(page);
  await page.goto("/");
  const tab = context.waitForEvent("page");
  await page.getByTestId("hear-worksheet").click({ modifiers: ["ControlOrMeta"] });
  await (await tab).close();
  // the click above can scroll the page while the button is still sliding in, and the menu hides on the way down: scroll up like a reader would
  await page.mouse.wheel(0, -3000);
  await expect(page.locator("html")).toHaveAttribute("data-head", "top");
  await page.getByRole("link", { name: "Fix a worksheet" }).first().click();
  await expect(page.getByTestId("choose")).toBeVisible();
  await page.waitForTimeout(1500);
  await expect(page.getByTestId("choose")).toBeVisible();
  expect(await spoken(page)).toEqual([]);
});

test("the frame on a can't tell card is orange while it waits and blue once I answer (SAMPLE: first reading forced)", async ({ page }) => {
  await forceFirstCantTell(page);
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  const need = page.getByTestId("need");
  await expect(need).toHaveCount(1, { timeout: 90_000 });
  const color = () => page.getByTestId("need-frame").evaluate((el) => getComputedStyle(el).boxShadow.match(/rgb\([^)]*\)/)?.[0]);
  const token = (name: string) => page.evaluate((n) => {
    const probe = document.body.appendChild(document.createElement("i"));
    probe.style.color = `var(${n})`;
    const c = getComputedStyle(probe).color;
    probe.remove();
    return c;
  }, name);
  expect(await color()).toBe(await token("--persimmon"));
  for (const width of [1440, 1100, 768, 375]) { // the picture of the marks never runs over the guess beside it
    await page.setViewportSize({ width, height: 810 });
    const [marks, room] = [(await page.locator(".pl-need-marks").boundingBox())!, (await page.locator(".pl-need-crop").boundingBox())!];
    expect(marks.x).toBeGreaterThanOrEqual(room.x - 1);
    expect(marks.x + marks.width, `the marks run over their card at ${width}`).toBeLessThanOrEqual(room.x + room.width + 1);
  }
  await need.getByTestId("type-answer").fill("four out of four");
  await need.getByTestId("done-typed").click();
  await expect.poll(color).toBe(await token("--cobalt"));
  // one name for one state, everywhere it is written
  await expect(page.locator("main")).not.toContainText(/needs? you\b|left for you|needs? a person/i);
});

test("on a phone the pause button stays while the voice is still going, down to the footer that is cut away", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("play-dock")).toHaveAttribute("aria-label", "Pause");
  const gone = await page.evaluate(async () => {
    const button = document.querySelector('[data-testid="play-dock"]')!;
    let away = 0;
    while (button.getAttribute("aria-label") === "Pause") {
      if (document.querySelector(".pl-dock")!.hasAttribute("data-away")) away++;
      await new Promise((r) => setTimeout(r, 50));
    }
    return away;
  });
  expect(gone).toBe(0);
  const said = (await spoken(page)).join(" ");
  expect(said).toContain("four halves"); // the last answer was read
  expect(said).not.toMatch(/Session 1|GO ON/i); // the foot of the page is not part of the question
});

/** Every line said since `from`, once the voice has come to its own end. */
const toTheEnd = async (page: Page, from = 0) => {
  await expect(page.getByTestId("play")).toHaveAttribute("aria-label", "Pause");
  await expect(page.getByTestId("play")).toHaveAttribute("aria-label", /^Play the page/, { timeout: 60_000 });
  return (await spoken(page)).slice(from);
};

test("the sample reads Question 16 to its end, keeps its words on the page, and the switch then reads the other side", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  const fixed = await toTheEnd(page);
  expect(fixed.join(" ")).toContain("four fourths");
  await expect(page.locator(".pl-tag")).toHaveCount(5); // a still page goes on showing what each piece says
  await page.getByTestId("mode-today-side").click();
  const today = await toTheEnd(page, fixed.length);
  expect(today[0]).toMatch(/Which fraction/); // from the question, not from where the voice stopped
  expect(today.join(" ")).not.toMatch(/fourths|halves/);
  await expect(page.locator(".pl-tag").first()).not.toContainText("fourths");
});

test("the sample: a switch late in the answers starts the question again, and a switch while paused stays quiet", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect.poll(async () => (await spoken(page)).join(" "), { timeout: 20_000 }).toContain("two halves"); // answer B
  const before = (await spoken(page)).length;
  await page.getByTestId("mode-today-side").click();
  await expect.poll(async () => (await spoken(page)).slice(before).some((s) => /Which fraction/.test(s))).toBe(true);
  await page.getByTestId("play").click();
  await expect(page.getByTestId("play")).toHaveAttribute("aria-label", /^Play the page/);
  const quiet = (await spoken(page)).length;
  await page.getByTestId("mode-fixed-side").click();
  await page.waitForTimeout(800);
  expect((await spoken(page)).length).toBe(quiet);
});

test("on a phone the sample comes to rest with its heading whole or out of sight, never cut", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect.poll(async () => (await spoken(page)).length, { timeout: 20_000 }).toBeGreaterThan(0);
  await page.waitForTimeout(2000); // the first glide to the page is over
  const title = (await page.getByTestId("headline").boundingBox())!;
  expect(title.y >= 0 || title.y + title.height <= 0, `the heading is cut at ${title.y}`).toBe(true);
  // when the voice ends and new lines come in above the page, the page stays where it is
  const at = () => page.locator(".pl-page").evaluate((el) => el.getBoundingClientRect().top);
  const before = await at();
  await expect(page.getByTestId("check")).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId("play-dock")).toHaveAttribute("aria-label", /^Play the page/, { timeout: 60_000 });
  await page.waitForTimeout(500);
  expect(Math.abs((await at()) - before)).toBeLessThan(3);
});

for (const [width, height] of SIZES) {
  test(`while the sample plays, its words sit over the fraction in the question and never past the edge of the paper (${width}x${height})`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await stubSpeech(page);
    await page.goto("/fix/");
    await page.getByTestId("sample").click();
    const words = page.locator('.pl-tag:has-text("four fourths"), .pl-bubble:has-text("four fourths")').first();
    await expect(words).toHaveAttribute("data-side", "above", { timeout: 90_000 });
    const past = await page.evaluate(async () => {
      const out: string[] = [];
      const end = performance.now() + 5000;
      while (performance.now() < end) {
        const paper = document.querySelector(".pl-page")!.getBoundingClientRect();
        for (const el of document.querySelectorAll(".pl-tag, .pl-bubble")) {
          const r = el.getBoundingClientRect();
          if (r.right > paper.right + 1 || r.left < paper.left - 1) out.push(`${el.textContent} ${Math.round(r.left)}..${Math.round(r.right)}`);
        }
        await new Promise((r) => setTimeout(r, 60));
      }
      return out;
    });
    expect(past).toEqual([]);
  });
}

test("home, first screen A (/?first=a): the headline and the fraction, nothing else", async ({ page }) => {
  await page.goto("/?first=a");
  await expect(page.getByTestId("hear-fraction")).toBeVisible();
  await expect(page.getByTestId("hero-more")).toHaveCount(0);
  expect(await page.locator(".hero a, .hero button:visible").count()).toBe(1);
});

for (const [width, height] of SIZES) {
  test(`home, first screen B: one sentence and one button, on the first screen, off the headline (${width}x${height})`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const line = page.locator(".hero-line:visible").last();
    await page.goto("/");
    const more = page.getByTestId("hero-more");
    await expect(more).toBeVisible();
    await still(page);
    const box = (await more.boundingBox())!;
    expect(box.y + box.height).toBeLessThanOrEqual(height);
    const letters = await line.evaluate((el) => { // the letters end well above the line box
      const r = el.getBoundingClientRect();
      return r.top + r.height * 0.9;
    });
    expect(box.y - letters).toBeGreaterThanOrEqual(width < 768 ? 24 : 1); // on a phone the sentence has air above it
    expect(await sideways(page)).toBeLessThanOrEqual(0);
  });
}

test("home, first screen B: the button opens the New York page already playing, by keyboard too, and axe finds nothing", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/");
  await expect(page.getByTestId("hero-more")).toBeVisible();
  expect(await axe(page)).toEqual([]);
  await tabTo(page, "hear-worksheet");
  await page.keyboard.press("Enter");
  await page.waitForURL("**/fix/");
  await expect(page.getByTestId("headline")).toHaveText("I found 5 pieces of math.");
  await expect.poll(async () => (await spoken(page)).length, { timeout: 10_000 }).toBeGreaterThan(0);
  // coming back to /fix the plain way shows the tool, not the sample again
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Home" }).click();
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Fix a worksheet" }).click();
  await expect(page.getByTestId("choose")).toBeVisible();
});
