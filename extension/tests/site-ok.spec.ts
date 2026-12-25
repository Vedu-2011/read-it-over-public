import { chromium, expect, test, type BrowserContext, type Page, type Worker } from "@playwright/test";
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import os from "node:os";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

// One OK is for one download. These use Chrome's REAL permissions: the test tells Chrome yes for two made-up sites once,
// on chrome://extensions, so its own box (which no headless browser can show) is skipped. Nothing here is stood in for.
const DIST = path.join(import.meta.dirname, "..", "dist");
const NY = fs.readFileSync(path.join(import.meta.dirname, "..", "..", "web", "public", "samples", "ny2023-grade3-page9.pdf"));
const ASK = "One click to read this file";

let context: BrowserContext;
let sw: Worker;
let ext: string;
const sites: { base: string; server: http.Server }[] = [];
const seen: string[] = [];
const waiting: (() => void)[] = [];

// No site here lets an extension in by itself. /slow answers the second time only when the test says so,
// /never sends nothing at all, and /moved and /move-open pass the download on to the second site (which opens /open to all).
// /trip goes to the second site and back, all open to extensions, so the extension sees only where it ended.
// /round passes it on to the second site, which passes it back to the first one's /open.
async function site() {
  const server = http.createServer((req, res) => {
    const url = `http://${req.headers.host}${req.url}`;
    seen.push(url);
    const open = { "access-control-allow-origin": "*" };
    if (req.url === "/moved.pdf") return res.writeHead(302, { location: `${sites[1].base}/landed.pdf`, ...open }).end();
    if (req.url === "/move-open.pdf") return res.writeHead(302, { location: `${sites[1].base}/open.pdf`, ...open }).end();
    if (req.url === "/trip.pdf") return res.writeHead(302, { location: `${sites[1].base}/between.pdf`, ...open }).end();
    if (req.url === "/between.pdf") return res.writeHead(302, { location: `${sites[0].base}/open.pdf`, ...open }).end();
    if (req.url === "/round.pdf") return res.writeHead(302, { location: `${sites[1].base}/back.pdf` }).end();
    if (req.url === "/back.pdf") return res.writeHead(302, { location: `${sites[0].base}/open.pdf` }).end();
    if (req.url === "/open.pdf") return res.writeHead(200, { "content-type": "application/pdf", ...open }).end(NY);
    if (req.url === "/never.pdf") return;
    // hangs up on the first try; Chrome asks again by itself when the connection had been used before
    if (req.url === "/drop.pdf") return seen.filter((u) => u === url).length === 1 ? void req.socket.destroy() : res.writeHead(200, { "content-type": "application/pdf", ...open }).end(NY);
    const send = () => res.writeHead(200, { "content-type": "application/pdf" }).end(NY);
    if (req.url!.startsWith("/slow") && seen.filter((u) => u === url).length > 1) waiting.push(send);
    else send();
  });
  server.keepAliveTimeout = 60_000;
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", () => r()));
  sites.push({ server, base: `http://127.0.0.1:${(server.address() as AddressInfo).port}` });
}

test.beforeAll(async () => {
  await site();
  await site();
  context = await launchSilentContext(chromium, fs.mkdtempSync(path.join(os.tmpdir(), "rio-ok-")), {
    channel: "chromium", headless: true, args: [`--disable-extensions-except=${DIST}`, `--load-extension=${DIST}`],
  });
  sw = context.serviceWorkers()[0] ?? (await context.waitForEvent("serviceworker"));
  ext = `chrome-extension://${new URL(sw.url()).host}`;
  const page = await context.newPage();
  await page.goto("chrome://extensions");
  for (const s of sites) {
    await page.evaluate(([id, origin]) => (chrome as unknown as { developerPrivate: { addHostPermission(id: string, o: string): Promise<void> } })
      .developerPrivate.addHostPermission(id, origin), [new URL(ext).host, `${s.base}/*`]);
  }
  await page.close();
  await tab().then((p) => p.close()); // opening the extension gives both back; Chrome still remembers the yes
  await expect.poll(allowed).toEqual([]);
});
test.afterAll(async () => {
  await context?.close();
  for (const s of sites) { s.server.closeAllConnections(); s.server.close(); }
});
test.afterEach(async () => {
  for (const send of waiting.splice(0)) send();
  for (const p of context.pages().filter((p) => p.url().startsWith(ext))) await p.close();
  await tab().then(async (p) => { await expect.poll(allowed).toEqual([]); await p.close(); });
});

