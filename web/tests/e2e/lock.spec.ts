import { expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { stubSpeech, test } from "./helpers";

// The headers that lock the site down, checked in a real browser: they are on every answer, they break nothing, and they stop what
// they are for. Also what /privacy promises about the browser: nothing is saved in it.
const PAGES = ["/", "/fix/", "/how/", "/privacy/", "/no-such-page/"];
const PDF = fs.readFileSync(path.resolve(__dirname, "../fixtures/mixed.pdf"));
const OUTSIDE = "https://outside.test";

// Remarks that refuse nothing: the test asks for a page that isn't there on purpose; Next.js loads the next page's styles early, which
// Chrome and Firefox both mention; and Firefox comments on how Pyodide was compiled and on its own order of small tasks.
const NOISE = new RegExp([
  "status of 404", "was preloaded using link preload but not used", "preloaded with link preload was not used within a few seconds",
  "WebAssembly exception handling 'try' instruction is deprecated", "execution of microtasks on this page was reordered",
].join("|"));

/** Everything the browser refused or complained about on this page. */
async function watch(page: Page) {
  const wrong: string[] = [];
  page.on("pageerror", (e) => wrong.push(`error: ${e}`));
  page.on("console", (m) => { if (["error", "warning"].includes(m.type()) && !NOISE.test(m.text())) wrong.push(`${m.type()}: ${m.text()}`); });
  await page.exposeFunction("__refused", (what: string) => wrong.push(`refused: ${what}`));
  await page.addInitScript(() => addEventListener("securitypolicyviolation", (e) =>
    (window as unknown as { __refused: (s: string) => void }).__refused(`${e.effectiveDirective} ${e.blockedURI} ${e.sourceFile}`)));
  return wrong;
}

test("every kind of answer carries the headers, and scripts are allowed by name only", async ({ request }) => {
  for (const url of [...PAGES, "/engine-worker.js", "/pdf.worker.min.mjs", "/downloads/read-it-over-extension.zip", "/samples/ny2023-grade3-page9.pdf"]) {
    const h = (await request.get(url)).headers();
    const rules = Object.fromEntries((h["content-security-policy"] ?? "").split("; ").map((r) => [r.split(" ")[0], r.split(" ").slice(1).join(" ")]));
    expect(rules, url).toMatchObject({
      "default-src": "'self'", "connect-src": "'self'", "worker-src": "'self'", "object-src": "'none'",
      "base-uri": "'self'", "form-action": "'self'", "frame-ancestors": "'none'",
    });
    expect(rules["script-src"]).toMatch(/^'self' 'wasm-unsafe-eval'( 'sha256-[\w+/]+=')+$/);
    expect(h, url).toMatchObject({ "x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "strict-origin-when-cross-origin" });
    expect(h["permissions-policy"], url).toContain("camera=(), microphone=(), geolocation=()");
  }
});

for (const width of [375, 1440]) {
  for (const url of PAGES) {
    test(`${url} at ${width}px: the browser refuses nothing and logs nothing`, async ({ page }) => {
      const wrong = await watch(page);
      await page.setViewportSize({ width, height: 900 });
      await page.goto(url);
      await page.evaluate(async () => {
        for (let y = 0; y < document.documentElement.scrollHeight; y += 600) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 30)); }
      });
      await page.waitForTimeout(700);
      expect(wrong).toEqual([]);
      await expect(page.getByRole("contentinfo").getByRole("link", { name: "Privacy" })).toHaveAttribute("href", "/privacy/");
    });
  }
}

