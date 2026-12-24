// The left column on short laptop screens with a real long file: where it lands, playing, paused. Silent.
// Usage: BASE_URL=... node tests/real/laptop.mjs OUT_DIR file.pdf 1280x720 1366x768
import { chromium } from "@playwright/test";
import path from "node:path";
import { launchSilent } from "../silent-browser.mjs";

const [out, file, ...sizes] = process.argv.slice(2);
const browser = await launchSilent(chromium);
await Promise.all(
  sizes.map(async (size) => {
    const [width, height] = size.split("x").map(Number);
    const page = await (await browser.newContext({ viewport: { width, height } })).newPage();
    const shot = (name) => page.screenshot({ path: path.join(out, `${name}-${size}.jpg`), type: "jpeg", quality: 82 });
    /** How many marks of the map can be seen whole, and how far the column runs past the bottom of the screen. */
    const look = () =>
      page.evaluate(() => {
        const box = document.querySelector('[data-testid="map"] .pl-map-marks').getBoundingClientRect();
        const marks = [...document.querySelectorAll('[data-testid="map"] button')].map((b) => b.getBoundingClientRect());
        const seen = marks.filter((m) => m.height && m.top >= box.top - 1 && m.bottom <= Math.min(box.bottom, innerHeight) + 1).length;
        return `${seen} of ${marks.length} marks whole, column ends ${Math.round(innerHeight - document.querySelector(".pl-side").getBoundingClientRect().bottom)} px above the bottom`;
      });
    await page.goto(`${process.env.BASE_URL || "http://localhost:3122"}/fix/`);
    await page.getByTestId("file-input").setInputFiles(file);
    await page.waitForFunction(() => /^Read \d+ of/.test(document.querySelector('[data-testid="page-counter"]')?.textContent || ""), null, { timeout: 120_000 });
    await page.waitForTimeout(2500);
    await shot("landed");
    console.log(size, "landed:", await look());
    await page.getByTestId("play").click();
    await page.waitForTimeout(2500);
    await shot("playing");
    await page.getByTestId("play").click();
    await page.waitForTimeout(600);
    await shot("paused");
    console.log(size, "paused:", await look());
  }),
);
await browser.close();
