// Times whole files in the browser: read + fix in Pyodide inside headless Chromium, one after another.
// usage: node speed_run.mjs <out.json> <file.pdf> [more.pdf ...]
import { chromium } from './playwright.mjs';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const engineDir = resolve(here, '..');
const [out, ...inputs] = process.argv.slice(2);
if (!out || !inputs.length) {
  console.error('usage: node speed_run.mjs <out.json> <file.pdf> [more.pdf ...]');
  process.exit(2);
}
const engineFiles = [
  ...readdirSync(engineDir).filter((f) => f.endsWith('.py')).map((f) => `engine/${f}`),
  ...readdirSync(join(engineDir, 'model')).filter((f) => f.endsWith('.json')).map((f) => `engine/model/${f}`),
  'engine/browser_check/speed_probe.py',
];
const files = { '/speed.html': ['text/html', readFileSync(join(here, 'speed.html'))],
  '/engine_files.json': ['application/json', JSON.stringify(engineFiles)] };
for (const f of engineFiles) files[`/src/${f}`] = ['text/plain', readFileSync(resolve(engineDir, '..', f))];
for (const f of inputs) files[`/pdf/${basename(f)}`] = ['application/pdf', readFileSync(f)];

const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(600000);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Performance.enable');
  // processor seconds of the page's process: what the work itself takes, even when other programs keep the computer busy
  const cpu = async () => (await cdp.send('Performance.getMetrics')).metrics.find((m) => m.name === 'ProcessTime').value;
  await page.route('http://probe.local/**', (route) => {
    const f = files[decodeURIComponent(new URL(route.request().url()).pathname)];
    return f ? route.fulfill({ status: 200, contentType: f[0], body: f[1] }) : route.fulfill({ status: 404, body: 'nope' });
  });
  await page.goto('http://probe.local/speed.html');
  const info = { ...(await page.evaluate(() => window.ready)), chromium: browser.version(), files: {} };
  for (const f of inputs) {
    const before = await cpu();
    const got = await page.evaluate((n) => window.probe(n), basename(f));
    const spent = await cpu() - before;
    info.files[basename(f)] = { ...got, cpu_seconds: +spent.toFixed(2), cpu_per_page: +(spent / got.pages).toFixed(3) };
    console.log(basename(f), JSON.stringify(info.files[basename(f)]));
    writeFileSync(out, JSON.stringify(info, null, 1));
  }
} finally {
  await browser.close();
}
