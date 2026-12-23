// axe on real worksheets after every page is read, at phone and desktop width.
// Usage: node tests/real/axe.mjs file.pdf ...
import { chromium } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { silentVoice } from "./silent-voice.mjs";
import path from "node:path";

const base = process.env.BASE_URL || "http://localhost:3122";
const browser = await chromium.launch();
let bad = 0;
for (const file of process.argv.slice(2)) {
  for (const width of [375, 1440]) {
    const context = await browser.newContext({ viewport: { width, height: 900 } });
    await context.addInitScript(silentVoice);
    const page = await context.newPage();
    await page.goto(`${base}/fix/`);
    await page.getByTestId("file-input").setInputFiles(file);
    await page.waitForFunction(() => /^Read \d+ of/.test(document.querySelector('[data-testid="page-counter"]')?.textContent || ""), null, { timeout: 120_000 });
    await page.waitForTimeout(1500);
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    bad += violations.length;
    console.log(path.basename(file), width, "axe", violations.length, "sideways scroll", Math.max(0, wide), violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(", ")}`).join(" | "));
    await context.close();
  }
}
await browser.close();
process.exit(bad ? 1 : 0);
