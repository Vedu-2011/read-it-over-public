// Chrome's accessibility tree for each PDF, read from Chromium's own PDF viewer (PDFium) through the browser's
// built-in chrome://accessibility page ("Show accessibility tree"). That dump includes the PDF's own child tree, which
// the DevTools protocol call Accessibility.getFullAXTree does not reach (an earlier job found it returns 0 children).
// This is what Chrome hands to assistive tech. It is NOT a screen reader test.
// usage: node outside_readers/chrome_ax.mjs out.json a.pdf [b.pdf ...]
// Browser: Playwright's own Chromium (never the real Chrome app), opened only through the site's shared silent
// launcher (no sound). SITE_WEB / SITE_NODE_MODULES can point at other copies.
import fs from "node:fs";
import path from "node:path";

const WEB = process.env.SITE_WEB || path.join(process.env.HOME, "Hackathons/work/forgehacks--paintfix/web");
const NODE_MODULES = process.env.SITE_NODE_MODULES ||
  path.join(process.env.HOME, "Hackathons/work/forgehacks--site/web/node_modules");
const { chromium } = await import(path.join(NODE_MODULES, "playwright/index.mjs"));
const { launchSilent } = await import(path.join(WEB, "tests/silent-browser.mjs"));
const [outFile, ...files] = process.argv.slice(2);
const SETTLE_MS = 4000;
const MAX_TRIES = 12;

const unq = (s) => s.replace(/<newline>/g, "\n");

/** The dump is one node per line: '+' signs for depth, then id, role, then attributes. Keep the page regions and
 *  every staticText name in order (its inlineTextBox children repeat the same words, so they are skipped). */
function parse(dump) {
  const pages = [];
  let current = null;
  let title = null;
  for (const line of dump.split("\n")) {
    const m = line.match(/^(\+*)id#?=\S+ (\S+)/);
    if (!m) continue;
    const role = m[2];
    const name = line.match(/ name='(.*?)'(?= [A-Za-z]+=| *$)/)?.[1];
    if (role === "pdfRoot" || role === "rootWebArea") title ??= name ?? null;
    if (role === "region" && name && /^Page \d+$/.test(name)) {
      current = { page: Number(name.slice(5)), text: [], roles: [] };
      pages.push(current);
      continue;
    }
    if (!current) continue;
    if (role === "staticText" && name !== undefined) current.text.push(unq(name));
    else if (!["inlineTextBox", "staticText", "genericContainer"].includes(role)) current.roles.push(role);
    if (name !== undefined && role !== "staticText" && role !== "inlineTextBox") current.text.push(`[${role}] ${unq(name)}`);
  }
  return { pages, title };
}

async function dumpFor(ctx, url) {
  const a = await ctx.newPage();
  try {
    await a.goto("chrome://accessibility");
    await a.waitForTimeout(1200);
    let last = "";
    for (let tries = 0; tries < MAX_TRIES; tries++) {
      // Find this file's row on the page list and press its "Show accessibility tree" button.
      const ok = await a.evaluate((u) => {
        for (const row of document.querySelectorAll("#pages > *, .row, div")) {
          if (!row.textContent.includes(u)) continue;
          const btn = [...row.querySelectorAll("button")].find(b => /Show accessibility tree/.test(b.textContent));
          if (btn && row.querySelectorAll("button").length <= 3) { btn.click(); return true; }
        }
        return false;
      }, url);
      await a.waitForTimeout(SETTLE_MS);
      const pre = await a.evaluate((u) => {
        let best = "";
        for (const p of document.querySelectorAll("pre")) if (p.innerText.length > best.length) best = p.innerText;
        return best;
      }, url);
      if (ok && pre.length > 1000 && pre === last) return pre;   // the same twice: the tree has settled
      last = pre;
      await a.reload();
      await a.waitForTimeout(1200);
    }
    return last;
  } finally { await a.close(); }
}

const browser = await launchSilent(chromium, { channel: "chromium", headless: true,
  args: ["--force-renderer-accessibility=complete"] });
const result = { reader: `Chromium ${browser.version()} PDF viewer, accessibility tree from chrome://accessibility`,
  files: {} };
for (const file of files) {
  const entry = { pages: [], error: null };
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  try {
    const url = "file://" + path.resolve(file);
    await page.goto(url, { waitUntil: "load", timeout: 60000 });
    await page.waitForTimeout(SETTLE_MS);
    const dump = await dumpFor(ctx, url);
    const parsed = parse(dump);
    entry.pages = parsed.pages;
    entry.title = parsed.title;
    entry.dump_chars = dump.length;
    if (!parsed.pages.length) entry.error = "no page regions in the accessibility tree";
  } catch (e) { entry.error = String(e).slice(0, 300); }
  await ctx.close();
  result.files[path.basename(file)] = entry;
}
await browser.close();
fs.writeFileSync(outFile, JSON.stringify(result));
console.log(`${result.reader}: ${files.length} files -> ${outFile}`);
