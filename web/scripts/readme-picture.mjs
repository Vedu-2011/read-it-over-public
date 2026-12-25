// Makes docs/evidence/readme-question16.jpg: Question 16 on the home page after "Show the fix".
// Usage: node scripts/readme-picture.mjs <site url>
import { chromium } from "playwright";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const browser = await launchSilent(chromium, {}, { pace: "calm" });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1.5 });
await page.goto(process.argv[2]);
await page.getByTestId("show-fix").click();
await page.waitForTimeout(1800);
await page.mouse.move(0, 0);
await page.getByTestId("question").screenshot({ path: path.resolve(import.meta.dirname, "../../docs/evidence/readme-question16.jpg"), type: "jpeg", quality: 88 });
await browser.close();
