import { expect, type Page } from "@playwright/test";
import { launchSilent, launchSilentContext } from "../silent-browser.mjs";
import { test } from "./helpers";

// A page of our own, with no silent voice in it: only the launcher can have put one there.
const BARE = "data:text/html,<title>bare</title>";
const isSilent = async (page: Page) => {
  await page.goto(BARE);
  return page.evaluate(() => Array.isArray((window as unknown as { __spoken?: string[] }).__spoken) && !(window.speechSynthesis instanceof SpeechSynthesis));
};

test("every way a test gets a page gives it the silent voice", async ({ page, context, browser }) => {
  expect(await isSilent(page)).toBe(true);
  expect(await isSilent(await context.newPage())).toBe(true);
  const own = await browser.newContext();
  expect(await isSilent(await own.newPage())).toBe(true);
  await own.close();
  const lone = await browser.newPage();
  expect(await isSilent(lone)).toBe(true);
  await lone.close();
});

test("every way a script gets a page gives it the silent voice", async ({ playwright, browserName }) => {
  const browserType = playwright[browserName];
  const browser = await launchSilent(browserType);
  expect(await isSilent(await browser.newPage())).toBe(true);
  expect(await isSilent(await (await browser.newContext()).newPage())).toBe(true);
  await browser.close();
  const context = await launchSilentContext(browserType, "");
  expect(await isSilent(await context.newPage())).toBe(true);
  await context.close();
});
