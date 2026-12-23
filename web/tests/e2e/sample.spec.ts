import { expect } from "@playwright/test";
import { spoken, stubSpeech, test } from "./helpers";

// A judge with no file: land on /fix, press the sample, press play. The clock starts when the page starts to load.
test("the New York page speaks within 10 seconds of landing, with a warm cache", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await page.waitForFunction(() => performance.getEntriesByName("rio:reader-ready").length > 0, null, { timeout: 90_000 }); // the cache is warm now

  await page.goto("/how/");
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await page.getByTestId("play").click();
  await expect.poll(async () => (await spoken(page)).length, { intervals: [50], timeout: 10_000 }).toBeGreaterThan(0);
  const ms = Math.round(await page.evaluate(() => performance.now()));
  console.log(`sample: first words asked for ${ms} ms after landing`);
  expect(ms).toBeLessThan(10_000);
});
