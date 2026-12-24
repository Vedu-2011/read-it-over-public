import { expect, type Page } from "@playwright/test";
import { stubSpeech, tabTo, test } from "./helpers";

/* What happens when something goes wrong or is done in an unusual order. */
test.beforeEach(async ({ page }) => {
  await stubSpeech(page);
  await page.setViewportSize({ width: 1440, height: 900 });
});

/** Fails every script file that holds this text, as a dropped connection would. */
async function blockScripts(page: Page, holding: RegExp): Promise<() => number> {
  let blocked = 0;
  await page.route("**/_next/static/chunks/*.js", async (route) => {
    const res = await route.fetch();
    if (!holding.test(await res.text())) return route.fulfill({ response: res });
    blocked += 1;
    return route.abort();
  });
  return () => blocked;
}

const scrollInto = (page: Page, selector: string, part: number) =>
  page.evaluate(([s, p]) => {
    const el = document.querySelector<HTMLElement>(s as string)!;
    const top = el.getBoundingClientRect().top + window.scrollY;
    window.scrollTo(0, top + (el.offsetHeight - window.innerHeight) * (p as number));
  }, [selector, part] as const);

test("if the motion library never loads, the tall scenes still follow the scroll", async ({ page }) => {
  const blocked = await blockScripts(page, /GreenSock|gsap\.com/);
  await page.goto("/");
  await scrollInto(page, ".hs", 0.95);
  await expect.poll(() => page.locator(".hs-pin").getAttribute("data-step"), { timeout: 10_000 }).toBe("3");
  await expect(page.locator(".cb-line")).toHaveText("133 of 133");
  await scrollInto(page, ".qs", 0.7);
  await expect(page.locator(".qs-pin")).toHaveAttribute("data-part", "fixed", { timeout: 10_000 });
  for (const row of await page.locator(".qp-fixed .qp-band").all()) await expect(row).toHaveCSS("clip-path", /^inset\(0(px|%)?( 0(px|%)?)*\)$/);
  expect(blocked()).toBeGreaterThan(0);
});

test("if the 3D file never loads, the still picture stays and the page keeps working", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.addInitScript(() => { // a test browser draws in software; here it passes for one with a graphics chip
    for (const gl of [WebGLRenderingContext, WebGL2RenderingContext]) {
      const real = gl.prototype.getParameter;
      gl.prototype.getParameter = function (this: WebGLRenderingContext, what: number) { return what === 37446 ? "A graphics chip" : real.call(this, what); };
    }
  });
  const blocked = await blockScripts(page, /WebGLRenderer/);
  await page.goto("/");
  await expect.poll(blocked, { timeout: 15_000 }).toBeGreaterThan(0);
  await page.waitForTimeout(1000);
  await expect(page.locator("[data-testid=hear-fraction] .frac-stage")).toHaveAttribute("data-live", "false");
  await expect(page.locator("[data-testid=hear-fraction] .part-top")).toBeVisible();
  expect(errors).toEqual([]);
});

test("where 3D is drawn in software the still picture stays, so leaving home never freezes", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("html.mw")).toHaveCount(0, { timeout: 15_000 }); // the live scene comes in after the intro
  await page.waitForTimeout(3000);
  await expect(page.locator("[data-testid=hear-fraction] .part-top")).toBeVisible();
  await expect(page.locator("[data-testid=hear-fraction] canvas")).toHaveCount(0);
});

test("the header hides on the way down but the keyboard can still reach it", async ({ page }) => {
  await page.goto("/how/");
  await page.mouse.move(700, 450);
  for (let i = 0; i < 6; i++) { await page.mouse.wheel(0, 400); await page.waitForTimeout(80); }
  await expect(page.locator("html")).toHaveAttribute("data-head", "away");
  await expect(page.locator(".site-head .capsule-link").first()).not.toBeInViewport();
  await page.locator(".site-head .capsule-link").first().focus();
  await expect(page.locator(".site-head .capsule-link").first()).toBeFocused();
  await expect(page.locator(".site-head .capsule-link").first()).toBeInViewport();
});

