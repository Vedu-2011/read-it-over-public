// Opens one PDF in the built extension and prints what the page shows and any page errors. Usage: node scripts/debug-one.mjs <pdf>
import { chromium } from "@playwright/test";
import path from "node:path";
import { launchSilentContext } from "../../web/tests/silent-browser.mjs";
const EXT = path.join(import.meta.dirname, "..", "dist");
const context = await launchSilentContext(chromium, "", { channel: "chromium", headless: true, acceptDownloads: true, args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`] });
let [sw] = context.serviceWorkers();
if (!sw) sw = await context.waitForEvent("serviceworker");
const page = await context.newPage();
page.on("console", (m) => console.log("console", m.type(), m.text()));
page.on("pageerror", (e) => console.log("pageerror", e.message));
await page.goto(`chrome-extension://${new URL(sw.url()).host}/fix.html`);
await page.locator("#file").setInputFiles(path.resolve(process.argv[2]));
await page.waitForSelector("#results:not([hidden]), #error:not([hidden])", { timeout: 170_000 });
const info = await page.evaluate(() => ({
  h: document.querySelector("#results-h")?.textContent, err: document.querySelector("#error-msg")?.textContent,
  dl: { hidden: document.querySelector("#download").hidden, disabled: document.querySelector("#download").disabled },
  wait: document.querySelector("#fix-wait").textContent, waitHidden: document.querySelector("#fix-wait").hidden,
  notes: document.querySelector("#left-list").innerText,
}));
console.log(JSON.stringify(info));
const t = Date.now();
const got = await Promise.race([page.waitForEvent("download").then((d) => d.suggestedFilename()), page.locator("#download").click().then(() => new Promise((r) => setTimeout(() => r("no download after 20 s"), 20000)))]);
console.log("download:", got, Date.now() - t, "ms");
await context.close();