const allowed = () => sw.evaluate(async () => (await chrome.permissions.getAll()).origins);
async function tab(link = "") {
  const page = await context.newPage();
  await page.goto(`${ext}/fix.html${link && `?src=${encodeURIComponent(link)}`}`);
  return page;
}
const question = (page: Page) => expect(page.getByRole("heading", { name: ASK })).toBeVisible({ timeout: 30_000 });
const results = (page: Page) => expect(page.locator("#results")).toBeVisible({ timeout: 120_000 });
/** A tab that was told yes and is still downloading. */
async function downloading(link: string) {
  const page = await tab(link);
  await question(page);
  await page.locator("#allow").click();
  await expect.poll(() => waiting.length).toBeGreaterThan(0);
  return page;
}

test("the yes works, is asked for each file, and is given back each time", async () => {
  for (const file of ["/one.pdf", "/two.pdf"]) {
    const page = await tab(sites[0].base + file);
    await question(page);
    expect(await allowed()).toEqual([]);
    await page.locator("#allow").click();
    await results(page);
    expect(await allowed()).toEqual([]);
    expect(seen.filter((u) => u.endsWith(file)).length).toBe(2); // once before the question and once after the yes, as /privacy says
    await expect(page.locator("#net-summary")).toContainText("Requests I can see from this page: 2."); // the try, and the download
    await page.close();
  }
});

test("another file from the same site is asked about, even while a first tab has its yes", async () => {
  const first = await downloading(`${sites[0].base}/slow-a.pdf`);
  const second = await tab(`${sites[0].base}/other.pdf`);
  await question(second);
  // saying yes there and finishing does not end the first tab's download
  await second.locator("#allow").click();
  await results(second);
  expect(await allowed()).toEqual([`${sites[0].base}/*`]); // the first tab still needs it
  waiting.shift()!();
  await results(first);
  await expect.poll(allowed).toEqual([]);
});

test("a yes left over from a closed tab, or from before a reload, is never used without asking", async () => {
  const link = `${sites[0].base}/slow-b.pdf`;
  await (await downloading(link)).close();
  expect(await allowed()).toEqual([`${sites[0].base}/*`]);
  const next = await tab(`${sites[0].base}/third.pdf`);
  await question(next);
  expect(await allowed()).toEqual([]);
  await next.close();

  const page = await downloading(`${sites[0].base}/slow-c.pdf`);
  await page.reload();
  await expect.poll(() => waiting.length).toBe(3); // slow-b's, this tab's first, and the try after the reload
  waiting.pop()!();
  await question(page);
  expect(await allowed()).toEqual([]);
});

test("opening the toolbar popup gives a left-over yes back too", async () => {
  await (await downloading(`${sites[0].base}/slow-d.pdf`)).close();
  expect(await allowed()).toEqual([`${sites[0].base}/*`]);
  const popup = await context.newPage();
  await popup.goto(`${ext}/popup.html`);
  await expect.poll(allowed).toEqual([]);
});

test("a finished download gives its site back while another tab still downloads from another site", async () => {
  await downloading(`${sites[0].base}/slow-e.pdf`);
  const done = await tab(`${sites[1].base}/done.pdf`);
  await question(done);
  await done.locator("#allow").click();
  await results(done);
  expect(await allowed()).toEqual([`${sites[0].base}/*`]);
});

test("a site that passes the download on can't use another tab's yes", async () => {
  const other = await downloading(`${sites[1].base}/slow-f.pdf`);
  const page = await tab(`${sites[0].base}/moved.pdf`);
  await question(page); // the second site is open for the other tab only
  await expect(page.locator("#perm-host")).toHaveText(new URL(sites[0].base).host);
  await page.locator("#allow").click();
  await expect(page.locator("#error-msg")).toHaveText("I couldn't download this PDF.");
  await other.close();
});

