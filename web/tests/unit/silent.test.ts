import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

// A headless browser speaks through the computer's real speakers, so every browser is opened by tests/silent-browser.mjs.
// This reads every script and test in the repo and fails if one opens a browser by itself.
const REPO = path.resolve(import.meta.dirname, "..", "..", "..");
const SKIP = new Set(["node_modules", "out", "dist", "build", "public", "test-results", "playwright-report", "__pycache__"]);
const CODE = /\.(m?[jt]sx?|c[jt]s|py|sh)$|^package\.json$/;

const LAUNCHER = "web/tests/silent-browser.mjs";
const THIS_FILE = "web/tests/unit/silent.test.ts";
/** Uses Playwright's own `test` to see what a page does without the helper. It counts calls to the real voice and never passes them on. */
const COUNTS_THE_REAL_VOICE = "web/tests/e2e/silent.spec.ts";

/** Files that belong to other lanes and still open a browser themselves. Take a file off once it uses the launcher
 *  (the last test fails until you do). Never add one. */
const NOT_YET = [
  // the engine (fh1): these open a bare test page or a PDF, with nothing on it that speaks
  "engine/browser_check/engine_run.mjs",
  "engine/browser_check/run.mjs",
  "engine/browser_check/speed_run.mjs",
  "engine/dev/chrome_ax.mjs",
  "engine/dev/chrome_open.mjs",
];

const OPENS_A_BROWSER: [RegExp, string][] = [
  [/\blaunch(PersistentContext|Server)?\s*\(/, "opens a browser itself"],
  [/connectOverCDP\s*\(|\b(chromium|firefox|webkit)\.connect\s*\(/, "takes over a browser that is already open"],
  [/\bpuppeteer\b|\bselenium\b/, "uses another browser robot"],
  [/\bexecutablePath\s*\(/, "starts the browser program directly"],
  [/playwright["',\s]+(--?[\w=-]+["',\s]+)*(open|codegen|screenshot|pdf|cr|wk|ff)\b/, "opens a browser from the command line"],
  [/Google Chrome|chrome-headless-shell|--remote-debugging-p/, "starts Chrome directly"],
];
/** `import { test } from "@playwright/test"`: its pages do not get the silent voice. The one in helpers.ts does. */
const PLAIN_TEST = /import\s+(?!type\b)(\w+\s*,\s*)?(\{[^}]*(?<!type )\btest\b[^}]*\}|\*\s*as\s+\w+)\s*from\s*["'](@playwright\/test|playwright\/test)["']/;

/** `async ({ page }) =>`: a page from Playwright's own browser. */
const TAKES_A_PLAIN_PAGE = /\(\s*\{[^}]*\b(page|context|browser)\b[^}]*\}\s*(,\s*\w+\s*)?\)\s*=>/;

function whyLoud(source: string): string[] {
  const why = OPENS_A_BROWSER.filter(([re]) => re.test(source)).map(([, says]) => says);
  // an extension needs its own profile, so its tests use Playwright's test, but only with pages from launchSilentContext
  const onlySilentPages = /\blaunchSilentContext\(/.test(source) && !TAKES_A_PLAIN_PAGE.test(source);
  if (PLAIN_TEST.test(source) && !onlySilentPages) why.push("uses Playwright's own test");
  return why;
}

function* files(dir: string): Generator<string> {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.name.startsWith(".") || SKIP.has(e.name)) continue;
    const full = path.join(dir, e.name);
    if (e.isDirectory()) yield* files(full);
    else if (CODE.test(e.name)) yield path.relative(REPO, full).split(path.sep).join("/");
  }
}
const read = (file: string) => fs.readFileSync(path.join(REPO, file), "utf8");
const all = [...files(REPO)];

describe("no test or script can make a sound", () => {
  it("every browser is opened by tests/silent-browser.mjs", () => {
    expect(all).toContain("web/scripts/record-gpu.mjs"); // it really looked
    const allowed = new Set([LAUNCHER, THIS_FILE, COUNTS_THE_REAL_VOICE, "web/tests/e2e/helpers.ts", ...NOT_YET]);
    const loud = all.filter((f) => !allowed.has(f)).flatMap((f) => whyLoud(read(f)).map((w) => `${f}: ${w}`));
    expect(loud, "use launchSilent from web/tests/silent-browser.mjs, and `test` from tests/e2e/helpers").toEqual([]);
  });

  it("the browser `npm run e2e` opens is quiet, and helpers.ts gives every page the silent voice", () => {
    expect(read(LAUNCHER)).toMatch(/QUIET_ARGS = \["--mute-audio"\]/);
    expect(read("web/playwright.config.ts")).toMatch(/launchOptions: \{ args: QUIET_ARGS \}/);
    expect(read("web/tests/e2e/helpers.ts")).toMatch(/keepSilent\(browser\)/);
    const counts = read(COUNTS_THE_REAL_VOICE);
    expect(counts).toMatch(/test\.beforeEach\(async \(\{ page \}\) => \{\s*await countRealVoice\(page\);/);
    expect(OPENS_A_BROWSER.some(([re]) => re.test(counts))).toBe(false);
  });

  it("the check sees each way of opening a browser", () => {
    for (const loud of [
      "const b = await chromium.launch();",
      "await chromium.launchPersistentContext('', {})",
      "browser = p.chromium.launch(headless=True)",
      "await chromium.connectOverCDP('http://localhost:9222')",
      "await chromium.connectOverCDP(process.env.CDP_URL)",
      "await chromium.connect(ws)",
      'spawn(chromium.executablePath(), ["--headless", url])',
      '"shot": "playwright screenshot http://localhost out.png"',
      "npx playwright --browser=chromium screenshot http://localhost out.png",
      'import pw, { test } from "@playwright/test";',
      'import * as pw from "@playwright/test";',
      'import puppeteer from "puppeteer";',
      "npx playwright screenshot http://localhost out.png",
      'execFileSync("npx", ["playwright", "screenshot", url])',
      'import { expect, test } from "@playwright/test";',
      'import {\n  test as base,\n} from "@playwright/test";',
      'import { test } from "@playwright/test"; launchSilentContext(chromium, ""); test("x", async ({ page }) => {});',
    ]) expect(whyLoud(loud), loud).not.toEqual([]);
    for (const fine of [
      "const b = await launchSilent(chromium);",
      'await launchSilentContext(chromium, "");',
      'import { test } from "@playwright/test"; launchSilentContext(chromium, ""); test("x", async () => {});',
      'import { expect, type Page } from "@playwright/test";',
      'import type { Page } from "@playwright/test";',
      'import { test } from "./helpers";',
      '"e2e": "playwright test"',
      "server.connect(port)",
    ]) expect(whyLoud(fine), fine).toEqual([]);
  });

  it("the not-yet list only shrinks", () => {
    const done = NOT_YET.filter((f) => !all.includes(f) || !whyLoud(read(f)).length);
    expect(done, "these no longer open a browser themselves: take them off NOT_YET").toEqual([]);
  });
});
