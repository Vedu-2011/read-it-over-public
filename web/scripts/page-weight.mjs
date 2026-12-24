// How heavy each page is, and how many words each screen shows. Cold cache, no scrolling, then one scroll to the end.
// usage: node scripts/page-weight.mjs <site url> [out.json]
import { chromium } from "playwright";
import fs from "node:fs";
import { launchSilent } from "../tests/silent-browser.mjs";

const [base, out] = process.argv.slice(2);
if (!base) { console.error("usage: node scripts/page-weight.mjs <site url> [out.json]"); process.exit(1); }
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] }); // a real graphics chip, like a visitor's
const kb = (n) => Math.round(n / 1024);
const report = {};

await Promise.all(["/", "/how/", "/fix/"].map(async (p) => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const cdp = await page.context().newCDPSession(page);
  const types = {};
  const sizes = {};
  await cdp.send("Network.enable");
  cdp.on("Network.responseReceived", (e) => { types[e.requestId] = e.type; });
  cdp.on("Network.loadingFinished", (e) => { const t = types[e.requestId] ?? "Other"; (sizes[t] ??= [0, 0])[0] += 1; sizes[t][1] += e.encodedDataLength; });
  await page.goto(new URL(p, base).href, { waitUntil: "load" });
  await page.waitForTimeout(4000);
  const first = Object.values(sizes).reduce((s, [, b]) => s + b, 0);
  const tall = await page.evaluate(() => document.documentElement.scrollHeight);
  for (let y = 0; y < tall; y += 700) { await page.mouse.wheel(0, 700); await page.waitForTimeout(60); }
  await page.waitForTimeout(1500);
  const words = await page.evaluate(() => {
    const seen = (root) => {
      const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      let text = "";
      while (w.nextNode()) {
        const el = w.currentNode.parentElement;
        const shut = el.closest("details:not([open])");
        if (shut && !el.closest("summary")) continue;
        if (el.closest(".sr-only, script, style, kbd") || getComputedStyle(el).display === "none" || !el.getClientRects().length) continue;
        text += ` ${w.currentNode.data}`;
      }
      return text.split(/\s+/).filter((x) => /[\p{L}\p{N}]/u.test(x)).length;
    };
    const parts = [["header", document.querySelector("header.site-head")], ...[...document.querySelectorAll("main > *")].map((el, i) => [`${i + 1} ${el.id || el.className || el.tagName}`, el]), ["footer", document.querySelector("footer")]];
    return Object.fromEntries(parts.filter(([, el]) => el).map(([k, el]) => [k, seen(el)]));
  });
  const all = Object.values(sizes).reduce((s, [, b]) => s + b, 0);
  report[p] = { firstLoadKB: kb(first), afterScrollKB: kb(all), heightInScreens: +(tall / 900).toFixed(1), byType: Object.fromEntries(Object.entries(sizes).map(([t, [n, b]]) => [t, `${n} files, ${kb(b)} KB`])), words };
  await page.close();
}));
await browser.close();
console.log(JSON.stringify(report, null, 1));
if (out) fs.writeFileSync(out, JSON.stringify(report, null, 1));