test("a download passed on through another tab's site and back can't use that tab's yes", async () => {
  await downloading(`${sites[1].base}/slow-h.pdf`);
  const page = await tab(`${sites[0].base}/round.pdf`);
  await question(page);
  await page.locator("#allow").click();
  await expect(page.locator("#error-msg")).toHaveText("I couldn't download this PDF.");
  expect(await allowed()).toEqual([`${sites[1].base}/*`]);
});

test("a yes for a site covers its other ports for this download only, never for another tab's", async () => {
  const page = await tab();
  const got = await page.evaluate(async (address) => {
    const { watchSites } = await import("./site-ok.js" as string);
    const mine = await watchSites("http://127.0.0.1/*");
    const every = { origins: ["http://127.0.0.1/*"] };
    // another tab's OK for the site on every port, given back before this tab's file starts to arrive
    chrome.permissions.getAll = (async () => every) as unknown as typeof chrome.permissions.getAll;
    const other = await watchSites();
    const out = [await mine.borrowed(address, true), await other.borrowed(address, false), await other.borrowed("https://127.0.0.1/a.pdf", false)];
    mine.stop();
    other.stop();
    return out;
  }, `${sites[0].base}/a.pdf`);
  expect(got).toEqual([false, true, false]);
});

test("choosing another file ends the download and gives the site back", async () => {
  const page = await downloading(`${sites[0].base}/slow-g.pdf`);
  await page.locator("#file").setInputFiles({ name: "mine.pdf", mimeType: "application/pdf", buffer: NY });
  await expect.poll(allowed).toEqual([]);
  await results(page);
  await expect(page.locator("#results-name")).toHaveText("mine.pdf");
  await expect(page.locator("#net-summary")).toContainText("2 were for a PDF, from"); // the try, and the one that was ended
  await expect(page.locator("#net-summary")).toContainText("I see nothing else going out.");
});

test("a file chosen while Chrome's box is open stays, and a late yes is given back", async () => {
  const page = await tab(`${sites[0].base}/late.pdf`);
  await question(page);
  await page.evaluate(() => { // Chrome's box stays open until the test answers it, with Chrome's real yes
    const real = chrome.permissions.request.bind(chrome.permissions);
    chrome.permissions.request = ((what: chrome.permissions.Permissions) => new Promise((done) => {
      (window as unknown as { answer: () => void }).answer = () => done(real(what));
    })) as typeof chrome.permissions.request;
  });
  await page.locator("#allow").click();
  await page.locator("#file").setInputFiles({ name: "mine.pdf", mimeType: "application/pdf", buffer: NY });
  await results(page);
  const before = seen.length;
  const given = page.evaluate(() => new Promise<void>((r) => chrome.permissions.onRemoved.addListener(() => r())));
  await page.evaluate(() => (window as unknown as { answer: () => void }).answer());
  await given;
  expect(await allowed()).toEqual([]);
  expect(seen.length).toBe(before);
  await expect(page.locator("#results-name")).toHaveText("mine.pdf");
  await expect(page.locator("#results")).toBeVisible();
});

test("saying no in Chrome's box: nothing more is asked for, and the page says so (SAMPLE: the no is stood in for)", async () => {
  const page = await tab(`${sites[0].base}/no.pdf`);
  await question(page);
  await page.evaluate(() => { chrome.permissions.request = (async () => false) as typeof chrome.permissions.request; });
  await page.locator("#allow").click();
  await expect(page.locator("#error-msg")).toHaveText("No problem. I didn't open that file.");
  expect(seen.filter((u) => u.endsWith("/no.pdf")).length).toBe(1);
  expect(await allowed()).toEqual([]);
});

test("a yes that is gone before the download starts is asked for again (SAMPLE: the lost yes is stood in for)", async () => {
  const page = await tab(`${sites[0].base}/lost.pdf`);
  await question(page);
  await page.evaluate(() => { chrome.permissions.request = (async () => true) as typeof chrome.permissions.request; });
  await page.locator("#allow").click();
  await expect.poll(() => seen.filter((u) => u.endsWith("/lost.pdf")).length).toBe(2);
  await question(page);
});

