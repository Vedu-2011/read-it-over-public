// Playwright's own `test` on purpose: these pages open WITHOUT the silent voice from helpers.ts, so they show what the
// page does by itself. Nothing can be heard either way: the counter below takes the place of the real speak and never
// passes a line on to it.
import { expect, test, type Page } from "@playwright/test";

type Counted = Window & { __realSpeak: string[]; __spoken?: string[] };

async function countRealVoice(page: Page) {
  await page.addInitScript(() => {
    const calls: string[] = [];
    (window as unknown as Counted).__realSpeak = calls;
    SpeechSynthesis.prototype.speak = (u) => void calls.push(u.text);
    // the voices differ from computer to computer, so offer a known one
    SpeechSynthesis.prototype.getVoices = () => [{ name: "Counted", lang: "en-US", localService: true, default: true, voiceURI: "counted" }];
    Object.defineProperty(window, "SpeechSynthesisUtterance", { value: class { constructor(public text: string) {} }, configurable: true });
  });
}

const realCalls = (page: Page) => page.evaluate(() => (window as unknown as Counted).__realSpeak);
const silentCalls = (page: Page) => page.evaluate(() => (window as unknown as Counted).__spoken ?? null);

const PLAYS: Record<string, (page: Page) => Promise<void>> = {
  "/": async (page) => {
    await page.getByTestId("hear-fraction").click();
  },
  "/fix/": async (page) => {
    await page.getByTestId("sample").click();
    await page.getByTestId("play").first().click();
  },
};

test.beforeEach(async ({ page }) => {
  await countRealVoice(page);
  await page.setViewportSize({ width: 1440, height: 900 });
});

for (const [path, play] of Object.entries(PLAYS)) {
  test(`a robot presses play on ${path}: the words go to the silent voice, never to the real one`, async ({ page }) => {
    await page.goto(path);
    expect(await page.evaluate(() => navigator.webdriver)).toBe(true);
    await play(page);
    await expect.poll(async () => (await silentCalls(page))?.length ?? 0).toBeGreaterThan(0);
    await page.waitForTimeout(1500); // the next lines follow by themselves
    expect(await realCalls(page)).toEqual([]);
  });

  test(`a visitor presses play on ${path}: the page's own voice is used`, async ({ page }) => {
    await page.addInitScript(() => Object.defineProperty(Navigator.prototype, "webdriver", { get: () => false, configurable: true }));
    await page.goto(path);
    expect(await silentCalls(page)).toBeNull(); // nothing was swapped
    await play(page);
    await expect.poll(async () => (await realCalls(page)).length).toBeGreaterThan(0);
  });
}

test("/how: a robot presses every button and the real voice is never used", async ({ page }) => {
  await page.goto("/how/");
  expect(await silentCalls(page)).toEqual([]); // the silent voice is in, so a play button added later is covered too
  for (const button of await page.locator("main button:visible").all()) await button.click();
  await page.waitForTimeout(1000);
  expect(await realCalls(page)).toEqual([]);
});
