import AxeBuilder from "@axe-core/playwright";
import { chromium, expect, test, type BrowserContext, type Page } from "@playwright/test";
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

// Every way a PDF can go wrong, the way a teacher meets it: one plain sentence and a next step, never a blank page.
// Also: the first screen, the reader warming up as the page opens, and what shows while a file is read.
const DIST = path.join(import.meta.dirname, "..", "dist");
const FIX = path.join(import.meta.dirname, "fixtures");
const NY_PDF = path.join(import.meta.dirname, "..", "..", "web", "public", "samples", "ny2023-grade3-page9.pdf");
const BIG = 40 * 1024 * 1024;

let context: BrowserContext;
let ext: string;
let server: http.Server;
let base: string;
let port: number;

function send(res: http.ServerResponse, status: number, type: string, body: string | Buffer) {
  res.writeHead(status, { "content-type": type, "access-control-allow-origin": "*", "content-length": Buffer.byteLength(body) });
  res.end(body);
}
const routes: Record<string, (res: http.ServerResponse) => void> = {
  "/good.pdf": (res) => send(res, 200, "application/pdf", fs.readFileSync(NY_PDF)),
  // a link that ends in .pdf but opens a web page (a school site's viewer or a sign-in page)
  "/page.pdf": (res) => send(res, 200, "text/html", "<!doctype html><title>Worksheets</title><p>Click here for the worksheet.</p>"),
  // the same, served without saying it is HTML
  "/sneaky.pdf": (res) => send(res, 200, "application/octet-stream", "<!DOCTYPE html><html><body>Sign in</body></html>"),
  "/blocked.pdf": (res) => send(res, 403, "text/html", "<h1>Forbidden</h1>"),
  "/gone.pdf": (res) => send(res, 404, "text/html", "<h1>Not found</h1>"),
  "/big.pdf": (res) => send(res, 200, "application/pdf", Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(BIG)])),
  // a site that sends no CORS header: Chrome needs the teacher's OK before the extension may download it
  "/nocors.pdf": (res) => { res.writeHead(200, { "content-type": "application/pdf" }); res.end(fs.readFileSync(NY_PDF)); },
  // says no the first time, like a site Chrome needs an OK for, then yes
  "/after-ok.pdf": (res) => (seen.filter((r) => r.url === "/after-ok.pdf").length > 1 ? routes["/good.pdf"] : routes["/nocors.pdf"])(res),
  // the same, but the second answer waits until the test lets it go
  "/slow-ok.pdf": (res) => {
    if (seen.filter((r) => r.url === "/slow-ok.pdf").length > 1) slow.push(() => routes["/good.pdf"](res));
    else routes["/nocors.pdf"](res);
  },
};
const slow: (() => void)[] = [];
const seen: { url?: string; cookie?: string; referer?: string }[] = [];

test.beforeAll(async () => {
  server = http.createServer((req, res) => (seen.push({ url: req.url, cookie: req.headers.cookie, referer: req.headers.referer }), routes[new URL(req.url || "/", "http://x").pathname] ?? ((r) => send(r, 404, "text/plain", "no")))(res));
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", () => r()));
  port = (server.address() as AddressInfo).port;
  base = `http://127.0.0.1:${port}`;
  context = await launchSilentContext(chromium, "", {
    channel: "chromium",
    headless: true,
    acceptDownloads: true,
    args: [`--disable-extensions-except=${DIST}`, `--load-extension=${DIST}`],
  });
  let [sw] = context.serviceWorkers();
  if (!sw) sw = await context.waitForEvent("serviceworker");
  ext = `chrome-extension://${new URL(sw.url()).host}`;
});

test.afterAll(async () => {
  await context?.close();
  server?.close();
});

