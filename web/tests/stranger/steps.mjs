// Walks the write-up's three "Try it in 60 seconds" steps on the live site, word for word: each button is looked for by
// the exact name the write-up gives it, pressed, and must do what the write-up says.
// Usage: node tests/stranger/steps.mjs OUT_DIR chromium|webkit|firefox WIDTH own.pdf x0,y0,x1,y1   (the box to add, on page 1, in PDF points from the bottom left)
import { chromium, firefox, webkit } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../silent-browser.mjs";

const [out, engine, widthArg, own, boxArg] = process.argv.slice(2);
const width = Number(widthArg);
const base = process.env.BASE_URL || "https://read-it-over.vercel.app";
const BOX = boxArg.split(",").map(Number);
const ADDED = "fifteen percent";
fs.mkdirSync(out, { recursive: true });

const quietFirefox = engine === "firefox" ? { firefoxUserPrefs: { "media.volume_scale": "0.0" } } : {};
const browser = await launchSilent({ chromium, firefox, webkit }[engine], quietFirefox);
const context = await browser.newContext({ viewport: { width, height: width < 700 ? 812 : 900 }, acceptDownloads: true, ...(width < 700 ? { hasTouch: true } : {}) });
const page = await context.newPage();
const row = { engine, width, steps: [], errors: [] };
page.on("console", (m) => m.type() === "error" && row.errors.push(m.text().slice(0, 300)));
page.on("pageerror", (e) => row.errors.push(`PAGE ${String(e).slice(0, 300)}`));

const at = (name) => path.join(out, `steps-${engine}-${width}-${name}`);
const start = Date.now();
const note = (what, ok, saw) => row.steps.push({ what, ok, saw, s: Number(((Date.now() - start) / 1000).toFixed(1)) });
/** A button or link whose whole visible name is exactly this. */
const named = (name) => page.getByRole("button", { name, exact: true }).or(page.getByRole("link", { name, exact: true }));
const spoken = () => page.evaluate(() => window.__spoken.join(" / "));
const quiet = () => page.waitForFunction(() => !speechSynthesis.speaking, null, { timeout: 60_000 });
async function home() {
  await page.goto(base, { timeout: 60_000 });
  await page.waitForLoadState("networkidle", { timeout: 30_000 }).catch(() => {});
  if ((await page.evaluate(() => speechSynthesis.getVoices()[0]?.name)) !== "Silent test voice") throw new Error("NOT SILENT");
}
async function save(button, file) {
  await button.waitFor({ timeout: 90_000 });
  await page.waitForFunction((b) => b.getAttribute("aria-disabled") !== "true" && !b.disabled, await button.elementHandle(), { timeout: 90_000 });
  const [d] = await Promise.all([page.waitForEvent("download", { timeout: 60_000 }), button.click()]);
  await d.saveAs(at(file));
  return d.suggestedFilename();
}

try {
  await home();
  await named("Try a sample worksheet").click({ timeout: 15_000 });
  await page.waitForFunction(() => window.__spoken?.length > 0, null, { timeout: 60_000 });
  note("1. Try a sample worksheet: a voice reads", true, (await spoken()).slice(0, 120));
  const lit = new Set();
  for (let i = 0; i < 40; i++) {
    for (const s of await page.evaluate(() => [...document.querySelectorAll(".pl-now, .pl-math-box[data-now]")].map((e) => e.getAttribute("style") || e.dataset.box))) lit.add(s);
    await page.waitForTimeout(80);
  }
  note("1. each word is lit", lit.size > 3, `${lit.size} different places lit in about 4 seconds`);
  await page.screenshot({ path: at("1-reading.png") });
  const name = await save(named("Download the fixed PDF").first(), "1-sample.pdf");
  note("1. Download the fixed PDF", true, name);

  await home();
  const q = page.getByTestId("question");
  await q.scrollIntoViewIfNeeded();
  note("2. Question 16 is named near it", /Question 16/i.test(await page.locator("main").innerText()), (await q.locator("h2, .lab").allInnerTexts()).join(" | "));
  await named("Hear it").click({ timeout: 15_000 });
  await quiet();
  const first = await spoken();
  await named("Show the fix").click({ timeout: 15_000 });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: at("2-fixed.png") });
  await named("Hear it").click({ timeout: 15_000 });
  await quiet();
  const second = (await spoken()).slice(first.length);
  note("2. Hear it, Show the fix, Hear it", /\? 4 4/.test(first) && /four fourths/.test(second), `${first} >>> ${second}`);

  await home();
  const [chooser] = await Promise.all([page.waitForEvent("filechooser", { timeout: 15_000 }), named("Choose a PDF").click()]);
  await chooser.setFiles(own);
  await page.waitForFunction(() => performance.getEntriesByName("rio:all-pages").length, null, { timeout: 90_000 });
  note("3. Choose a PDF opens it", true, await page.getByTestId("headline").innerText());
  const add = named("Add math it missed").first();
  await add.click({ timeout: 15_000 });
  await page.getByTestId("add-panel").waitFor({ timeout: 15_000 });
  const layer = page.locator('[data-testid="add-layer"][data-page="1"]');
  await layer.scrollIntoViewIfNeeded();
  await page.waitForTimeout(800);
  /** the box on the screen, with 2 px to spare on each side */
  const spot = async () => {
    const r = await layer.boundingBox();
    const [w, h] = [612, 792]; // US Letter
    return { x0: r.x + (BOX[0] / w) * r.width - 2, x1: r.x + (BOX[2] / w) * r.width + 2, y0: r.y + (1 - BOX[3] / h) * r.height - 2, y1: r.y + (1 - BOX[1] / h) * r.height + 2 };
  };
  let b = await spot();
  await page.evaluate((by) => window.scrollBy(0, by), b.y0 - 300);
  await page.waitForTimeout(500);
  b = await spot();
  await page.mouse.move(b.x0, b.y0);
  await page.mouse.down();
  await page.mouse.move((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2);
  await page.mouse.move(b.x1, b.y1);
  await page.mouse.up();
  await page.waitForFunction(() => document.querySelector('[data-testid="add-crop"]')?.getAttribute("aria-busy") === "false", null, { timeout: 60_000 });
  await page.getByTestId("add-words").fill(ADDED);
  await page.screenshot({ path: at("3-adding.png") });
  await page.getByTestId("add-save").click();
  await page.waitForFunction(() => { const t = document.querySelector('[data-testid="add-last"]')?.textContent; return t && !t.includes("Writing"); }, null, { timeout: 90_000 });
  note("3. Add math it missed takes the words", true, (await page.getByTestId("add-last").innerText()).replace(/\s+/g, " "));
  await page.getByTestId("add-close").click();
  const kept = await save(named("Download the fixed PDF").first(), "3-own.pdf");
  note("3. the PDF with my words is saved", true, kept);
} catch (err) {
  note("BROKE", false, String(err).slice(0, 600));
  await page.screenshot({ path: at("broke.png"), timeout: 10_000 }).catch(() => {});
}
fs.writeFileSync(at("result.json"), JSON.stringify(row, null, 1));
console.log(JSON.stringify(row, null, 1));
await browser.close();
