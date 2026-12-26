// The one part of the newer "Try it in 60 seconds" steps that steps.mjs does not walk: a sheet comes back with no words
// written, then you type them. Same rules: buttons by their exact names, on the live site, with the fake voice.
// Usage: node tests/stranger/typed.mjs OUT_DIR chromium|webkit|firefox WIDTH own.pdf
import { chromium, firefox, webkit } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../silent-browser.mjs";

const [out, engine, widthArg, own] = process.argv.slice(2);
const width = Number(widthArg);
const base = process.env.BASE_URL || "https://read-it-over.vercel.app";
fs.mkdirSync(out, { recursive: true });
const browser = await launchSilent({ chromium, firefox, webkit }[engine], engine === "firefox" ? { firefoxUserPrefs: { "media.volume_scale": "0.0" } } : {});
const page = await (await browser.newContext({ viewport: { width, height: width < 700 ? 812 : 900 }, acceptDownloads: true })).newPage();
const at = (name) => path.join(out, `typed-${engine}-${width}-${name}`);
const row = { engine, width };
const text = async (id) => (await page.getByTestId(id).first().innerText()).replace(/\s+/g, " ");
try {
  await page.goto(base, { timeout: 60_000 });
  await page.waitForLoadState("networkidle", { timeout: 30_000 }).catch(() => {});
  if ((await page.evaluate(() => speechSynthesis.getVoices()[0]?.name)) !== "Silent test voice") throw new Error("NOT SILENT");
  const [chooser] = await Promise.all([page.waitForEvent("filechooser", { timeout: 15_000 }), page.getByRole("button", { name: "Choose a PDF", exact: true }).click()]);
  await chooser.setFiles(own);
  await page.waitForFunction(() => performance.getEntriesByName("rio:all-pages").length, null, { timeout: 90_000 });
  row.before = await text("count");
  await page.getByTestId("type-answer").first().fill("zebra words");
  await page.getByRole("button", { name: "Use your words", exact: true }).first().click({ timeout: 15_000 });
  await page.waitForFunction((was) => document.querySelector('[data-testid="count"]')?.textContent.replace(/\s+/g, " ") !== was, row.before, { timeout: 60_000 });
  // words go in the PDF, or, when the page's own tags have no safe place for them, in the web copy only: the site must say which
  const pdf = page.getByRole("button", { name: "Download the fixed PDF", exact: true }).and(page.locator(':not([aria-disabled="true"]):not([disabled])')).first();
  const webOnly = page.getByText("so your words go in the web copy, not in the PDF").first();
  await pdf.or(webOnly).first().waitFor({ timeout: 90_000 });
  await page.waitForTimeout(3000); // the PDF is being written again
  row.after = await text("count");
  row.webOnly = await webOnly.isVisible();
  const button = row.webOnly ? page.getByRole("button", { name: /web copy/i }).first() : pdf;
  const [d] = await Promise.all([page.waitForEvent("download", { timeout: 60_000 }), button.click()]);
  await d.saveAs(at(`${path.basename(own, ".pdf")}-${d.suggestedFilename()}`));
  row.saved = d.suggestedFilename();
  row.ok = true;
} catch (err) {
  row.ok = false;
  row.broke = String(err).slice(0, 400);
  await page.screenshot({ path: at(`${path.basename(own, ".pdf")}-broke.png`), timeout: 10_000 }).catch(() => {});
}
fs.writeFileSync(at(`${path.basename(own, ".pdf")}-result.json`), JSON.stringify(row, null, 1));
console.log(JSON.stringify(row));
await browser.close();
