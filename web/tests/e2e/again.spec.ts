import { expect, type Page } from "@playwright/test";
import path from "node:path";
import { stubSpeech, test } from "./helpers";

// A file I fixed before comes back with a better answer. missed.pdf is made up (tests/fixtures/make_missed.py); the engine is the real one.
const FILE = path.join(__dirname, "../fixtures/missed.pdf");

async function answer(page: Page, file: string, words: string) {
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles(file);
  await expect(page.locator("#pl-finish-title")).toBeVisible({ timeout: 90_000 });
  await page.getByTestId("type-answer").first().fill(words);
  await page.getByTestId("done-typed").first().click();
  await expect(page.getByTestId("download-pdf")).not.toHaveAttribute("aria-disabled", "true", { timeout: 60_000 });
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
}

test("a new answer for a file I fixed before: the page never says it is in the PDF, because the old words stay in", async ({ page }, info) => {
  await stubSpeech(page);
  await answer(page, FILE, "nine over tenn");
  await expect(page.getByTestId("note-kept")).toHaveCount(0);
  const [saved] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  const once = info.outputPath("fixed-once.pdf");
  await saved.saveAs(once);

  await answer(page, once, "nine tenths");
  await expect(page.getByTestId("note-kept")).toContainText("I left the old words in. Yours are in the web copy only.");
  await expect(page.locator("#pl-finish-title")).not.toContainText("in the fixed PDF");
  const need = page.getByTestId("need").filter({ hasText: "nine tenths" });
  await expect(need).toContainText("start from the original file");
  // the web copy has the new words
  const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  const html = (await import("node:fs")).readFileSync(await web.path(), "utf8");
  expect(html).toContain("nine tenths");
  expect(html).not.toContain("nine over tenn");
});