test("the network check names the address a download was passed on to", async () => {
  const page = await tab(`${sites[0].base}/move-open.pdf`);
  await results(page);
  await expect(page.locator("#net-summary")).toContainText("Requests I can see from this page: 2.");
  await expect(page.locator("#net-list li")).toHaveText([`${sites[1].base}/open.pdf`]);
  await expect(page.locator("#net-summary")).toContainText("for this PDF, from");
  // it still counts after another file is chosen, and that file is not called the downloaded one
  await page.locator("#again").click();
  await page.locator("#file").setInputFiles({ name: "mine.pdf", mimeType: "application/pdf", buffer: NY });
  await expect(page.locator("#results-name")).toHaveText("mine.pdf", { timeout: 120_000 });
  await expect(page.locator("#net-summary")).toContainText("for a PDF, from");
  await expect(page.locator("#net-summary")).toContainText("Requests I can see from this page: 2.");
  await expect(page.locator("#net-list li")).toHaveText([`${sites[1].base}/open.pdf`]);
});

test("a download that went through a second website and came back: the count never claims to be the whole count", async () => {
  const from = seen.length;
  const page = await tab(`${sites[0].base}/trip.pdf`);
  await results(page);
  expect(seen.slice(from)).toEqual([`${sites[0].base}/trip.pdf`, `${sites[1].base}/between.pdf`, `${sites[0].base}/open.pdf`]); // three really left
  await expect(page.locator("#net-summary")).toContainText("Requests I can see from this page: 2.");
  await expect(page.locator("#net-summary")).toContainText("I can only see the last one.");
  await expect(page.locator("#net-summary")).toContainText("1 went to another address:");
  await expect(page.locator("#net-list li")).toHaveText([`${sites[0].base}/open.pdf`]);
});

test("a request Chrome repeats by itself: the count says it can be off", async () => {
  const page = await tab();
  await page.evaluate(async (url) => { await (await fetch(url)).arrayBuffer(); }, `${sites[0].base}/open.pdf`); // leaves a connection open
  const from = seen.length;
  await page.goto(`${ext}/fix.html?src=${encodeURIComponent(`${sites[0].base}/drop.pdf`)}`);
  await results(page);
  expect(seen.slice(from)).toEqual([`${sites[0].base}/drop.pdf`, `${sites[0].base}/drop.pdf`]); // two really left
  await expect(page.locator("#net-summary")).toContainText("Requests I can see from this page: 1.");
  await expect(page.locator("#net-summary")).toContainText("it can be off: Chrome may ask a website again");
});

test("a failed download that was passed on: the network check says what it can't see", async () => {
  const page = await tab(`${sites[0].base}/moved.pdf`);
  await question(page);
  expect(seen).toContain(`${sites[1].base}/landed.pdf`);
  await page.locator("#file").setInputFiles({ name: "mine.pdf", mimeType: "application/pdf", buffer: NY });
  await results(page);
  await expect(page.locator("#net-summary")).toContainText("When a download fails, Chrome doesn't tell me if the website passed it on.");
  await expect(page.locator("#net-summary")).toContainText("I see nothing else going out.");
});

test("a website that never answers: the download ends by itself and says so", async () => {
  const page = await tab();
  const got = await page.evaluate(async (url) => {
    const { download, QUIET_MS } = await import("./get-pdf.js" as string);
    return { ...(await download(url, { quietMs: 400 })), limit: QUIET_MS };
  }, `${sites[0].base}/never.pdf`);
  expect(got).toMatchObject({ limit: 60_000, problem: { message: "The download stopped part way.", retry: true } });
});

test("a website that stops after the yes: the page says so after a minute, and the site is given back", async () => {
  const page = await context.newPage();
  await page.clock.install();
  await page.goto(`${ext}/fix.html?src=${encodeURIComponent(`${sites[0].base}/slow-i.pdf`)}`);
  await question(page);
  await page.locator("#allow").click();
  await expect.poll(() => waiting.length).toBe(1);
  await page.clock.fastForward(61_000);
  await expect(page.locator("#error-msg")).toHaveText("The download stopped part way.");
  await expect.poll(allowed).toEqual([]);
});

test("a download ended before it began asks the website for nothing", async () => {
  const page = await tab();
  const link = `${sites[0].base}/ended.pdf`;
  await page.evaluate(async (url) => {
    const { download } = await import("./get-pdf.js" as string);
    await download(url, { signal: AbortSignal.abort() });
  }, link);
  expect(seen).not.toContain(link);
});
