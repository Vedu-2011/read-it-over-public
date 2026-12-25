import { expect, type BrowserContext, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { forceFirstCantTell, spoken, stubSpeech, test } from "./helpers";

// "Your file never leaves this computer." This records every request the page and its workers make while a file is
// opened, read, answered, fixed and saved, and fails if any of them could carry the file.
const NAME = "zebra-homework-7391.pdf";
const BYTES = fs.readFileSync(path.resolve(__dirname, "../fixtures/mixed.pdf"));

interface Sent {
  method: string;
  url: string;
  headers: string;
  body: Buffer;
}

function record(context: BrowserContext, page: Page) {
  const sent: Sent[] = [];
  const sockets: string[] = [];
  context.on("request", (r) => sent.push({ method: r.method(), url: r.url(), headers: JSON.stringify(r.headers()), body: r.postDataBuffer() ?? Buffer.alloc(0) }));
  page.on("websocket", (w) => sockets.push(w.url()));
  return { sent, sockets };
}

/** Pieces of the file as they would look inside a request: plain, base64 at each of its three offsets, and hex. */
function fingerprints(bytes: Buffer): string[] {
  const out: string[] = [];
  for (let at = 0; at + 48 <= bytes.length; at += Math.max(48, Math.floor(bytes.length / 40))) {
    const cut = bytes.subarray(at, at + 48);
    if (new Set(cut).size < 12) continue; // runs of zeros or spaces are in every file
    out.push(cut.toString("latin1"), cut.toString("hex"));
    for (const o of [0, 1, 2]) out.push(cut.subarray(o, o + 36).toString("base64"));
  }
  return out;
}
const PRINTS = fingerprints(BYTES);

/** Every reason to think a request carries the file. Empty = clean. */
function leaks(sent: Sent[], origin: string): string[] {
  const why: string[] = [];
  for (const r of sent) {
    if (/^(blob|data):/.test(r.url)) continue; // stays inside the browser: this is how a download is made
    const u = new URL(r.url);
    const say = (w: string) => why.push(`${w}: ${r.method} ${r.url.slice(0, 120)}`);
    if (!["GET", "HEAD"].includes(r.method)) say("sends data");
    if (r.body.length) say(`has a body of ${r.body.length} bytes`);
    if (u.host !== new URL(origin).host) say("goes to an unknown place");
    const text = `${r.url}\n${decodeURIComponent(r.url.replace(/%(?![0-9a-f]{2})/gi, "%25"))}\n${r.headers}\n${r.body.toString("latin1")}`;
    if (/zebra|7391/i.test(text)) say("names the file or the typed words");
    if (PRINTS.some((p) => text.includes(p))) say("holds part of the file");
  }
  return why;
}

test("no request carries the file while it is opened, read, fixed and saved", async ({ page, context, baseURL }) => {
  const net = record(context, page);
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles({ name: NAME, mimeType: "application/pdf", buffer: BYTES });
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  for (const id of ["download-pdf", "download-web"]) {
    await Promise.all([page.waitForEvent("download"), page.getByTestId(id).click()]);
  }
  await page.getByTestId("play").first().click();
  await page.waitForTimeout(1500);

  // the recorder really sees the worker: the reader's own files came through it
  expect(net.sent.some((r) => r.url.endsWith("/py/session.py"))).toBe(true);
  expect(net.sent.some((r) => r.url.includes("/pyodide/"))).toBe(true);
  expect(net.sockets).toEqual([]);
  expect(leaks(net.sent, baseURL!)).toEqual([]);
  console.log(`privacy: ${net.sent.length} requests recorded, 0 carried the file`);
});

test("the check itself works: a page or worker that did send the file is caught", async ({ page, context, baseURL }) => {
  const net = record(context, page);
  // this test plays the leaky website, and nothing leaves the test
  await context.route("**/leak*", (r) => r.fulfill({ status: 204 }));
  // the site's own headers would stop this leak before the recorder could see it, so this page comes without them
  await context.route("**/fix/", async (r) => {
    const real = await r.fetch();
    await r.fulfill({ status: 200, contentType: "text/html", body: await real.text() });
  });
  await page.goto("/fix/");
  await page.evaluate(async (b64) => {
    await fetch("/leak?name=zebra-homework-7391.pdf");
    await fetch(`/leak?part=${encodeURIComponent(b64.slice(0, 3000))}`);
    await fetch("/leak", { method: "POST", body: Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)) });
    const src = `fetch("${location.origin}/leak-worker",{method:"POST",body:"x"}).finally(()=>postMessage(1))`;
    await new Promise((done) => (new Worker(URL.createObjectURL(new Blob([src]))).onmessage = done));
  }, BYTES.toString("base64"));
  const found = leaks(net.sent, baseURL!).join("\n");
  expect(found).toContain("names the file");
  expect(found).toContain("holds part of the file");
  expect(found).toMatch(/sends data: POST \S+\/leak\b/);
  expect(found).toMatch(/sends data: POST \S+\/leak-worker/);
});