async function axe(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

async function problem(page: Page, message: string, hint: RegExp) {
  await expect(page.locator("#error-msg")).toHaveText(message, { timeout: 60_000 });
  await expect(page.locator("#error-hint")).toHaveText(hint);
  await expect(page.locator("#error")).toBeFocused();
  // there is always a next step on the page itself
  await expect(page.getByRole("button", { name: "Choose a PDF" })).toBeVisible();
}

const LINKS: [string, string, RegExp, boolean][] = [
  ["/page.pdf", "That link opens a web page, not a PDF.", /right-click that one/, false],
  ["/sneaky.pdf", "That link opens a web page, not a PDF.", /right-click that one/, false],
  ["/blocked.pdf", "That website wouldn't let me download the PDF.", /save it to this computer/, false],
  ["/gone.pdf", "That PDF isn't at this link anymore.", /Ask for a new link/, false],
  ["/big.pdf", "That file is bigger than 25 MB.", /split the PDF/, false],
];
for (const [route, message, hint] of LINKS) {
  test(`link ${route}: "${message}"`, async () => {
    const page = await context.newPage();
    await page.goto(`${ext}/fix.html?src=${encodeURIComponent(base + route)}`);
    await problem(page, message, hint);
    if (route === "/page.pdf") expect(await axe(page)).toEqual([]);
    await page.close();
  });
}

test("offline: says so, offers to try again or choose a saved file", async () => {
  const page = await context.newPage();
  await context.setOffline(true);
  try {
    await page.goto(`${ext}/fix.html?src=${encodeURIComponent(base + "/good.pdf")}`);
    await problem(page, "You're offline, so I can't download this PDF.", /choose a PDF you already saved/);
    await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
  } finally {
    await context.setOffline(false);
  }
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.locator("#results")).toBeVisible({ timeout: 150_000 });
  await page.close();
});