test("a file is read, answered, fixed and saved with the lock on, and the browser keeps nothing", async ({ page, context }) => {
  const wrong = await watch(page);
  await stubSpeech(page);
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles({ name: "zebra-7391.pdf", mimeType: "application/pdf", buffer: PDF });
  await expect(page.getByTestId("page-counter")).toContainText("Read 3 of 3 pages", { timeout: 90_000 });
  await expect(page.getByTestId("download-pdf")).toBeEnabled({ timeout: 60_000 });
  for (const id of ["download-pdf", "download-web"]) await Promise.all([page.waitForEvent("download"), page.getByTestId(id).click()]);
  await page.getByTestId("play").first().click();
  await page.waitForTimeout(500);
  const kept = await page.evaluate(async () => ({
    local: Object.keys(localStorage),
    session: Object.keys(sessionStorage),
    databases: (await indexedDB.databases()).map((d) => d.name),
    caches: "caches" in window ? await caches.keys() : [],
    workers: (await navigator.serviceWorker?.getRegistrations())?.length ?? 0,
    cookie: document.cookie,
    address: location.href,
  }));
  expect(kept).toEqual({ local: [], session: [], databases: [], caches: [], workers: 0, cookie: "", address: expect.stringMatching(/\/fix\/$/) });
  expect(await context.cookies()).toEqual([]);
  expect(wrong).toEqual([]);
});

test("a script that got into a page would not run, and nothing can be sent to another site", async ({ page, context }) => {
  const reached: string[] = [];
  await context.route(`${OUTSIDE}/**`, (r) => { reached.push(r.request().url()); return r.fulfill({ status: 200, headers: { "access-control-allow-origin": "*" }, body: "" }); });
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  await expect(page.getByTestId("check")).toHaveText(/Checked again in your browser/, { timeout: 90_000 }); // the Python worker is up
  const ran = await page.evaluate(async (outside) => {
    const w = window as unknown as { __ran: string[] };
    w.__ran = [];
    const box = document.createElement("div");
    document.body.append(box);
    box.innerHTML = `<img src="/none.png" onerror="__ran.push('handler')"><img src="${outside}/img"><iframe src="${outside}/frame"></iframe><iframe srcdoc="<script>parent.__ran.push('srcdoc')</script>"></iframe>`;
    const add = (o: Partial<HTMLScriptElement>) => document.head.append(Object.assign(document.createElement("script"), o));
    add({ textContent: "__ran.push('inline')" });
    add({ src: `${outside}/script.js` });
    add({ src: URL.createObjectURL(new Blob(["__ran.push('blob')"])) });
    // a moment later, because the test tool itself may turn text into code while it is talking to the page
    setTimeout(() => { try { new Function("__ran.push('eval')")(); } catch {} }, 50);
    await fetch(`${outside}/fetch`).then(() => w.__ran.push("fetch"), () => {});
    navigator.sendBeacon(`${outside}/beacon`, "x");
    await new Promise((r) => setTimeout(r, 1000));
    return w.__ran;
  }, OUTSIDE);
  expect(ran).toEqual([]);
  const workers = page.workers().filter((w) => w.url().endsWith("/engine-worker.js"));
  expect(workers.length).toBeGreaterThan(0);
  for (const w of workers) expect(await w.evaluate((u) => fetch(u).then(() => "sent", () => "stopped"), `${OUTSIDE}/worker`)).toBe("stopped");
  expect(reached).toEqual([]);
});

test("another site can't put these pages in a frame", async ({ page, context, baseURL }) => {
  // the same page twice: once as the site serves it, once with the headers taken off, to show that this test can tell the two apart
  // (both are handed over by the test, because Chrome keeps any outside page from framing a local address)
  await context.route("**/fix/?*", async (r) => {
    const real = await r.fetch();
    if (r.request().url().endsWith("?bare")) await r.fulfill({ status: 200, contentType: "text/html", body: await real.text() });
    else await r.fulfill({ response: real });
  });
  const site = "http://outside.test"; // http, like the test server, so the browser's https rules can't be what stops the frame
  await context.route(`${site}/**`, (r) => r.fulfill({
    contentType: "text/html", body: `<iframe name="real" src="${baseURL}/fix/?real"></iframe><iframe name="bare" src="${baseURL}/fix/?bare"></iframe>`,
  }));
  await page.goto(`${site}/`, { waitUntil: "commit" });
  await expect(page.frameLocator('iframe[name="bare"]').locator("h1")).toHaveCount(1);
  await page.waitForTimeout(500);
  // a frame the browser refused may never answer at all, so the question gets two seconds
  const real = page.frames().find((f) => f.name() === "real");
  const seen = await Promise.race([real?.locator("h1").count().catch(() => 0) ?? 0, new Promise<number>((r) => setTimeout(() => r(0), 2000))]);
  expect(seen).toBe(0);
});
