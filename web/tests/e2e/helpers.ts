import { test as base, type Browser, type Page } from "@playwright/test";
import { silentVoice } from "../../lib/silent-voice";
import { keepSilent } from "../silent-browser.mjs";

/** Every test uses this `test`, not Playwright's own: each page it opens starts with the silent voice, asked for or not. */
export const test = base.extend<object, { browser: Browser }>({
  browser: [async ({ browser }, use) => use(keepSilent(browser)), { scope: "worker" }],
});

/** Swaps this page's voice for the silent one, so a test can check exactly which words would be spoken.
 *  This checks the text and the word timing events, not the sound. */
export async function stubSpeech(page: Page, onDevice = true) {
  await page.addInitScript(silentVoice, { onDevice });
}

export async function spoken(page: Page): Promise<string[]> {
  return page.evaluate(() => (window as unknown as { __spoken: string[] }).__spoken);
}

/** The key that goes to the next link or button. In Safari plain Tab stops only at text boxes, and Option+Tab goes to
 *  everything, unless the person has turned on "Press Tab to highlight each item on a webpage". */
export const tabKey = (page: Page) => (page.context().browser()?.browserType().name() === "webkit" ? "Alt+Tab" : "Tab");

/** Presses Tab until the focused element matches, and returns how many presses it took. Fails after `max`. */
export async function tabTo(page: Page, testId: string, max = 30): Promise<number> {
  for (let i = 1; i <= max; i++) {
    await page.keyboard.press(tabKey(page));
    const id = await page.evaluate(() => document.activeElement?.getAttribute("data-testid"));
    if (id === testId) return i;
  }
  throw new Error(`Tab never reached ${testId}`);
}

/** TEST ONLY: marks the first reading the engine returns as "Can't tell", to exercise that UI.
 *  The real New York page has no Can't tell items. This is a SAMPLE, not engine output.
 *  `nameless` = the way the engine sends math it has no words for: no speech, and a mark its font can't name. */
export async function forceFirstCantTell(page: Page, nameless = false) {
  await page.addInitScript((bare) => {
    const RealWorker = window.Worker;
    class TestWorker extends RealWorker {
      constructor(url: string | URL, opts?: WorkerOptions) {
        super(url, opts);
        this.addEventListener("message", (e: MessageEvent) => {
          const r = e.data?.result?.readings;
          if (e.data?.type === "done" && Array.isArray(r) && r.length) {
            r[0].status = "cant_tell";
            r[0].why = bare ? "unknown_symbol" : "low_confidence";
            if (bare) {
              r[0].speech = null;
              r[0].glyphs[0].ch = null;
            }
          }
        });
      }
    }
    window.Worker = TestWorker;
  }, nameless);
}
