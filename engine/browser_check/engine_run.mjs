// Headless check of the WHOLE engine in Pyodide: serves engine.html, the engine package (with
// engine/model/relations.json) and the input PDF from memory, runs read + fix in rules and model
// mode inside Chromium, and saves both fixed PDFs plus timings and network byte counts.
// usage: node engine_run.mjs <input.pdf> <out-dir> <info.json>
import { chromium } from '~/Hackathons/other/node_modules/playwright/index.mjs';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const engineDir = resolve(here, '..');
const repo = resolve(engineDir, '..');
const [input, outDir, outInfo] = process.argv.slice(2);
if (!input || !outDir || !outInfo) {
  console.error('usage: node engine_run.mjs <input.pdf> <out-dir> <info.json>');
  process.exit(2);
}

// Only the run-time package: engine/*.py and engine/model/*.json (no dev/ or browser_check/).
const engineFiles = [
  ...readdirSync(engineDir).filter((f) => f.endsWith('.py')).map((f) => `engine/${f}`),
  ...readdirSync(join(engineDir, 'model')).filter((f) => f.endsWith('.json')).map((f) => `engine/model/${f}`),
];
const files = {
  '/engine.html': ['text/html', readFileSync(join(here, 'engine.html'))],
  '/engine_files.json': ['application/json', JSON.stringify(engineFiles)],
  '/input.pdf': ['application/pdf', readFileSync(input)],
};
for (const f of engineFiles) files[`/src/${f}`] = ['text/plain', readFileSync(join(repo, f))];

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
  const f = files[new URL(route.request().url()).pathname];
  if (!f) return route.fulfill({ status: 404, body: 'nope' });
  return route.fulfill({ status: 200, contentType: f[0], body: f[1] });
});
await page.goto('http://probe.local/engine.html');
await page.waitForFunction(() => window.result !== null, null, { timeout: 300000 });
const info = await page.evaluate(() => window.result);
if (!info.error) {
  for (const mode of ['rules', 'model']) {
    const b64 = await page.evaluate((m) => window[`${m}B64`], mode);
    writeFileSync(join(outDir, `browser-${mode}.fixed.pdf`), Buffer.from(b64, 'base64'));
  }
}
const remote = transfers.filter((t) => !t.url.startsWith('http://probe.local'));
info.engine_files = engineFiles.length;
info.engine_bytes = engineFiles.reduce((a, f) => a + files[`/src/${f}`][1].length, 0);
info.network_files = remote.length;
info.network_mb = +(remote.reduce((a, t) => a + t.bytes, 0) / 1e6).toFixed(2);
info.chromium = browser.version();
writeFileSync(outInfo, JSON.stringify(info, null, 2));
console.log(JSON.stringify({ ...info, modes: Object.fromEntries(Object.entries(info.modes || {}).map(([k, v]) => [k, { ...v, speech: `${v.speech.length} items` }])) }, null, 2));
await browser.close();
