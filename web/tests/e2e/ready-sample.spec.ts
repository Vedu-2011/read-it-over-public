import fs from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { stubSpeech, test } from "./helpers";

/* The New York page's fixed PDF is shipped ready made, so nobody waits for it. It must be the file the reader here would
   write, and it must step aside as soon as anything is changed. */
const READY = fs.readFileSync(path.resolve(__dirname, "../../public/samples/baked/ny2023-grade3-page9-fixed.pdf"));
const SAMPLE = path.resolve(__dirname, "../../public/samples/ny2023-grade3-page9.pdf");

async function save(page: Page) {
  const button = page.getByTestId("download-pdf");
  await expect(button).toBeEnabled({ timeout: 90_000 });
  const [d] = await Promise.all([page.waitForEvent("download"), button.click()]);
  return fs.readFileSync((await d.path())!);
}
const spoken = (b: Buffer) => [...b.toString("latin1").matchAll(/\/(?:Alt|ActualText) \(([^)]*)\)/g)].map((m) => m[1]).sort();
const tags = (b: Buffer) => (b.toString("latin1").match(/\/S \/\w+/g) ?? []).sort();

test("the sample's fixed PDF can be saved before the reader has even come down, and it is the ready file", async ({ page }) => {
  await stubSpeech(page);
  let release = () => {};
  const held = new Promise<void>((r) => (release = r));
  await page.route("**/engine-worker.js", async (route) => {
    await held;
    await route.continue();
  });
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("headline")).toHaveText("I found 5 pieces of math.");
  await expect(page.getByTestId("check")).toHaveText("I read this page and wrote its fixed PDF earlier. Checking the readings again here…");
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 3_000 });
  await expect(page.getByTestId("count")).toHaveText("5 pieces found, 0 can't tell, 5 put into words, 5 in the fixed PDF.");
  expect((await save(page)).equals(READY)).toBe(true);
  release();
  // the reader agrees, and the ready file stays
  await expect(page.getByTestId("check")).toHaveText("Checked again in your browser: the same 5 readings.", { timeout: 90_000 });
  expect((await save(page)).equals(READY)).toBe(true);

  // another way to say fractions: never the ready file, always a new one
  await page.getByTestId("style-over").check({ force: true });
  await expect(page.getByTestId("download-pdf")).toHaveAttribute("aria-disabled", "true");
  const over = await save(page);
  expect(spoken(over)).toContain("four over four");
  expect(spoken(over)).not.toContain("four fourths");
});

test("a fresh run in this browser writes the same words and tags as the ready file", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(SAMPLE); // dropped as a file, so nothing about it is ready made
  const fresh = await save(page);
  expect(spoken(READY)).toContain("four fourths");
  expect(spoken(fresh)).toEqual(spoken(READY));
  expect(tags(fresh)).toEqual(tags(READY));
  expect(fresh.equals(READY), "the same bytes").toBe(true);
});

test("no ready file on the server: the reader writes one, and nothing says it was made earlier", async ({ page }) => {
  await stubSpeech(page);
  await page.route("**/ny2023-grade3-page9-fixed.pdf", (route) => route.fulfill({ status: 404, body: "" }));
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("check")).toHaveText("I read this page earlier. Checking it again here…");
  await expect(page.getByTestId("download-pdf")).toHaveAttribute("aria-disabled", "true");
  expect((await save(page)).equals(READY)).toBe(true);
});
