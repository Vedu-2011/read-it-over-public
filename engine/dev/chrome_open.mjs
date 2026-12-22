import { chromium } from '~/Hackathons/other/node_modules/playwright/index.mjs';
const files = process.argv.slice(2);
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--headless=new'] });
const out = { chrome: browser.version(), files: [] };
for (const f of files) {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  page.on('crash', () => errors.push('crash'));
  let status = null, contentType = null, viewer = null;
  try {
    const resp = await page.goto('file://' + f, { waitUntil: 'load', timeout: 30000 });
    status = resp ? resp.status() : null;
    contentType = resp ? resp.headers()['content-type'] : null;
    await page.waitForTimeout(3000);
    viewer = await page.evaluate(() => {
      const e = document.querySelector('embed');
      return e ? { tag: 'embed', type: e.type } : { tag: null, body: document.body ? document.body.innerHTML.slice(0, 200) : null };
    });
    await page.screenshot({ path: f + '.chrome.png' });
  } catch (e) { errors.push(String(e)); }
  out.files.push({ file: f, status, contentType, viewer, errors });
  await page.close();
}
await browser.close();
console.log(JSON.stringify(out, null, 2));
