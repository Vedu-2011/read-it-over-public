import { chromium } from "playwright";
import { launchSilent } from "../tests/silent-browser.mjs";
const [url, out, w="1440", h="900", wait="3500", extra=""] = process.argv.slice(2);
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: +w, height: +h } });
const errs=[]; page.on("pageerror", e=>errs.push(String(e))); page.on("console", m=>{ if(m.type()==="error") errs.push(m.text()); });
await page.goto(url, { waitUntil: "load" });
await page.waitForTimeout(+wait);
if (extra) { await page.evaluate(extra); await page.waitForTimeout(1500); }
await page.screenshot({ path: out });
console.log(JSON.stringify(errs.slice(0,5)));
await browser.close();