test("a site that blocks extensions: one click to allow, or choose a saved file", async () => {
  const page = await context.newPage();
  await page.goto(`${ext}/fix.html?src=${encodeURIComponent(`http://localhost:${port}/nocors.pdf`)}`);
  await expect(page.getByRole("heading", { name: "One click to read this file" })).toBeVisible({ timeout: 30_000 });
  await expect(page.locator("#perm-host")).toHaveText(`localhost:${port}`);
  await expect(page.getByRole("button", { name: "Allow and fix this PDF" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Choose a saved PDF instead" })).toBeVisible();
  expect(await axe(page)).toEqual([]);
  await page.close();
});

/** Stands in for Chrome's own box (SAMPLE). What is held is shared by every tab of the extension, as in Chrome. */
async function fakePermissions(page: Page, held: string[] = []) {
  await page.addInitScript((start) => {
    const read = (key: string): string[] => JSON.parse(localStorage.getItem(key) || "[]");
    const log = (what: string) => localStorage.setItem("test-log", JSON.stringify([...read("test-log"), what]));
    const save = (list: string[]) => localStorage.setItem("test-held", JSON.stringify(list));
    if (start.length) save(start);
    const p = chrome.permissions as unknown as Record<string, unknown>;
    p.request = async ({ origins }: { origins: string[] }) => { save([...read("test-held"), ...origins]); log(`ask ${origins}`); return true; };
    p.contains = async ({ origins }: { origins: string[] }) => origins.every((o) => read("test-held").includes(o));
    p.getAll = async () => ({ origins: read("test-held"), permissions: [] });
    p.remove = async ({ origins }: { origins: string[] }) => { save(read("test-held").filter((o) => !origins.includes(o))); log(`forget ${origins}`); return true; };
    const real = window.fetch;
    window.fetch = (input, init) => { if (/^http/.test(String(input))) log("download"); return real(input, init); };
  }, held);
}
const kept = (page: Page, key: "test-log" | "test-held") => page.evaluate((k) => JSON.parse(localStorage.getItem(k) || "[]") as string[], key);
async function forgetTest(page: Page) {
  await page.evaluate(() => localStorage.clear());
  await page.close();
}

test("after the OK: the file is downloaded once, and Chrome is told to forget that site (SAMPLE: Chrome's own box is stood in for)", async () => {
  const page = await context.newPage();
  await fakePermissions(page);
  await page.goto(`${ext}/fix.html?src=${encodeURIComponent(`${base}/after-ok.pdf`)}`);
  await page.getByRole("button", { name: "Allow and fix this PDF" }).click({ timeout: 30_000 });
  await expect(page.locator("#results")).toBeVisible({ timeout: 150_000 });
  // the first download is the one the website blocked
  expect(await kept(page, "test-log")).toEqual(["download", `ask ${base}/*`, "download", `forget ${base}/*`]);
  await forgetTest(page);
});

test("a site left over from a tab closed too early is given back when the page opens", async () => {
  const page = await context.newPage();
  await fakePermissions(page, ["https://left.example/*"]);
  await page.goto(`${ext}/fix.html`);
  await expect.poll(() => kept(page, "test-held")).toEqual([]);
  expect(await kept(page, "test-log")).toEqual(["forget https://left.example/*"]);
  await forgetTest(page);
});

test("two tabs: one never takes the other's OK away mid-download, and the last one gives it back", async () => {
  const link = `${ext}/fix.html?src=${encodeURIComponent(`${base}/slow-ok.pdf`)}`;
  const first = await context.newPage();
  await fakePermissions(first);
  await first.goto(link);
  await first.getByRole("button", { name: "Allow and fix this PDF" }).click({ timeout: 30_000 });
  await expect.poll(() => slow.length).toBe(1); // the download has started and waits

  // a second tab, with a link the website blocks: it still asks, though the first tab's OK is there
  const second = await context.newPage();
  await fakePermissions(second);
  await second.goto(`${ext}/fix.html?src=${encodeURIComponent(`${base}/nocors.pdf`)}`);
  await expect(second.getByRole("heading", { name: "One click to read this file" })).toBeVisible({ timeout: 30_000 });
  expect(await kept(second, "test-held")).toEqual([`${base}/*`]);

  slow.pop()!();
  await expect(first.locator("#results")).toBeVisible({ timeout: 150_000 });
  expect(await kept(first, "test-held")).toEqual([]);
  await second.close();
  await forgetTest(first);
});

test("the download carries nothing about the person: no cookie, no page it came from", async () => {
  await context.addCookies([{ name: "session", value: "teacher-7391", url: base }]);
  const page = await context.newPage();
  await page.addInitScript(() => {
    const real = window.fetch;
    window.fetch = (input, init) => {
      if (/^http/.test(String(input))) (window as unknown as { __init: unknown }).__init = { ...init, signal: undefined };
      return real(input, init);
    };
  });
  seen.length = 0;
  await page.goto(`${ext}/fix.html?src=${encodeURIComponent(base + "/good.pdf")}`);
  await expect(page.locator("#results")).toBeVisible({ timeout: 150_000 });
  expect(await page.evaluate(() => (window as unknown as { __init: unknown }).__init)).toEqual({ credentials: "omit", referrerPolicy: "no-referrer", cache: "no-store" });
  const asked = seen.filter((r) => r.url === "/good.pdf");
  expect(asked).toHaveLength(1);
  expect(asked[0].cookie).toBeUndefined();
  expect(asked[0].referer).toBeUndefined();
  await context.clearCookies();
  await page.close();
});

for (const bad of ["not a web address", "javascript:alert(1)", "file:///etc/passwd", "http://", "chrome://settings"]) {
  test(`a link that is no web address (${bad}): says so instead of loading forever`, async () => {
    const page = await context.newPage();
    await page.goto(`${ext}/fix.html?src=${encodeURIComponent(bad)}`);
    await problem(page, "I can only open web addresses.", /Choose the file from this computer/);
    await page.close();
  });
}

const FILES: [string, string, RegExp][] = [
  ["scanned.pdf", "I can't find any text in this file, so I can't read it.", /most likely a scan/],
  ["locked.pdf", "This PDF is locked with a password.", /save a copy without one/],
];
for (const [file, message, hint] of FILES) {
  test(`file ${file}: "${message}"`, async () => {
    const page = await context.newPage();
    await page.goto(`${ext}/fix.html`);
    await page.locator("#file").setInputFiles(path.join(FIX, file));
    await problem(page, message, hint);
    await page.close();
  });
}

test("a worksheet with no math: says so, no fixed PDF to download, try another is the main button", async () => {
  const page = await context.newPage();
  await page.goto(`${ext}/fix.html`);
  await page.locator("#file").setInputFiles(path.join(FIX, "no-math.pdf"));
  await expect(page.getByRole("heading", { name: "I found no math to read on this page." })).toBeVisible({ timeout: 150_000 });
  await expect(page.getByTestId("can-miss")).toHaveText("I can miss some. Please look before you hand this out.");
  await expect(page.locator("#status")).toContainText("I can miss some. Please look before you hand this out.");
  await expect(page.getByTestId("download-pdf")).toBeHidden();
  await expect(page.getByTestId("download-web")).toBeHidden();
  await expect(page.locator("#style")).toBeHidden();
  await expect(page.getByTestId("again")).toHaveClass("btn");
  expect(await axe(page)).toEqual([]);
  await page.getByTestId("again").click();
  await expect(page.locator("#start")).toBeVisible();
  await expect(page.locator("#choose")).toBeFocused();
  await page.close();
});

test("a PDF whose own reading tags have no safe place for the math: the website's words, and the web copy instead of a PDF", async () => {
  const page = await context.newPage();
  await page.goto(`${ext}/fix.html`);
  await page.locator("#file").setInputFiles(path.join(FIX, "tagged.pdf"));
  await expect(page.getByRole("heading", { name: "Every piece of math I found is in words in the web copy." })).toBeVisible({ timeout: 150_000 });
  await expect(page.getByTestId("note-tagged")).toHaveText(/came with its own reading tags, and I found no safe place in them for the math/);
  await expect(page.getByTestId("download-pdf")).toBeHidden();
  const web = page.getByTestId("download-web");
  await expect(web).toHaveText("Download the web copy");
  const [dl] = await Promise.all([page.waitForEvent("download"), web.click()]);
  expect(dl.suggestedFilename()).toBe("tagged - web copy.html");
  expect(fs.readFileSync((await dl.path())!, "utf8")).toContain("<mfrac><mn>4</mn><mn>4</mn></mfrac>");
  expect(await axe(page)).toEqual([]);
  await page.close();
});

test("first screen: the reader starts loading as the page opens, axe 0, keyboard reaches Choose first", async () => {
  const page = await context.newPage();
  await page.goto(`${ext}/fix.html`);
  await expect(page.getByRole("heading", { name: "Fix the math in a worksheet PDF" })).toBeVisible();
  await expect(page.locator("#warm-label")).toHaveText(/Getting the reader ready on this computer|The reader is ready/);
  expect(await axe(page)).toEqual([]);
  await page.keyboard.press("Tab");
  await expect(page.locator("#choose")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.locator("#sample")).toBeFocused();
  await expect(page.locator("#warm-label")).toHaveText("The reader is ready. Choose a PDF and it starts at once.", { timeout: 60_000 });

  // the New York page works with no file at all
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Every piece of math I found is in words in the fixed PDF." })).toBeVisible({ timeout: 60_000 });
  await page.close();
});

test("while the reader works: page 1 and what the file says today, before any result", async () => {
  const page = await context.newPage();
  // SAMPLE for the test only: hold the reader's answer back 4 s so the waiting screen can be looked at
  await page.addInitScript(() => {
    const W = window.Worker;
    window.Worker = class extends W {
      constructor(url: string | URL, opts?: WorkerOptions) {
        super(url, opts);
        this.addEventListener("message", (e: MessageEvent) => {
          if (!e.data?.result?.readings || (e as MessageEvent & { held?: boolean }).held) return;
          e.stopImmediatePropagation();
          setTimeout(() => this.dispatchEvent(Object.assign(new MessageEvent("message", { data: e.data }), { held: true })), 4000);
        });
      }
    } as typeof Worker;
  });
  await page.goto(`${ext}/fix.html`);
  await page.locator("#file").setInputFiles(NY_PDF);
  await expect(page.getByRole("heading", { name: "I'm still reading this file." })).toBeVisible();
  await expect(page.locator("#preview")).toBeVisible({ timeout: 10_000 });
  await expect(page.locator("#preview")).toContainText("The file says");
  await expect(page.locator("#preview-text")).toContainText("A rule was used to create the number pattern");
  await expect(page.locator("#preview-pages")).toHaveText("1 page");
  expect(await axe(page)).toEqual([]);
  await expect(page.locator("#results")).toBeVisible({ timeout: 60_000 });
  await page.close();
});

test("the reader can't load: a plain message on the first screen and after choosing a file, and no sample offered", async () => {
  const page = await context.newPage();
  // SAMPLE for the test only: point the math reader's worker at a file that doesn't exist, the way a broken install would.
  await page.addInitScript(() => {
    const W = window.Worker;
    window.Worker = class extends W {
      constructor(url: string | URL, opts?: WorkerOptions) {
        super(String(url).includes("engine-worker") ? "no-such-reader.js" : url, opts);
      }
    } as typeof Worker;
  });
  await page.goto(`${ext}/fix.html`);
  await expect(page.locator("#warm-label")).toHaveText("The math reader didn't start.", { timeout: 20_000 });
  await page.locator("#file").setInputFiles(NY_PDF);
  await expect(page.locator("#error-msg")).toHaveText("The math reader didn't start.", { timeout: 20_000 });
  await expect(page.locator("#error-hint")).toContainText("chrome://extensions");
  await expect(page.locator("#error")).toBeFocused();
  await expect(page.locator("#error-sample")).toBeHidden();
  await page.close();
});
