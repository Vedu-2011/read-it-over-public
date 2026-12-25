// A stranger's visit: opens each PDF on the live site in one browser engine and writes down what happened. Did it finish,
// how many seconds, what the page said (every change, with its time), errors, and the files it gave back.
// The PDFs are not in this repo: docs/evidence/STRANGER-WALK.md lists where each one came from.
// Usage: node tests/stranger/walk.mjs OUT_DIR chromium|webkit|firefox WIDTH file.pdf ...   (a file already done is skipped)
import { chromium, firefox, webkit } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { launchSilent } from "../silent-browser.mjs";

const [out, engine, widthArg, ...files] = process.argv.slice(2);
const width = Number(widthArg);
const base = process.env.BASE_URL || "https://read-it-over.vercel.app";
const phone = width < 700;
const FILE_LIMIT_MS = 600_000;
fs.mkdirSync(out, { recursive: true });

/** Runs in the page: twice a second, keeps the words a person sees about the progress, and the longest time the tab was stuck. */
function watch() {
  const ids = ["problem", "headline", "sub", "boot", "page-counter", "fix-wait", "count", "saved"];
  window.__said = [];
  window.__stuck = 0;
  let last = performance.now();
  let before = "";
  setInterval(() => {
    const t = performance.now();
    window.__stuck = Math.max(window.__stuck, t - last - 500);
    last = t;
    const seen = ids.flatMap((id) => [...document.querySelectorAll(`[data-testid="${id}"]`)].filter((el) => el.offsetParent).map((el) => `${id}: ${el.innerText.replace(/\s+/g, " ").trim()}`)).join(" | ");
    if (seen !== before) window.__said.push([Math.round(t), (before = seen)]);
  }, 500);
}

async function open() {
  const quietFirefox = engine === "firefox" ? { firefoxUserPrefs: { "media.volume_scale": "0.0" } } : {};
  const browser = await launchSilent({ chromium, firefox, webkit }[engine], quietFirefox);
  const context = await browser.newContext({
    viewport: { width, height: phone ? 812 : 900 },
    acceptDownloads: true,
    ...(phone ? { hasTouch: true, deviceScaleFactor: 2, ...(engine === "firefox" ? {} : { isMobile: true }) } : {}),
  });
  return { browser, context };
}

const text = (locator) => locator.innerText({ timeout: 5000 }).then((t) => t.replace(/\s+/g, " ").trim()).catch(() => null);

