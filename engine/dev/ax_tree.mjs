// Dev only (fh1 job 180): what Chrome for Testing puts in its accessibility tree for a PDF, a saved web copy, or the site's own page.
// That tree is the layer a screen reader reads from. This is NOT a screen reader test: nothing here speaks, and no screen
// reader is turned on. Every browser is one Playwright installs, headless, opened through the site's silent launcher.
//
//   node engine/dev/ax_tree.mjs pdf OUT_DIR a.pdf b.pdf ...     each PDF three times: Chrome as it ships, Chrome with its own
//                                                               switch PdfTags on, and Firefox (firefox or chromium in
//                                                               place of pdf: only that one)
//   node engine/dev/ax_tree.mjs site http://localhost:3125/fix/ OUT_DIR   click the sample, save the web copy, read both trees
//
// Chrome DevTools (CDP) cannot see inside the PDF viewer, so the PDF trees come from Chromium's own chrome://accessibility
// page. The CDP answer is written down too. Needs `npm ci` in web/.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../web");
const { chromium, firefox } = await import(pathToFileURL(path.join(WEB, "node_modules/playwright/index.mjs")).href);
const { launchSilent } = await import(pathToFileURL(path.join(WEB, "tests/silent-browser.mjs")).href);
const [mode, ...rest] = process.argv.slice(2);
const open = (extra = []) => launchSilent(chromium, { channel: "chromium", headless: true, args: ["--force-renderer-accessibility=complete", ...extra] });

