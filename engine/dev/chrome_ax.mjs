import { chromium } from '~/Hackathons/other/node_modules/playwright/index.mjs';
const [file, pageNo, outFile] = [process.argv[2], process.argv[3] || '9', process.argv[4]];
const browser = await chromium.launch({ channel: 'chrome', headless: true,
  args: ['--headless=new', '--force-renderer-accessibility=complete'] });
const page = await browser.newPage();
await page.goto('file://' + file + '#page=' + pageNo);
await page.waitForTimeout(8000);
const out = { chrome: browser.version(), frames: [] };
for (const f of page.frames()) {
  const entry = { url: f.url().replace(/^file:\/\/.*\//, 'file://…/').slice(0, 90) };
  try {
    const cdp = await page.context().newCDPSession(f);
    await cdp.send('Accessibility.enable');
    const { nodes } = await cdp.send('Accessibility.getFullAXTree');
    entry.nodes = nodes.length;
    entry.named = nodes.filter(n => n.name && n.name.value && !(n.ignored)).map(n => [n.role && n.role.value, n.name.value.slice(0, 120)]);
  } catch (e) { entry.error = String(e).slice(0, 200); }
  out.frames.push(entry);
}
const fs = await import('fs');
if (outFile) fs.writeFileSync(outFile, JSON.stringify(out, null, 1));
console.log(JSON.stringify(out.frames.map(f => ({ url: f.url, nodes: f.nodes, error: f.error, n: f.named && f.named.length, sample: f.named && f.named.filter(x => /fraction|four|over|Which|^A$/.test(x[1])).slice(0, 30) })), null, 1));
await browser.close();
