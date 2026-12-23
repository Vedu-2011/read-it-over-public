// A real "Can't tell", done with the keyboard only: find it, look at the marks, type the words, hear them, save the PDF.
// The saved PDF is checked afterwards by a separate program. Usage: node tests/real/answer.mjs file.pdf "the words" OUT_DIR [width]
import { chromium } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import path from "node:path";

const [file, words, out, width = "1440"] = process.argv.slice(2);
const base = process.env.BASE_URL || "http://localhost:3122";
const browser = await chromium.launch();
const page = await (await browser.newContext({ viewport: { width: Number(width), height: 900 }, acceptDownloads: true })).newPage();
await page.addInitScript(() => {
  window.__spoken = [];
  const speak = SpeechSynthesis.prototype.speak;
  SpeechSynthesis.prototype.speak = function (u) {
    window.__spoken.push(u.text);
    return speak.call(this, u);
  };
});
const at = () => page.evaluate(() => document.activeElement?.getAttribute("data-testid") || document.activeElement?.id);
async function tabTo(id, max) {
  for (let i = 1; i <= max; i++) {
    await page.keyboard.press("Tab");
    if ((await at()) === id) return i;
  }
  throw new Error(`Tab never reached ${id}`);
}
const axe = async (where) => {
  await page.waitForTimeout(1500);
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  console.log(`axe ${where} at ${width}: ${r.violations.length}`, r.violations.map((v) => `${v.id} ${v.nodes.slice(0, 3).map((n) => n.target)}`).join(" | "));
};

await page.goto(`${base}/fix/`);
await page.getByTestId("file-input").setInputFiles(file); // the system file window is the one thing a test cannot type into
await page.waitForFunction(() => /^Read \d+ of/.test(document.querySelector('[data-testid="page-counter"]')?.textContent || ""), null, { timeout: 90_000 });
await axe("all pages read");
const presses = await tabTo("jump-needs", 8);
await page.keyboard.press("Enter");
await page.waitForTimeout(1200);
console.log("focus after the jump:", await at(), "· tabs to get there:", presses);
const need = page.getByTestId("need").first();
await need.locator("img").waitFor();
await page.screenshot({ path: path.join(out, `cant-tell-${width}.png`) });
await tabTo("type-answer", 6);
await page.keyboard.type(words);
await tabTo("hear-typed", 1);
await page.keyboard.press("Enter");
await page.waitForTimeout(300);
console.log("heard:", await page.evaluate(() => window.__spoken.at(-1)));
await tabTo("done-typed", 1);
await page.keyboard.press("Enter");
await page.waitForFunction(() => { const b = document.querySelector('[data-testid="download-pdf"]'); return b && !b.disabled; }, null, { timeout: 60_000 });
console.log("tabs to the download:", await tabTo("download-pdf", 12));
await page.screenshot({ path: path.join(out, `answered-${width}.png`) });
const [d] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
await d.saveAs(path.join(out, `answered-${width}.pdf`));
await axe("answered");
await browser.close();
