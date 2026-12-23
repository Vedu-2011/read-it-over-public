// The zip a judge downloads: same bytes every time, one folder inside, and that folder loads and fixes a worksheet in a
// brand-new Chrome profile with nothing else around it (unzipped into an empty temp folder, away from the repo).
import { chromium, expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";

const ROOT = path.join(import.meta.dirname, "..");
const NY_PDF = path.join(ROOT, "..", "web", "public", "samples", "ny2023-grade3-page9.pdf");
const sha = (f: string) => createHash("sha256").update(fs.readFileSync(f)).digest("hex");

test("npm run zip: same bytes twice, one folder, loads in a fresh profile and fixes the sample", async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "rio-zip-"));
  const a = path.join(tmp, "a.zip");
  const b = path.join(tmp, "b.zip");
  execFileSync("node", ["scripts/zip.mjs", path.join(ROOT, "dist"), a], { cwd: ROOT });
  execFileSync("node", ["scripts/zip.mjs", path.join(ROOT, "dist"), b], { cwd: ROOT });
  expect(sha(a)).toBe(sha(b));
  expect(fs.statSync(a).size).toBeLessThan(11 * 1024 * 1024);

  const clean = path.join(tmp, "Downloads");
  fs.mkdirSync(clean);
  execFileSync("unzip", ["-q", a, "-d", clean]);
  expect(fs.readdirSync(clean)).toEqual(["read-it-over"]);
  const folder = path.join(clean, "read-it-over");
  expect(fs.existsSync(path.join(folder, "manifest.json"))).toBe(true);

  const context = await launchSilentContext(chromium, path.join(tmp, "profile"), {
    channel: "chromium", headless: true, args: [`--disable-extensions-except=${folder}`, `--load-extension=${folder}`],
  });
  try {
    let [sw] = context.serviceWorkers();
    if (!sw) sw = await context.waitForEvent("serviceworker");
    const page = await context.newPage();
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(`chrome-extension://${new URL(sw.url()).host}/fix.html`);
    await page.locator("#file").setInputFiles(NY_PDF);
    await expect(page.locator("#results-h")).toBeVisible({ timeout: 150_000 });
    await expect(page.getByTestId("row-ok").or(page.getByTestId("need"))).toHaveCount(5);
    expect(errors).toEqual([]);
  } finally {
    await context.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