/** Chromium's text dump -> [{ depth, role, name, description }], only the PDF's own part, without the per-line boxes. */
export function pdfNodes(dump) {
  const lines = dump.split("\n");
  const from = lines.findIndex((l) => /id#=-?\d+ pdfRoot /.test(l));
  if (from < 0) return [];
  const depth = (l) => l.match(/^\+*/)[0].length;
  const attr = (l, k) => (l.match(new RegExp(` ${k}='(.*?)'(?= [A-Za-z.]+=| [a-z]+ |$)`)) ?? [])[1]?.replaceAll("<newline>", "\n");
  const out = [];
  for (const [i, l] of lines.slice(from).entries()) {
    if (i && depth(l) <= depth(lines[from])) break;
    const role = (l.match(/id#=-?\d+ (\w+)/) ?? [])[1];
    if (!role || role === "inlineTextBox" || / ignored /.test(l)) continue;
    out.push({ depth: (depth(l) - depth(lines[from])) / 2, role, name: attr(l, "name"), description: attr(l, "description") });
  }
  return out;
}

const show = (nodes) => nodes.map((n) => " ".repeat(n.depth) + n.role + (n.name ? ` name=${JSON.stringify(n.name)}` : "") + (n.description ? ` description=${JSON.stringify(n.description)}` : "") + (n.text ? ` text=${JSON.stringify(n.text)}` : "")).join("\n") + "\n";

async function cdpNodes(page) {
  const all = [];
  for (const frame of page.frames()) {
    const cdp = await page.context().newCDPSession(frame).catch(() => null); // a frame in its own process has its own session
    if (cdp) all.push(...(await cdp.send("Accessibility.getFullAXTree")).nodes);
  }
  return all;
}

async function readPdf(browser, file) {
  const context = await browser.newContext(); // its own fresh profile, so one file never sees another
  try {
    const url = pathToFileURL(path.resolve(file)).href;
    const page = await context.newPage();
    await page.goto(url);
    await page.waitForTimeout(2000);
    const cdp = (await cdpNodes(page)).map((n) => n.name?.value ?? "").filter(Boolean);
    const inside = await context.newPage();
    await inside.goto("chrome://accessibility");
    let last = "", dump = "", settled = false;
    for (let i = 0; i < 40 && !settled; i++) { // the PDF's tree is filled in page by page: read until two readings in a row agree
      await inside.waitForTimeout(500);
      await inside.evaluate((url) => {
        const row = [...document.querySelectorAll("#pages .row")].find((r) => { // a long address is cut there and ends in a "…"
          const shown = r.querySelector(".url")?.innerText.trim() ?? "";
          return shown === url || (shown.endsWith("…") && url.startsWith(shown.slice(0, -1)));
        });
        [...(row?.querySelectorAll("button") ?? [])].find((b) => /(show|refresh).*accessibility tree/i.test(b.textContent))?.click();
      }, url);
      await inside.waitForTimeout(1200);
      dump = await inside.evaluate(() => [...document.querySelectorAll("pre")].map((p) => p.innerText).sort((a, b) => b.length - a.length)[0] ?? "");
      settled = pdfNodes(dump).length > 0 && dump === last; // two empty readings that agree are not a reading
      last = dump;
      if (!settled) await inside.reload();
    }
    if (!settled) throw new Error(`${file}: Chromium's tree never held still, so nothing is counted from it`);
    return { version: browser.version(), cdp, nodes: pdfNodes(dump), settled };
  } finally { await context.close(); }
}

/** Firefox shows a PDF as a web page (pdf.js). This reads the roles and words in that page, NOT Firefox's own tree one layer further on. */
async function readFirefox(browser, file) {
  const context = await browser.newContext();
  try {
    const page = await context.newPage();
    await page.goto(pathToFileURL(path.resolve(file)).href);
    await page.locator(".page").first().waitFor();
    const count = await page.locator(".page").count();
    const nodes = [];
    for (let i = 0; i < count; i++) {
      const one = page.locator(".page").nth(i);
      nodes.push({ depth: 0, role: "region", name: `Page ${i + 1}` });
      await one.evaluate((el) => el.scrollIntoView());
      await one.locator(".endOfContent").waitFor({ state: "attached" }); // the text of this page is in
      await page.waitForTimeout(500);
      nodes.push(...(await one.evaluate((el) => {
        const own = (e) => (e.getAttribute("aria-owns") ?? "").split(" ").filter(Boolean).map((id) => document.getElementById(id)?.textContent ?? "").join("");
        const out = [];
        (function walk(e, d) {
          out.push({ depth: d, role: e.getAttribute("role") ?? e.tagName.toLowerCase(), name: e.getAttribute("aria-label") ?? undefined, description: e.getAttribute("aria-description") ?? undefined, text: own(e) || (e.closest(".textLayer") && !e.children.length && e.textContent) || undefined });
          if (e.localName === "math") out.at(-1).mathml = new XMLSerializer().serializeToString(e); // the math itself, whole
          for (const c of e.children) walk(c, d + 1);
        })(el.querySelector(".structTree") ?? el.querySelector(".textLayer"), 1);
        // some picture words sit on the text layer instead
        if (el.querySelector(".structTree")) for (const e of el.querySelectorAll(".textLayer [aria-label]")) out.push({ depth: 1, role: e.getAttribute("role") ?? "span", name: e.getAttribute("aria-label") });
        return out;
      })));
    }
    return { version: browser.version(), nodes };
  } finally { await context.close(); }
}

async function pdfs(outDir, files, browsers = ["chromium", "chromium", "chromium-pdftags", "chromium-pdftags", "firefox"]) {
  fs.mkdirSync(outDir, { recursive: true });
  const kinds = {
    chromium: [() => open(), readPdf],
    "chromium-pdftags": [() => open(["--enable-features=PdfTags"]), readPdf],
    firefox: [() => launchSilent(firefox, { headless: true, firefoxUserPrefs: { "pdfjs.disabled": false, "media.volume_scale": "0.0" } }), readFirefox],
  };
  const left = Object.fromEntries(Object.keys(kinds).map((k) => [k, [...files]]));
  // five browsers for the whole run, each reading one file after another: opening one per file took most of the time
  await Promise.all(browsers.map(async (kind) => {
    let browser = await kinds[kind][0]();
    try {
      for (let file; (file = left[kind].shift()); ) {
        const name = `${path.basename(file, ".pdf")}.${kind}`;
        let r;
        for (let go = 1; !r; go++) { // Chromium with PdfTags can stop answering on a long file: a fresh browser, twice, then say so
          let clock;
          const late = new Promise((_, no) => { clock = setTimeout(() => no(new Error("no answer in 100 seconds")), 100_000); });
          const reading = kinds[kind][1](browser, file);
          reading.catch(() => {});
          try { r = await Promise.race([reading, late]); } catch (e) {
            console.log(`${name}: try ${go}: ${e.message.split("\n")[0]}`);
            if (go === 2) r = { version: browser.version(), nodes: [], error: e.message.split("\n")[0] };
            await browser.close();
            browser = await kinds[kind][0]();
          } finally { clearTimeout(clock); }
        }
        fs.writeFileSync(path.join(outDir, `${name}.txt`), show(r.nodes));
        fs.writeFileSync(path.join(outDir, `${name}.json`), JSON.stringify(r, null, 1));
        console.log(`${name}: ${r.version}, ${r.nodes.length} nodes` + (r.cdp ? `, settled ${r.settled}, CDP saw ${r.cdp.length} named nodes` : ""));
      }
    } finally { await browser.close(); }
  }));
}

/** A web page's tree through CDP, in reading order: role, name, and the depth. */
async function webTree(page) {
  const nodes = await cdpNodes(page);
  const byId = new Map(nodes.map((n) => [n.nodeId, n]));
  const out = [];
  (function walk(n, d) {
    if (!n) return;
    const role = n.role?.value ?? "", name = n.name?.value ?? "";
    const keep = !n.ignored && role !== "InlineTextBox" && (name || /math/i.test(role));
    if (keep) out.push({ depth: d, role, name, description: n.description?.value || undefined });
    for (const c of n.childIds ?? []) walk(byId.get(c), d + (keep ? 1 : 0));
  })(nodes[0], 0);
  return out;
}

async function site(url, outDir) {
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await open();
  try {
    const context = await browser.newContext({ acceptDownloads: true });
    const page = await context.newPage();
    await page.goto(url);
    await page.getByTestId("sample").click();
    await page.getByTestId("headline").filter({ hasText: "I found 5 pieces of math." }).waitFor({ timeout: 90_000 });
    await page.getByTestId("download-web").waitFor({ timeout: 90_000 });
    fs.writeFileSync(path.join(outDir, "site-player.txt"), show(await webTree(page)));
    const [saved] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-web").click()]);
    const copy = path.join(outDir, "web-copy.html");
    await saved.saveAs(copy);
    const again = await context.newPage();
    await again.goto(pathToFileURL(copy).href);
    fs.writeFileSync(path.join(outDir, "web-copy.txt"), show(await webTree(again)));
    console.log(`Chromium ${browser.version()}: site-player.txt, ${saved.suggestedFilename()} -> web-copy.html, web-copy.txt`);
  } finally { await browser.close(); }
}

if (mode === "pdf" && rest.length > 1) await pdfs(rest[0], rest.slice(1));
else if (mode === "firefox" && rest.length > 1) await pdfs(rest[0], rest.slice(1), ["firefox", "firefox", "firefox"]);
else if (mode === "chromium" && rest.length > 1) await pdfs(rest[0], rest.slice(1), ["chromium", "chromium-pdftags", "chromium", "chromium-pdftags"]);
else if (mode === "site" && rest.length === 2) await site(rest[0], rest[1]);
else { console.error("usage: ax_tree.mjs pdf|firefox|chromium OUT_DIR file.pdf ... | site URL OUT_DIR"); process.exitCode = 2; }
process.exit(); // every file is written and every browser closed; a leftover timer would hold this open