async function visit(context, file, cold) {
  const name = path.basename(file, ".pdf");
  const at = (end) => path.join(out, `${name}-${engine}-${width}${end}`);
  const row = { file: name, engine, width, cold, load: Math.round(os.loadavg()[0]), errors: [], badReplies: [], offSite: [] };
  const page = await context.newPage();
  page.on("console", (m) => m.type() === "error" && row.errors.push(m.text().slice(0, 300)));
  page.on("pageerror", (e) => row.errors.push(`PAGE ${String(e).slice(0, 300)}`));
  page.on("crash", () => row.errors.push("TAB CRASHED"));
  page.on("response", (r) => r.status() >= 400 && row.badReplies.push(`${r.status()} ${r.url()}`));
  page.on("request", (r) => {
    if (!r.url().startsWith("http")) return;
    if (new URL(r.url()).host !== new URL(base).host || !["GET", "HEAD"].includes(r.method())) row.offSite.push(`${r.method()} ${r.url().slice(0, 200)}`);
  });
  await page.addInitScript(watch);
  try {
    await page.goto(`${base}/fix/`, { timeout: 60_000 });
    await page.waitForLoadState("networkidle", { timeout: 30_000 }).catch(() => {});
    const voice = await page.evaluate(() => window.__spoken && speechSynthesis.getVoices()[0]?.name);
    if (voice !== "Silent test voice") throw new Error("NOT SILENT");
    const t0 = await page.evaluate(() => performance.now());
    const since = async () => Number((((await page.evaluate(() => performance.now())) - t0) / 1000).toFixed(1));
    await page.getByTestId("file-input").setInputFiles(file);
    await page.waitForFunction(() => document.querySelector('[data-testid="problem"]') || [...document.querySelectorAll('[data-testid="play"]')].some((b) => !b.disabled && b.getAttribute("aria-disabled") !== "true") || performance.getEntriesByName("rio:all-pages").length, null, { timeout: FILE_LIMIT_MS });
    row.firstAnswerS = await since();
    const problem = page.getByTestId("problem");
    if (!(await problem.count())) await page.waitForFunction(() => performance.getEntriesByName("rio:all-pages").length || document.querySelector('[data-testid="problem"]'), null, { timeout: FILE_LIMIT_MS });
    if (await problem.count()) {
      row.end = "sentence";
      row.says = await text(problem);
    } else {
      row.end = "result";
      row.allPagesS = await since();
      // the PDF is written a moment after the last page: give it time to start, then wait for it
      await page.waitForTimeout(1500);
      await page.waitForFunction(() => { const b = document.querySelector('[data-testid="download-pdf"]'); return !b || (!b.disabled && b.getAttribute("aria-disabled") !== "true"); }, null, { timeout: 240_000 });
      row.pdfReadyS = await since();
      row.headline = await text(page.getByTestId("headline"));
      row.counter = await text(page.getByTestId("page-counter"));
      row.sub = await text(page.getByTestId("sub"));
      row.count = await text(page.getByTestId("count"));
      row.finish = await text(page.locator("#pl-finish-title"));
      row.notes = await page.getByTestId("report-notes").locator("li").allInnerTexts().catch(() => []);
      row.picturePages = await page.getByTestId("picture-only").count();
      row.failedPages = await page.getByTestId("page-failed").count();
      row.needs = await page.getByTestId("need").count();
      for (const [id, key] of [["download-pdf", "savedPdf"], ["download-web", "savedWeb"]]) {
        const button = page.getByTestId(id).first();
        if (!(await button.count())) continue;
        const [d] = await Promise.all([page.waitForEvent("download", { timeout: 60_000 }), button.click()]);
        row[`${key}Name`] = d.suggestedFilename();
        row[key] = at(path.extname(d.suggestedFilename()));
        await d.saveAs(row[key]);
        row[`${key}Says`] = await text(page.getByTestId("saved"));
      }
      // back at the top of the page: a phone has its Play button in the bar, a wide screen beside the headline
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.waitForTimeout(700);
      const play = page.locator('[data-testid^="play"]').filter({ visible: true }).first();
      row.playSeen = (await play.count()) > 0;
      if (row.playSeen && (await play.isEnabled())) {
        await play.click();
        await page.waitForTimeout(1500);
        row.spoke = await page.evaluate(() => window.__spoken.length);
        row.firstWords = await page.evaluate(() => window.__spoken.slice(0, 2).join(" / ").slice(0, 160));
        await play.click().catch(() => {});
      }
    }
    row.sideways = await page.evaluate(() => document.scrollingElement.scrollWidth - document.documentElement.clientWidth);
    row.stuckS = Number(((await page.evaluate(() => window.__stuck)) / 1000).toFixed(1));
    row.said = (await page.evaluate(() => window.__said)).map(([t, s]) => [Number(((t - t0) / 1000).toFixed(1)), s]);
    fs.writeFileSync(at(".txt"), await page.locator("body").innerText());
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(500);
    await page.screenshot({ path: at(".png") });
    if (await page.getByTestId("finish").count()) await page.getByTestId("finish").screenshot({ path: at("-finish.png") }).catch(() => {});
    if (row.savedWeb) {
      const copy = await context.newPage();
      copy.on("pageerror", (e) => row.errors.push(`WEB COPY ${String(e).slice(0, 200)}`));
      await copy.goto(pathToFileURL(path.resolve(row.savedWeb)).href);
      row.webCopy = await copy.evaluate(() => ({ title: document.title, letters: document.body.innerText.length, math: document.querySelectorAll("math").length }));
      await copy.close();
    }
  } catch (err) {
    row.end = `BROKE ${String(err).slice(0, 400)}`;
    row.said = await page.evaluate(() => window.__said).catch(() => null);
    await page.screenshot({ path: at("-broke.png"), timeout: 10_000 }).catch(() => {});
  }
  fs.writeFileSync(at(".json"), JSON.stringify(row, null, 1));
  console.log([engine, width, name, row.end, `first ${row.firstAnswerS}s`, `all ${row.allPagesS}s`, `pdf ${row.pdfReadyS}s`, `stuck ${row.stuckS}s`, `load ${row.load}`, row.says ?? row.count, row.errors.length ? `ERRORS ${row.errors.length}` : ""].join(" · "));
  await page.close({ runBeforeUnload: false }).catch(() => {});
  return !row.end.startsWith("BROKE");
}

const todo = files.filter((f) => !fs.existsSync(path.join(out, `${path.basename(f, ".pdf")}-${engine}-${width}.json`)));
let now = null;
for (const file of todo) {
  const cold = !now;
  now ??= await open();
  if (await visit(now.context, file, cold)) continue;
  await now.browser.close().catch(() => {}); // start fresh after a break, so one bad file cannot spoil the next
  now = null;
}
await now?.browser.close();
