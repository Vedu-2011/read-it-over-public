// Headless browser check: serves index.html + probe.py + the input PDF from memory,
// runs the Pyodide probe in Chromium, saves the edited PDF and the network byte counts.
// usage: node run.mjs <input.pdf> <out.pdf> <info.json>
import { chromium } from '~/Hackathons/other/node_modules/playwright/index.mjs';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const [input, outPdf, outInfo] = process.argv.slice(2);
const files = {
  '/index.html': ['text/html', readFileSync(join(here, 'index.html'))],
  '/probe.py': ['text/plain', readFileSync(join(here, 'probe.py'))],
  '/input.pdf': ['application/pdf', readFileSync(input)],
};
const browser = await chromium.launch();
const page = await browser.newPage();
const transfers = [];
page.on('requestfinished', async (req) => {
  try {
    const sizes = await req.sizes();
    transfers.push({ url: req.url(), bytes: sizes.responseBodySize + sizes.responseHeadersSize });
  } catch { /* ignore */ }
});
await page.route('http://probe.local/**', (route) => {
  const path = new URL(route.request().url()).pathname;
  const f = files[path];
  if (!f) return route.fulfill({ status: 404, body: 'nope' });
  return route.fulfill({ status: 200, contentType: f[0], body: f[1] });
});
await page.goto('http://probe.local/index.html');
await page.waitForFunction(() => window.result !== null, null, { timeout: 180000 });
const info = await page.evaluate(() => window.result);
if (!info.error) {
  const b64 = await page.evaluate(() => window.fixedB64);
  writeFileSync(outPdf, Buffer.from(b64, 'base64'));
}
const remote = transfers.filter((t) => !t.url.startsWith('http://probe.local'));
info.network_files = remote.length;
info.network_mb = +(remote.reduce((a, t) => a + t.bytes, 0) / 1e6).toFixed(2);
info.network_detail = remote.map((t) => [t.url.replace(/^https:\/\/[^/]+/, ''), t.bytes]);
info.chromium = browser.version();
writeFileSync(outInfo, JSON.stringify(info, null, 2));
console.log(JSON.stringify(info, null, 2));
await browser.close();
