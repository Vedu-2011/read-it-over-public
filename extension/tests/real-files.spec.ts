import { chromium, expect, test, type BrowserContext } from "@playwright/test";
import { execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import os from "node:os";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

// Five real released tests (not frozen): the extension's fixed PDF must be byte-identical to `python -m engine fix`.
// Needs the raw PDFs in ~/Hackathons/_data/forge and a Python with numpy + pypdf (FORGE_PY). Skips if either is missing.
const REPO = path.join(import.meta.dirname, "..", "..");
const DIST = path.join(import.meta.dirname, "..", "dist");
const DATA = process.env.FORGE_DATA || path.join(os.homedir(), "Hackathons", "_data", "forge");
const PY = process.env.FORGE_PY || path.join(os.homedir(), "Hackathons", "ForgeHacks", ".venv", "bin", "python");
const FILES = ["ny2023g3", "ny2023g7", "ma2021g5", "ma2022g6", "ma2023g8"];
const OUT = fs.mkdtempSync(path.join(os.tmpdir(), "rio-ext-"));
const sha = (b: Buffer) => crypto.createHash("sha256").update(b).digest("hex");

test.skip(!fs.existsSync(path.join(DATA, "ny2023g3.pdf")) || !fs.existsSync(PY), "raw PDFs or Python not on this computer");

let context: BrowserContext;
let extId: string;
let server: http.Server;
let base: string;

test.beforeAll(async () => {
  server = http.createServer((req, res) => {
    const name = (req.url || "").slice(1);
    if (FILES.map((f) => f + ".pdf").includes(name)) {
      res.writeHead(200, { "content-type": "application/pdf", "access-control-allow-origin": "*" });
      fs.createReadStream(path.join(DATA, name)).pipe(res);
    } else {
      res.writeHead(404).end();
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

for (const f of FILES) {
  test(`${f}: the extension's fixed PDF is byte-identical to python -m engine fix`, async () => {
    const cliOut = path.join(OUT, `${f}.cli.pdf`);
    const report = path.join(OUT, `${f}.report.json`);
    execFileSync(PY, ["-m", "engine", "fix", path.join(DATA, `${f}.pdf`), "-o", cliOut, "--report", report], { cwd: REPO });
    const cli = fs.readFileSync(cliOut);
    const rep = JSON.parse(fs.readFileSync(report, "utf8"));

    const page = await context.newPage();
    await page.goto(`chrome-extension://${extId}/fix.html?src=${encodeURIComponent(`${base}/${f}.pdf`)}`);
    await expect(page.locator("#results")).toBeVisible({ timeout: 170_000 });
    await expect(page.locator("#results")).toHaveAttribute("data-found", String(rep.readings));
    // a file with more than one page gets the page map, one mark per page
    const pages = await page.locator("#pages > .pg").count();
    await expect(page.locator("#map")).toBeVisible({ visible: pages > 1 });
    if (pages > 1) await expect(page.locator(".pl-map-mark")).toHaveCount(pages);
    // When a PDF's own reading tags have no safe place for any of the math, nothing is written into it. So, like the website,
    // the extension offers the web copy instead of a PDF that would be the same as the original.
    if (rep.formulas_written.length === 0 && (rep.pages_already_tagged?.length || 0) > 0) {
      await expect(page.getByTestId("download-pdf")).toBeHidden();
      await expect(page.getByTestId("download-web")).toHaveText("Download the web copy");
      await expect(page.getByTestId("note-tagged")).toContainText("came with its own reading tags");
      console.log(`${f}: no safe place in its tags (${rep.pages_already_tagged.length} pages), web copy offered → ${await page.getByTestId("note-tagged").innerText()}`);
      await page.close();
      return;
    }
    const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 120_000 }), page.locator("#download").click()]);
    const ext = fs.readFileSync((await dl.path())!);
    console.log(`${f}: readings ${rep.readings}, tagged ${rep.formulas_written.length}, cli ${sha(cli).slice(0, 16)}, extension ${sha(ext).slice(0, 16)}, ${ext.length} bytes`);
    expect(ext.length).toBe(cli.length);
    expect(sha(ext)).toBe(sha(cli));

    // the teacher is told what still needs a person (picture pages, drawings, math its own tags had no safe place for)
    const needs = (rep.pages_picture_only?.length || 0) + (rep.pages_with_unread_drawings?.length || 0) + (rep.formulas_skipped || []).filter((s) => s.why === "page_already_tagged").length + (rep.pages_not_fixed?.length || 0);
    await expect(page.locator("#left")).toBeVisible({ visible: needs > 0 });
    if (needs) console.log(`${f}: still needs a person → ${(await page.locator("#left-list").innerText()).replace(/\n/g, " | ")}`);
    await page.close();
  });
}
