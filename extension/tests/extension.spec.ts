import AxeBuilder from "@axe-core/playwright";
import { chromium, expect, test, type BrowserContext, type Page } from "@playwright/test";
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

const DIST = path.join(import.meta.dirname, "..", "dist");
const NY_PDF = path.join(import.meta.dirname, "..", "..", "web", "public", "samples", "ny2023-grade3-page9.pdf");
const SHOTS = process.env.SHOTS_DIR;

let context: BrowserContext;
let extId: string;
let server: http.Server;
let base: string;

// A stand-in for a school website: serves the New York page with CORS (so no extra permission is needed in the test).
test.beforeAll(async () => {
  server = http.createServer((req, res) => {
    if (req.url?.startsWith("/ny2023-grade3-page9.pdf")) {
      res.writeHead(200, { "content-type": "application/pdf", "access-control-allow-origin": "*" });
      fs.createReadStream(NY_PDF).pipe(res);
    } else {
      res.writeHead(200, { "content-type": "text/html" });
      res.end('<!doctype html><title>Worksheets</title><a href="/ny2023-grade3-page9.pdf">Question 16 worksheet</a>');
    }
  });
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", () => r()));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;

  context = await launchSilentContext(chromium, "", {
    channel: "chromium",
    headless: true,
    acceptDownloads: true,
    args: [`--disable-extensions-except=${DIST}`, `--load-extension=${DIST}`],
  });
  let [sw] = context.serviceWorkers();
  if (!sw) sw = await context.waitForEvent("serviceworker");
  extId = new URL(sw.url()).host;
});

test.afterAll(async () => {
  await context?.close();
  server?.close();
});

