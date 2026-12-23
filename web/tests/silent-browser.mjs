// THE ONLY PLACE A BROWSER IS OPENED. Every test and script uses this, so none of them can make a sound: a headless
// browser still speaks through the computer's real speakers. npm test fails if a file opens a browser any other way.
// Usage: const browser = await launchSilent(chromium, { args: [...] });
import { silentVoice } from "../lib/silent-voice.ts";

/** Turns off the page's own audio (video, music). It does not stop speechSynthesis: the silent voice does that. */
export const QUIET_ARGS = ["--mute-audio"];

const quiet = (options = {}) => ({ ...options, args: [...(options.args ?? []), ...QUIET_ARGS] });

/** Every page this browser opens from now on starts with the silent voice. `voice` is { pace, onDevice }.
 *  @template {import("@playwright/test").Browser} B  @param {B} browser  @returns {B} */
export function keepSilent(browser, voice = {}) {
  const open = browser.newContext.bind(browser);
  browser.newContext = async (options) => {
    const context = await open(options);
    await context.addInitScript(silentVoice, voice);
    return context;
  };
  browser.newPage = async (options) => {
    const context = await browser.newContext(options);
    const page = await context.newPage();
    page.once("close", () => context.close().catch(() => {}));
    return page;
  };
  return browser;
}

/** @param {import("@playwright/test").BrowserType} chromium 
 *  @param {import("@playwright/test").LaunchOptions} [options] */
export async function launchSilent(chromium, options = {}, voice = {}) {
  return keepSilent(await chromium.launch(quiet(options)), voice);
}

/** For a browser that needs its own profile folder, like one with an extension in it.
 *  @param {import("@playwright/test").BrowserType} chromium  @param {string} folder
 *  @param {object} [options] */
export async function launchSilentContext(chromium, folder, options = {}, voice = {}) {
  const context = await chromium.launchPersistentContext(folder, quiet(options));
  await context.addInitScript(silentVoice, voice);
  return context;
}