test("with the internet cut off after the reader has loaded, a new file is still read and fixed", async ({ page, context }) => {
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("check")).toHaveText(/Checked again in your browser: the same 5 readings/, { timeout: 90_000 });
  await context.setOffline(true);
  await page.getByTestId("again").click();
  await page.getByTestId("file-input").setInputFiles({ name: NAME, mimeType: "application/pdf", buffer: BYTES });
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
});

test("a voice that lives on a server is never used: the words light up in silence", async ({ page }) => {
  await stubSpeech(page, false);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("no-voice").first()).toBeVisible();
  await expect(page.locator(".pl-now, .pl-bubble").first()).toBeVisible();
  expect(await spoken(page)).toEqual([]);
});

test("the privacy page names every place a file's name can stay, so the clearing steps really clear it", async ({ page }) => {
  await page.goto("/privacy/");
  await expect(page.locator("#saved")).toContainText("Your browser keeps its own list of downloads, with the names of the files.");
  const steps = page.locator("#remove");
  for (const step of [
    "delete the files you downloaded", "take them off your browser\u2019s list of downloads", "clear this site from your browser\u2019s history",
    "If you used the extension, take its page off your history too.", "Your browser may keep small traces in its own files for longer.",
  ]) await expect(steps).toContainText(step);
  await expect(page.locator("#chrome")).toContainText("A website can also see that this extension asked for the file.");
  await expect(page.locator("#chrome")).toContainText("It first tries the download without asking you.");
  await expect(page.locator("#chrome")).toContainText("After your yes, the extension downloads the file again, so the website sees another request.");
  await expect(page.locator("#chrome")).toContainText("That tab opens in a normal window, even if you let the extension work in Incognito");
});

// A font cut up by alphabet makes the browser ask the site for one more file the first time a word needs it, and that
// request tells the host which alphabet the word was in. So the site has one font file, and no word can ask for another.
test("letters from other alphabets, in a file's name or typed, make the browser ask for nothing new", async ({ page, context }) => {
  await forceFirstCantTell(page);
  const net = record(context, page);
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles({ name: "Łąka Tiếng Việt Ελληνικά Кириллица.pdf", mimeType: "application/pdf", buffer: BYTES });
  await expect(page.locator(".pl-file")).toHaveText("Łąka Tiếng Việt Ελληνικά Кириллица.pdf");
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  const before = net.sent.length;
  for (const words of ["ένα δεύτερο", "одна вторая", "một phần hai ệ ữ", "żółć jedna druga ł ő"]) {
    await page.getByTestId("type-answer").first().fill(words);
    await page.waitForTimeout(300);
  }
  await page.getByTestId("done-typed").first().click();
  await expect(page.getByTestId("need").first()).toContainText("żółć jedna druga");
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(500);
  expect(net.sent.slice(before).map((r) => r.url).filter((u) => !/^(blob|data):/.test(u))).toEqual([]);
  const fonts = new Set(net.sent.map((r) => r.url).filter((u) => /\.woff2?($|\?)/.test(u) && !u.startsWith("data:")));
  expect(fonts.size).toBe(1);
});

test("the built site holds one font file, for every letter", () => {
  const media = path.resolve(__dirname, "../../out/_next/static");
  const files = fs.readdirSync(media, { recursive: true }).map(String);
  expect(files.filter((f) => /\.(woff2?|ttf|otf)$/.test(f))).toHaveLength(1);
  for (const f of files.filter((f) => f.endsWith(".css"))) expect(fs.readFileSync(path.join(media, f), "utf8")).not.toContain("unicode-range");
});