test("the footer link opens its note, also when the address already points there", async ({ page }) => {
  await page.goto("/how/");
  const link = page.locator(".site-foot a");
  await link.click();
  await expect(page.locator("#limits")).toHaveAttribute("open", "");
  await page.locator("#limits summary").click();
  await expect(page.locator("#limits")).not.toHaveAttribute("open", "");
  await link.click();
  await expect(page.locator("#limits")).toHaveAttribute("open", "");
});

test("a new page opens at its top, and Back returns to the same place", async ({ page }) => {
  await page.goto("/how/");
  await page.waitForTimeout(1500);
  await scrollInto(page, "#notes", 0);
  await page.waitForTimeout(600);
  const before = await page.evaluate(() => window.scrollY);
  expect(before).toBeGreaterThan(2000);
  await page.mouse.move(700, 450);
  await page.mouse.wheel(0, -500); // brings the header back and leaves a glide running
  await page.waitForTimeout(150);
  await page.locator(".site-head .capsule-link", { hasText: "Fix a worksheet" }).click();
  await expect(page).toHaveURL(/\/fix\/$/);
  await page.waitForTimeout(1200);
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await page.goBack();
  await expect(page).toHaveURL(/\/how\/$/);
  await page.waitForTimeout(1200);
  const after = await page.evaluate(() => window.scrollY);
  expect(Math.abs(after - before)).toBeLessThan(700);
});

test("two PDFs dropped at once: it says so and stays on the page", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(800);
  await page.evaluate(() => {
    const dt = new DataTransfer();
    ["a.pdf", "b.pdf"].forEach((n) => dt.items.add(new File(["%PDF-1.4"], n, { type: "application/pdf" })));
    window.dispatchEvent(new DragEvent("drop", { dataTransfer: dt, bubbles: true, cancelable: true }));
  });
  await expect(page.locator(".pd-note")).toHaveText("One worksheet at a time. Drop a single PDF.");
  await expect(page).toHaveURL(/\/$/);
});

test("the C key flips Question 16 only when the focus is inside it", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1500);
  await tabTo(page, "hear-file", 9);
  const y = () => page.evaluate(() => Math.round(window.scrollY));
  // wait for the glide to the play button to finish
  let start = -1;
  await expect.poll(async () => { const was = start; start = await y(); return start === was; }, { timeout: 15_000, intervals: [500] }).toBe(true);
  await page.evaluate(() => (document.activeElement as HTMLElement).blur());
  const part = await page.locator(".qs-pin").getAttribute("data-part");
  await expect(page.locator(".qs-fix kbd")).toBeHidden();
  await page.keyboard.press("c");
  await page.waitForTimeout(800);
  expect(Math.abs((await y()) - start)).toBeLessThan(5);
  await expect(page.locator(".qs-pin")).toHaveAttribute("data-part", part!);
  await page.getByTestId("hear-file").focus();
  await expect(page.locator(".qs-fix kbd")).toBeVisible();
  await page.keyboard.press("c");
  await expect(page.locator(".qs-pin")).toHaveAttribute("data-part", part === "file" ? "fixed" : "file");
});

test("words that are only drawn late or large are still there to be read", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".hs-cant")).toContainText("I ask you instead of guessing");
  // drawn behind a wipe, but never taken away from someone who is not looking at the screen
  expect(await page.locator(".hs-cant, .hs-view h3").evaluateAll((els) => els.filter((el) => el.closest("[aria-hidden=true]") || getComputedStyle(el).visibility !== "visible" || getComputedStyle(el).display === "none").length)).toBe(0);
  await page.goto("/how/");
  await expect(page.locator(".how-huge").first()).not.toHaveAttribute("aria-hidden", "true");
});

test("a voice that never starts does not leave the button stuck on Stop", async ({ page }) => {
  await page.addInitScript(() => { window.speechSynthesis.speak = () => {}; });
  await page.goto("/");
  await page.waitForTimeout(1500);
  const button = page.getByTestId("hear-fraction");
  await button.click();
  await expect(button).toHaveAccessibleName("Press to stop");
  await expect(button).toHaveAccessibleName("Press to hear this fraction", { timeout: 15_000 });
});
