// Makes the two pictures that stand for the site: app/favicon.ico (the logo, 16 to 64 px) and public/share.png (what a shared
// link shows, 1200x630, in the look of gallery card 1). Usage: node web/scripts/site-pictures.mjs
// Needs submission/fonts/Lexend.ttf, a Google font that the public copy of this repo leaves out.
import { chromium } from "playwright";
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { png } from "../../extension/scripts/icon.mjs";
import { HAVE_WORDS, MEASURED } from "../lib/count.ts";
import { launchSilent } from "../tests/silent-browser.mjs";

const web = path.resolve(import.meta.dirname, "..");

const pictures = [16, 32, 48, 64].map((size) => ({ size, data: png(size) }));
const head = Buffer.alloc(6 + 16 * pictures.length);
head.writeUInt16LE(1, 2);
head.writeUInt16LE(pictures.length, 4);
let at = head.length;
pictures.forEach(({ size, data }, i) => {
  const o = 6 + 16 * i;
  head[o] = head[o + 1] = size;
  head.writeUInt16LE(1, o + 4);
  head.writeUInt16LE(32, o + 6);
  head.writeUInt32LE(data.length, o + 8);
  head.writeUInt32LE(at, o + 12);
  at += data.length;
});
writeFileSync(path.join(web, "app/favicon.ico"), Buffer.concat([head, ...pictures.map((p) => p.data)]));

const SEALED = 3; // saved for my final test, not looked at: only outlined
const font = readFileSync(path.join(web, "../submission/fonts/Lexend.ttf")).toString("base64");
const dots = Array.from({ length: MEASURED }, (_, i) => `<i class="${i < HAVE_WORDS ? "on" : i >= MEASURED - SEALED ? "out" : ""}"></i>`).join("");
const html = `<!doctype html><meta charset="utf-8"><style>
@font-face { font-family: Lexend; src: url(data:font/ttf;base64,${font}); font-weight: 100 900; }
* { margin: 0; box-sizing: border-box; }
body { width: 1200px; height: 630px; padding: 38px 84px 0; color: #1d1a2b; font-family: Lexend; font-variant-numeric: tabular-nums; -webkit-font-smoothing: antialiased; background: radial-gradient(120% 90% at 85% 5%, #ffb285 0, #ffc7a3 38%, #ffe0cb 100%); }
.big { font-size: 216px; font-weight: 650; letter-spacing: -0.06em; line-height: 1; margin-left: -4px; white-space: nowrap; }
.big b { font-weight: 650; color: #2743f0; } .big span { font-size: 138px; letter-spacing: -0.05em; }
.line { margin-top: 10px; font-size: 46px; font-weight: 600; letter-spacing: -0.035em; line-height: 1.16; }
.dots { margin-top: 26px; display: grid; grid-template-columns: repeat(37, 1fr); gap: 9px; }
.dots i { aspect-ratio: 1; border-radius: 50%; background: #fff8; } .dots .on { background: #2743f0; } .dots .out { background: none; box-shadow: inset 0 0 0 3px #fff; }
.name { margin-top: 30px; display: flex; align-items: center; gap: 16px; font-size: 38px; font-weight: 500; letter-spacing: -0.03em; white-space: nowrap; }
.name b { font-weight: 650; } .name img { width: 56px; height: 56px; }
.note { margin-top: 18px; font-size: 22px; font-weight: 500; letter-spacing: -0.01em; }
</style><p class="big"><b>${HAVE_WORDS}</b><span> of ${MEASURED}</span></p>
<p class="line">state math test PDFs have even one piece of math in spoken words.</p><div class="dots">${dots}</div>
<p class="name"><img alt="" src="data:image/png;base64,${png(112).toString("base64")}"><span><b>Read It Over</b> writes in what it can, for blind students.</span></p><p class="note">My count, 22 states and DC. Outlined: 3 I haven't checked.</p>`;
const browser = await launchSilent(chromium);
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.setContent(html);
await page.evaluate(() => document.fonts.ready);
await page.screenshot({ path: path.join(web, "public/share.png") });
await browser.close();
console.log("wrote app/favicon.ico and public/share.png");