async function axe(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

const spoken = (page: Page) => page.evaluate(() => (window as unknown as { __spoken?: string[] }).__spoken ?? null);

async function tabTo(page: Page, selector: string, max = 40) {
  for (let i = 0; i < max; i++) {
    await page.keyboard.press("Tab");
    if (await page.locator(selector).evaluate((el) => el === document.activeElement).catch(() => false)) return;
  }
  throw new Error("could not reach " + selector + " by Tab");
}

test("manifest asks for the smallest permissions and loads no remote code", async () => {
  const m = JSON.parse(fs.readFileSync(path.join(DIST, "manifest.json"), "utf8"));
  expect(m.manifest_version).toBe(3);
  expect(m.permissions.sort()).toEqual(["activeTab", "contextMenus"]);
  expect(m.host_permissions).toBeUndefined();
  expect(m.content_security_policy.extension_pages).toBe(
    "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data: blob:; " +
      "connect-src 'self' https: http:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  );
  expect(m.web_accessible_resources).toBeUndefined(); // no website can open or frame the extension's pages
  for (const f of ["vendor/pyodide/pyodide.mjs", "vendor/pyodide/pyodide.asm.wasm", "vendor/pyodide/python_stdlib.zip", "py/pypdf-7.4.2-py3-none-any.whl", "engine/reader.py", "engine/speech.py"]) {
    expect(fs.existsSync(path.join(DIST, f)), f).toBe(true);
  }
  // every script of my own and every bundled site module (the vendor libraries are checked by being packed at all)
  const scripts = [...fs.readdirSync(DIST).filter((f) => f.endsWith(".js")), ...fs.readdirSync(path.join(DIST, "site")).map((f) => `site/${f}`)];
  expect(scripts.length).toBeGreaterThan(10);
  const code = scripts.map((f) => fs.readFileSync(path.join(DIST, f), "utf8")).join("\n");
  expect(code).not.toMatch(/jsdelivr|unpkg|cdnjs|https:\/\//);
});

test("PDF link → fix page by keyboard: the finish line, hear the line, download the fixed NY file, network check", async () => {
  const page = await context.newPage();
  const requests: { method: string; url: string; body: number }[] = [];
  context.on("request", (r) => requests.push({ method: r.method(), url: r.url(), body: (r.postDataBuffer() ?? Buffer.alloc(0)).length }));
  context.on("weberror", (e) => console.log("page error", e.error().message));

  const pdfUrl = `${base}/ny2023-grade3-page9.pdf`;
  // what the right-click menu item opens for a PDF link
  await page.goto(`chrome-extension://${extId}/fix.html?src=${encodeURIComponent(pdfUrl)}`);

  const heading = page.getByRole("heading", { name: "Every piece of math I found is in words in the fixed PDF." });
  await expect(heading).toBeVisible({ timeout: 150_000 });
  await expect(heading).toBeFocused();
  await expect(page.locator("#results")).toHaveAttribute("data-found", "5");
  await expect(page.getByTestId("count")).toHaveText("5 pieces found, 0 can't tell, 5 put into words, 5 in the fixed PDF.");
  // never sounds finished: the page and a screen reader both say it can miss some
  await expect(page.getByTestId("can-miss")).toHaveText("I can miss some. Please look before you hand this out.");
  await expect(page.locator("#status")).toHaveText("Done. Every piece of math I found is in words in the fixed PDF. I can miss some. Please look before you hand this out.");
  // one line of this file both ways, with the website's labels
  await expect(page.getByTestId("said-before")).toContainText("The file said");
  await expect(page.getByTestId("says-now")).toContainText("It says now");
  await expect(page.getByTestId("says-now").locator("mark")).toHaveText("four fourths");
  await expect(page.getByTestId("row-ok")).toHaveText([/four fourths/, /two over one/, /two halves/, /four over one/, /four halves/]);
  await expect(page.locator("#left")).toBeHidden();
  await expect(page.locator("#net-summary")).toContainText("Requests I can see from this page: 1.");
  await expect(page.locator("#net-summary")).toContainText("One was for this PDF, from 127.0.0.1");
  await expect(page.locator("#net-summary")).toContainText("I see nothing else going out.");
  expect(await axe(page)).toEqual([]);
  if (SHOTS) for (const w of [375, 1440]) {
    await page.setViewportSize({ width: w, height: 900 });
    await page.screenshot({ path: path.join(SHOTS, `read-it-over-extension-fix-${w}.jpg`), fullPage: true, quality: 85 });
  }

  await page.locator("#results-h").focus();
  await tabTo(page, "#hear");
  await expect(page.locator("#hear")).toHaveAccessibleName("Hear this line");
  await page.keyboard.press("Enter");
  await expect.poll(() => spoken(page)).toEqual([(await page.getByTestId("says-now").locator("p").innerText()).replaceAll("\u00a0", " ")]);
  expect((await spoken(page))![0]).toContain("four fourths");

  await page.locator("#results-h").focus();
  await tabTo(page, "#download");
  const [dl] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
  expect(dl.suggestedFilename()).toBe("ny2023-grade3-page9 - read it over.pdf");
  const bytes = fs.readFileSync((await dl.path())!);
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
  expect(bytes.includes(Buffer.from("four fourths"))).toBe(true);
  expect(bytes.includes(Buffer.from("four over four"))).toBe(false);

  // the web copy has the same words
  const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  expect(web.suggestedFilename()).toBe("ny2023-grade3-page9 - web copy.html");
  expect(fs.readFileSync((await web.path())!, "utf8")).toContain("<mfrac><mn>4</mn><mn>4</mn></mfrac>");

  // change the setting after the file is read, by keyboard: the rows and the next download follow it, and focus
  // stays on the choice while the file is re-read (the choice is turned off for that moment)
  await page.locator("#style-teacher").focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.locator("#status")).toHaveText("Done. Fractions are now said like “four over four”.", { timeout: 60_000 });
  await expect(page.locator("#style")).toBeEnabled();
  await expect(page.locator("#style-over")).toBeChecked();
  await expect(page.locator("#style-over")).toBeFocused();
  await expect(page.getByTestId("row-ok")).toHaveText([/four over four/, /two over one/, /two over two/, /four over one/, /four over two/]);
  const [dl2] = await Promise.all([page.waitForEvent("download"), page.locator("#download").click()]);
  const bytes2 = fs.readFileSync((await dl2.path())!);
  expect(bytes2.includes(Buffer.from("four over four"))).toBe(true);
  expect(bytes2.includes(Buffer.from("four fourths"))).toBe(false);

  // the same promise as the website: every request is a GET with no body, to the extension or the PDF's own site
  const bad = requests.filter((r) => !["GET", "HEAD"].includes(r.method) || r.body > 0);
  expect(bad).toEqual([]);
  const hosts = new Set(requests.filter((r) => /^(https?|chrome-extension):/.test(r.url)).map((r) => new URL(r.url).host));
  for (const h of hosts) expect([extId, new URL(base).host]).toContain(h);
  await page.close();
});

test("a Can't tell piece gets the website's card: my guess, type your words, they go into the PDF (SAMPLE: one forced)", async () => {
  const page = await context.newPage();
  // SAMPLE for the test only: the NY page has no Can't tell items, so mark the first reading Can't tell.
  await page.addInitScript(() => {
    const W = window.Worker;
    window.Worker = class extends W {
      constructor(url: string | URL, opts?: WorkerOptions) {
        super(url, opts);
        this.addEventListener("message", (e: MessageEvent) => {
          const r = e.data?.result?.readings;
          if (Array.isArray(r) && r[0]) Object.assign(r[0], { status: "cant_tell", why: "low_confidence" });
        });
      }
    } as typeof Worker;
  });
  await page.goto(`chrome-extension://${extId}/fix.html`);
  await page.locator("#file").setInputFiles(NY_PDF);
  await expect(page.locator("#results")).toBeVisible({ timeout: 150_000 });
  await expect(page.locator("#results")).toHaveAttribute("data-found", "5");
  // keyboard only: type the words, but don't use them yet; they survive every redraw while the file is re-read
  const box = page.getByTestId("need").getByRole("textbox", { name: "Not right? Type how it should be said" });
  await box.focus();
  await expect(box).toHaveAttribute("spellcheck", "false"); // some spell checkers send what is typed to a company
  await page.keyboard.type("four out of four");
  await page.getByRole("radio", { name: "four over four" }).check();
  await expect(page.locator("#status")).toHaveText("Done. Fractions are now said like “four over four”.", { timeout: 60_000 });
  const card = page.getByTestId("need");
  await expect(card).toHaveCount(1);
  await expect(page.getByRole("heading", { name: "1 piece of math I can't tell" })).toBeVisible();
  await expect(card).toContainText("Can't tell, page 1");
  await expect(card.getByRole("img")).toBeVisible();
  await expect(card.getByTestId("need-frame")).toBeVisible(); // the frame the picture's words speak of
  await expect(page.getByTestId("row-ok")).toHaveCount(4);
  await expect(page.getByTestId("row-ok").first()).toHaveText(/two over one/);
  await expect(page.getByTestId("count")).toHaveText("5 pieces found, 1 can't tell, 4 put into words, 4 in the fixed PDF.");
  expect(await axe(page)).toEqual([]);
  await expect(page.locator("#net-summary")).toContainText("Requests I can see from this page: 0. Nothing went out.");
  await expect(page.locator("#net-summary")).not.toContainText("can be off");
  if (SHOTS) {
    await page.setViewportSize({ width: 1440, height: 900 });
    await card.screenshot({ path: path.join(SHOTS, "read-it-over-extension-cant-tell.jpg"), quality: 85 });
  }

  // the typed words are still there; Enter uses them
  await expect(box).toHaveValue("four out of four");
  await expect(card.getByTestId("done-typed")).toBeVisible();
  // every count the page shows from here on, also the ones that stand only while the PDF is written again
  await page.evaluate(() => {
    const seen: string[] = ((window as unknown as { __counts: string[] }).__counts = []);
    const read = () => {
      const now = document.querySelector('[data-testid="count"]')!.textContent!.trim() + " " + document.querySelector("#results h1, #results h2")!.textContent!.trim();
      if (now !== seen.at(-1)) seen.push(now);
    };
    new MutationObserver(read).observe(document.querySelector("#results")!, { childList: true, subtree: true, characterData: true });
  });
  await box.focus();
  await page.keyboard.press("Enter");
  await expect(card).toContainText("Done, page 1");
  await expect(card).toContainText("four out of four");
  await expect(card).not.toContainText("null"); // a part that isn't there is left out, not printed
  await expect(card).toBeFocused();
  await expect(page.getByRole("heading", { name: "1 piece of math checked by you" })).toBeVisible();
  const [dl] = await Promise.all([page.waitForEvent("download"), page.locator("#download").click()]);
  const bytes = fs.readFileSync((await dl.path())!);
  expect(bytes.includes(Buffer.from("four out of four"))).toBe(true);
  expect(bytes.includes(Buffer.from("two over two"))).toBe(true);
  expect(bytes.includes(Buffer.from("two halves"))).toBe(false);

  // Change puts the card back; Use my guess takes the reader's own words
  await card.getByRole("button", { name: "Change" }).click();
  await card.getByTestId("use-guess").click();
  await expect(card).toContainText("Done, page 1");
  await expect(page.locator("#download")).toBeEnabled({ timeout: 60_000 });
  const counts = await page.evaluate(() => (window as unknown as { __counts: string[] }).__counts);
  expect(new Set(counts), "the counts and the headline agree at every moment, also while the PDF is written again").toEqual(new Set([
    "5 pieces found, 0 can't tell, 5 put into words, 5 in the fixed PDF. Every piece of math I found is in words in the fixed PDF.",
    "5 pieces found, 1 can't tell, 4 put into words, 4 in the fixed PDF. I can't tell one piece of math yet.",
  ]));
  await page.close();
});

for (const robot of [true, false]) {
  test(robot ? "a robot opens the fix page: the page itself puts the silent voice in" : "a visitor opens the fix page: nothing is swapped", async () => {
    const page = await context.newPage();
    // takes the launcher's silent voice away to see what the page does by itself; this counter makes no sound either
    await page.addInitScript((isRobot) => {
      const w = window as unknown as { __spoken?: string[]; __counter: object };
      delete w.__spoken;
      w.__counter = { speak() {}, cancel() {}, getVoices: () => [] };
      Object.defineProperty(window, "speechSynthesis", { value: w.__counter, configurable: true });
      if (!isRobot) Object.defineProperty(Navigator.prototype, "webdriver", { get: () => false, configurable: true });
    }, robot);
    await page.goto(`chrome-extension://${extId}/fix.html`);
    expect(await spoken(page)).toEqual(robot ? [] : null);
    expect(await page.evaluate(() => window.speechSynthesis === (window as unknown as { __counter: object }).__counter)).toBe(!robot);
    await page.close();
  });
}

test("popup: clear names, axe 0, and a friendly note when the tab isn't a PDF", async () => {
  const page = await context.newPage();
  await page.goto(`chrome-extension://${extId}/popup.html`);
  await expect(page.getByRole("button", { name: "Choose a PDF from this computer" })).toBeVisible();
  await expect(page.locator("#where")).not.toHaveText("Checking this tab…");
  await expect(page.locator("body")).toHaveAttribute("data-ready", "");
  expect(await axe(page)).toEqual([]);
  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, "read-it-over-extension-popup.jpg"), quality: 85 });
  await page.close();
});

test("a file that isn't a PDF gets a friendly message", async () => {
  const page = await context.newPage();
  await page.goto(`chrome-extension://${extId}/fix.html`);
  await page.locator("#file").setInputFiles({ name: "notes.pdf", mimeType: "application/pdf", buffer: Buffer.from("hello, not a pdf") });
  await expect(page.locator("#error")).toBeVisible();
  await expect(page.locator("#error-msg")).toHaveText("That file isn't a PDF.");
  expect(await axe(page)).toEqual([]);
  await page.close();
});
