// Opens real worksheets on /fix the way a teacher would and writes down what happened: the result or the sentence shown,
// how long the first page took, the longest time the tab was stuck, and every request that was made.
// The worksheets are not in this repo. Usage: node tests/real/drive.mjs OUT_DIR [--cpu 4] [--width 1440] file.pdf ...
import { chromium } from "@playwright/test";
import { silentVoice } from "./silent-voice.mjs";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const args = process.argv.slice(2);
const flag = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i < 0 ? fallback : Number(args.splice(i, 2)[1]);
};
const cpu = flag("cpu", 1);
const width = flag("width", 1440);
const [out, ...files] = args;
const base = process.env.BASE_URL || "http://localhost:3122";
fs.mkdirSync(out, { recursive: true });

// Chrome's own CPU throttle slows the page but not its workers, and the engine runs in a worker. So with --cpu 4 each
// worker also spins for 3 times as long as it just worked before it answers: 4 times slower, engine included.
const slowWorker = (rate) => `;{
  const post = self.postMessage.bind(self);
  let mark = performance.now();
  self.__work = 0; self.__spin = 0;
  self.addEventListener("message", () => { mark = performance.now(); });
  self.postMessage = (...a) => {
    const did = performance.now() - mark;
    const until = performance.now() + did * ${rate - 1};
    while (performance.now() < until);
    self.__work += did; self.__spin += did * ${rate - 1};
    post(...a);
    mark = performance.now();
  };
};
`;

const browser = await chromium.launch();
for (const file of files) {
  const name = path.basename(file, ".pdf");
  const context = await browser.newContext({ viewport: { width, height: 900 }, acceptDownloads: true });
  await context.addInitScript(silentVoice);
  const page = await context.newPage();
  const row = { file: name, cpu, width, load: os.loadavg()[0].toFixed(0), errors: [], sent: [] };
  context.on("request", (r) => {
    const host = r.url().startsWith("http") ? new URL(r.url()).host : "";
    const known = !host || host === new URL(base).host || host === "cdn.jsdelivr.net";
    if (!["GET", "HEAD"].includes(r.method()) || r.postDataBuffer()?.length || !known) row.sent.push(`${r.method()} ${r.url()}`);
  });
  page.on("console", (m) => m.type() === "error" && row.errors.push(m.text().slice(0, 160)));
  page.on("pageerror", (e) => row.errors.push(`PAGE ${String(e).slice(0, 160)}`));
  await page.addInitScript(() => {
    window.__long = [];
    new PerformanceObserver((l) => l.getEntries().forEach((e) => window.__long.push([Math.round(e.startTime), Math.round(e.duration)]))).observe({ type: "longtask", buffered: true });
    // the longest gap between two screen updates, which is what a person feels as a frozen tab
    let last = performance.now();
    window.__gap = 0;
    const tick = () => {
      const t = performance.now();
      if (window.__watch) window.__gap = Math.max(window.__gap, t - last);
      last = t;
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
  if (cpu > 1) {
    await (await context.newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: cpu });
    await context.route(/\/(engine-worker\.js|pdf\.worker\.min\.mjs)$/, async (route) => {
      const res = await route.fetch();
      await route.fulfill({ response: res, body: slowWorker(cpu) + (await res.text()) });
    });
  }
  try {
    await page.goto(`${base}/fix/`);
    await page.waitForLoadState("networkidle");
    await page.evaluate(() => (window.__watch = true));
    const t0 = await page.evaluate(() => performance.now());
    await page.getByTestId("file-input").setInputFiles(file);
    const problem = page.getByTestId("problem");
    await page.waitForFunction(() => document.querySelector('[data-testid="problem"]') || [...document.querySelectorAll('[data-testid="play"]')].some((b) => !b.disabled && b.getAttribute("aria-disabled") !== "true"), null, { timeout: 180_000 });
    row.answerMs = Math.round((await page.evaluate(() => performance.now())) - t0);
    if (await problem.count()) {
      row.end = "sentence";
    } else {
      row.titleFirst = await page.getByTestId("headline").innerText();
      row.counterFirst = await page.getByTestId("page-counter").innerText().catch(() => "");
      await page.waitForFunction(() => performance.getEntriesByName("rio:all-pages").length || document.querySelector('[data-testid="problem"]'), null, { timeout: 400_000 });
      row.end = (await problem.count()) ? "sentence" : "result";
    }
    const marks = await page.evaluate(() => Object.fromEntries(performance.getEntriesByType("mark").filter((m) => m.name.startsWith("rio:")).map((m) => [m.name.slice(4), m.startTime])));
    if (marks["page-1"]) {
      row.firstPageMs = Math.round(marks["page-1"] - marks["reader-ready"]);
      row.allPagesMs = Math.round(marks["all-pages"] - marks["reader-ready"]);
      const at = Object.entries(marks).filter(([k]) => k.startsWith("page-")).map(([, v]) => v);
      row.slowestPageMs = Math.round(Math.max(...at.slice(1).map((v, i) => v - at[i]), 0));
    }
    if (row.end === "sentence") {
      row.says = (await problem.innerText()).replace(/\s+/g, " ");
    } else {
      row.title = await page.getByTestId("headline").innerText();
      row.counter = await page.getByTestId("page-counter").innerText().catch(() => "");
      row.pictureCards = await page.getByTestId("picture-only").evaluateAll((els) => els.map((e) => e.closest("[data-leaf]").dataset.leaf));
      row.failedCards = await page.getByTestId("page-failed").count();
      row.needs = await page.getByTestId("need").count();
      await page.waitForFunction(() => { const b = document.querySelector('[data-testid="download-pdf"]'); return !b || !b.disabled; }, null, { timeout: 200_000 });
      row.count = (await page.getByTestId("count").innerText()).replace(/\s+/g, " ");
      row.notes = await page.getByTestId("report-notes").locator("li").allInnerTexts().catch(() => []);
      const pdf = page.getByTestId("download-pdf");
      const which = (await pdf.count()) ? pdf : page.getByTestId("download-web");
      const [d] = await Promise.all([page.waitForEvent("download"), which.click()]);
      row.saved = path.join(out, `${name}${path.extname(d.suggestedFilename())}`);
      await d.saveAs(row.saved);
    }
    if (cpu > 1) row.workers = await Promise.all(page.workers().map((w) => w.evaluate(() => [self.location.pathname.split("/").pop(), Math.round(self.__work), Math.round(self.__spin)]).catch(() => null)));
    row.longestTaskMs = await page.evaluate((t) => Math.max(0, ...window.__long.filter(([s]) => s >= t).map(([, d]) => d)), t0);
    row.longestGapMs = Math.round(await page.evaluate(() => window.__gap));
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(700);
    await page.screenshot({ path: path.join(out, `${name}-${width}.png`) });
  } catch (err) {
    row.end = `BROKE ${String(err).slice(0, 300)}`;
    await page.screenshot({ path: path.join(out, `${name}-${width}-broke.png`) }).catch(() => {});
  }
  fs.writeFileSync(path.join(out, `${name}-x${cpu}-${width}.json`), JSON.stringify(row, null, 1));
  console.log(JSON.stringify(row));
  await context.close();
}
await browser.close();
