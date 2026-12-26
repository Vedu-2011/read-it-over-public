import fs from "node:fs";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect } from "@playwright/test";
import { test } from "./helpers";

const PAGES = ["/", "/fix/", "/how/", "/privacy/"];

for (const path of PAGES) {
  for (const width of [375, 1440]) {
    test(`axe: 0 violations on ${path} at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(path);
      // the worksheet fades in once on load: read the colors when everything that moves has come to rest
      await page.waitForFunction(() => document.getAnimations().every((a) => a.playState === "finished"), null, { timeout: 15_000 });
      const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
      expect(r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
    });
  }

  test(`structure on ${path}: one h1, landmarks, no skipped heading levels`, async ({ page }) => {
    await page.goto(path);
    await expect(page.locator("h1")).toHaveCount(1);
    await expect(page.getByRole("main")).toHaveCount(1);
    await expect(page.getByRole("navigation")).toHaveCount(1);
    await expect(page.getByRole("contentinfo")).toHaveCount(1);
    const levels = await page.locator("h1, h2, h3, h4").evaluateAll((els) => els.filter((e) => (e as HTMLElement).offsetParent !== null || e.closest(".sr-only")).map((e) => Number(e.tagName[1])));
    for (let i = 1; i < levels.length; i++) expect(levels[i] - levels[i - 1]).toBeLessThanOrEqual(1);
  });

  test(`200% zoom on ${path}: no sideways scrolling`, async ({ page }) => {
    // 200% zoom of a 1280px window = a 640px CSS viewport
    await page.setViewportSize({ width: 640, height: 800 });
    await page.goto(path);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });

  test(`375px on ${path}: no sideways scrolling`, async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 800 });
    await page.goto(path);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });
}

test("/how explains four fourths and shows what two experts said: one with no name, one in his own approved words", async ({ page }) => {
  await page.goto("/how/");
  const why = page.getByTestId("why-fourths");
  await expect(why).toContainText("Massachusetts");
  await expect(why).toContainText("four over four");
  const experts = page.getByTestId("experts");
  await expect(experts.getByRole("heading", { name: "What experts told me, and what I changed" })).toBeVisible();
  await expect(experts.locator("li")).toHaveCount(2);
  await expect(experts).toContainText("A researcher who studies STEM education for blind students");
  await expect(experts).toContainText("not an endorsement");
  await expect(experts).not.toContainText(/\b(Dr|Prof)\.? [A-Z]/);
  // the sentence he approved, word for word as docs/FEEDBACK.md has it
  const said = fs.readFileSync(path.resolve(__dirname, "../../../docs/FEEDBACK.md"), "utf8").match(/^> (.*Frank Mittelbach.*)$/m)![1];
  const his = experts.getByTestId("mittelbach");
  await expect(his.locator("p").first()).toHaveText(said.replace(/^"/, "“").replace(/" Frank/, "” Frank"));
  await expect(his.locator("p").last()).toHaveText("He hasn’t tested this app.");
});
