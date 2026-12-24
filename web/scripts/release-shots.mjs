// Stills of every page at every size, one per screenful, and a list of anything that runs past the window side.
// usage: node scripts/release-shots.mjs <site url> <outdir> [sizes, like 375x812,1440x900] [paths, like /,/fix/]
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [base, out, sizes = "375x812,390x844,768x1024,1440x900,1920x1080", paths = "/,/?first=a,/fix/,/how/"] = process.argv.slice(2);
if (!out) { console.error("usage: node scripts/release-shots.mjs <site url> <outdir> [sizes] [paths]"); process.exit(1); }
fs.mkdirSync(out, { recursive: true });
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const notes = [];

async function shoot(size, p) {
  const [width, height] = size.split("x").map(Number);
  const page = await browser.newPage({ viewport: { width, height } });
  const name = `${size}-${p.replace(/[^a-z=]/g, "") || "home"}`;
  page.on("pageerror", (e) => notes.push(`${name}: ${e}`));
  page.on("console", (m) => { if (m.type() === "error") notes.push(`${name}: ${m.text()}`); });
  page.on("response", (r) => { if (r.status() >= 400) notes.push(`${name}: ${r.status()} ${r.url()}`); });
  await page.goto(new URL(p, base).href, { waitUntil: "load" });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: path.join(out, `${name}-00.png`) });
  if (p !== "/?first=a") {
    const tall = await page.evaluate(() => document.documentElement.scrollHeight);
    const n = Math.min(60, Math.ceil(tall / height) + 1);
    for (let i = 1; i < n; i++) {
      await page.mouse.wheel(0, height);
      await page.waitForTimeout(900);
      await page.screenshot({ path: path.join(out, `${name}-${String(i).padStart(2, "0")}.png`) });
    }
  }
  // cut by the window side = part of it inside, part outside. The row of examples on Home slides sideways on purpose.
  const wide = await page.evaluate(() => {
    const vw = document.documentElement.clientWidth;
    const past = document.documentElement.scrollWidth > vw + 1 ? [`the page scrolls sideways (${document.documentElement.scrollWidth} > ${vw})`] : [];
    for (const el of document.querySelectorAll("h1,h2,h3,p,a,button,li,summary")) {
      const r = el.getBoundingClientRect();
      const cut = (r.right > vw + 1 && r.left < vw) || (r.left < -1 && r.right > 0);
      if (r.width > 2 && r.height > 2 && cut && getComputedStyle(el).visibility !== "hidden" && !el.closest("[aria-hidden=true],.rl"))
        past.push(`${el.tagName} "${(el.textContent || "").trim().slice(0, 40)}" ${Math.round(r.left)}..${Math.round(r.right)}`);
    }
    return past;
  });
  for (const w of wide) notes.push(`${name}: ${w}`);
  await page.close();
}

// two pages at a time: this Mac is shared
const jobs = sizes.split(",").flatMap((s) => paths.split(",").map((p) => [s, p]));
await Promise.all([0, 1].map(async () => { for (let j = jobs.shift(); j; j = jobs.shift()) await shoot(...j); }));
await browser.close();
console.log(notes.length ? notes.join("\n") : "nothing runs past the side, no errors");
