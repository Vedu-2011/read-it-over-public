// Saves the order a screen reader's rotor would list on each page (headings, landmarks, links, buttons, math), from Chromium's accessibility tree.
// usage: node scripts/rotor.mjs <url of the site> [outdir, ../docs/a11y]
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { launchSilent } from "../tests/silent-browser.mjs";

const [base, out = "../docs/a11y"] = process.argv.slice(2);
if (!base) { console.error("usage: node scripts/rotor.mjs <url> [outdir]"); process.exit(1); }
const KEEP = new Set(["heading", "link", "button", "MathMLMath", "math", "region", "banner", "main", "navigation", "contentinfo", "form", "search", "complementary", "textbox", "checkbox", "radio", "slider", "status"]);
const browser = await launchSilent(chromium, { args: [] });
await Promise.all([["home", "/"], ["fix", "/fix/"], ["how", "/how/"]].map(async ([name, p]) => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(new URL(p, base).href, { waitUntil: "load" });
  await page.waitForTimeout(2500);
  const cdp = await page.context().newCDPSession(page);
  const { nodes } = await cdp.send("Accessibility.getFullAXTree");
  const byId = new Map(nodes.map((n) => [n.nodeId, n]));
  const lines = [];
  (function walk(n) {
    const role = n.role?.value;
    const level = n.properties?.find((q) => q.name === "level")?.value.value;
    if (!n.ignored && KEEP.has(role)) lines.push(`${role}${role === "heading" ? ` ${level}` : ""}: ${n.name?.value ?? ""}`);
    n.childIds?.forEach((c) => byId.has(c) && walk(byId.get(c)));
  })(nodes[0]);
  fs.writeFileSync(path.join(out, `rotor-${name}.txt`), lines.join("\n") + "\n");
  console.log(name, lines.length);
}));
await browser.close();
