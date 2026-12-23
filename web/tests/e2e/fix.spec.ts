import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import { forceFirstCantTell, tabTo } from "./helpers";

async function axeViolations(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

test("keyboard only: New York page → 5 readings → both downloads, and the file is never sent anywhere", async ({ page, baseURL }) => {
  const requests: { method: string; url: string; body: number }[] = [];
  page.on("request", (r) => requests.push({ method: r.method(), url: r.url(), body: (r.postDataBuffer() ?? Buffer.alloc(0)).length }));

  await page.goto("/fix/");
  await tabTo(page, "sample");
  await page.keyboard.press("Enter");

  const heading = page.getByRole("heading", { name: "I found 5 math expressions." });
  await expect(heading).toBeVisible({ timeout: 90_000 });
  await expect(heading).toBeFocused();
  await expect(page.getByTestId("row-ok")).toHaveText([/four fourths/, /two over one/, /two halves/, /four over one/, /four halves/]);

  expect(await axeViolations(page)).toEqual([]);

  await tabTo(page, "download-pdf");
  const [pdf] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
  const pdfPath = await pdf.path();
  expect(pdf.suggestedFilename()).toMatch(/read it over\.pdf$/);
  const bytes = fs.readFileSync(pdfPath!);
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
  expect(bytes.includes(Buffer.from("four fourths"))).toBe(true);
  expect(bytes.includes(Buffer.from("four over four"))).toBe(false);

  await tabTo(page, "download-web");
  const [web] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
  const html = fs.readFileSync((await web.path())!, "utf8");
  expect(html).toContain("<mfrac><mn>4</mn><mn>4</mn></mfrac>");

  // Network proof for "Your file stays on this computer": every request is a GET or HEAD with no body,
  // going only to this site or to jsDelivr (where the Python runtime is downloaded from).
  const origin = new URL(baseURL!).host;
  const bad = requests.filter((r) => !["GET", "HEAD"].includes(r.method) || r.body > 0);
  expect(bad).toEqual([]);
  const hosts = new Set(requests.filter((r) => r.url.startsWith("http")).map((r) => new URL(r.url).host));
  for (const h of hosts) expect([origin, "cdn.jsdelivr.net"]).toContain(h);
});

test("Can't tell (SAMPLE: first reading forced) comes first with one-tap choices, and a typed answer is used", async ({ page }) => {
  await forceFirstCantTell(page);
  await page.goto("/fix/");
  await page.getByTestId("sample").click();
  const unsure = page.getByTestId("row-unsure");
  await expect(unsure).toHaveCount(1, { timeout: 90_000 });
  await expect(page.getByTestId("row-ok")).toHaveCount(4);

  // Can't tell is above the ready list
  const unsureBox = await unsure.boundingBox();
  const okBox = await page.getByTestId("row-ok").first().boundingBox();
  expect(unsureBox!.y).toBeLessThan(okBox!.y);

  await expect(unsure.getByRole("radio", { name: "Leave it out" })).toBeChecked();
  await unsure.getByRole("radio", { name: "Type what it says" }).check();
  await unsure.getByRole("textbox", { name: /What this expression says/ }).fill("four out of four");
  expect(await axeViolations(page)).toEqual([]);
  const [web] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
  const html = fs.readFileSync((await web.path())!, "utf8");
  expect(html).toContain('aria-label="four out of four"');
});

test("the fraction setting changes what is said and what goes into the downloaded PDF", async ({ page }) => {
  await page.goto("/fix/");
  await expect(page.getByTestId("style-teacher")).toBeChecked(); // default: the way a teacher says it
  await page.getByTestId("sample").click();
  const rows = page.getByTestId("row-ok");
  await expect(rows).toHaveText([/four fourths/, /two over one/, /two halves/, /four over one/, /four halves/], { timeout: 90_000 });

  await page.getByRole("radio", { name: /Say “four over four”/ }).check();
  await expect(rows).toHaveText([/four over four/, /two over one/, /two over two/, /four over one/, /four over two/]);
  await expect(page.getByTestId("status")).toHaveText(/four over four/);
  expect(await axeViolations(page)).toEqual([]);

  const [pdf] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  const bytes = fs.readFileSync((await pdf.path())!);
  expect(bytes.includes(Buffer.from("four over four"))).toBe(true);
  expect(bytes.includes(Buffer.from("four fourths"))).toBe(false);

  await page.getByTestId("style-teacher").check();
  await expect(rows.first()).toHaveText(/four fourths/);
  const [pdf2] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-pdf").click()]);
  const bytes2 = fs.readFileSync((await pdf2.path())!);
  expect(bytes2.includes(Buffer.from("four fourths"))).toBe(true);
});

test("a file that isn't a PDF gets a friendly message", async ({ page }) => {
  await page.goto("/fix/");
  await page.getByTestId("file-input").setInputFiles({ name: "notes.pdf", mimeType: "application/pdf", buffer: Buffer.from("hello, not a pdf") });
  await expect(page.getByTestId("error")).toBeVisible();
  await expect(page.getByTestId("error")).not.toContainText(/Error:|stack|undefined/);
});
