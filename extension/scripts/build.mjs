// Builds the unpacked extension into extension/dist. Everything the extension runs is copied in here, so it loads
// no code from the internet (Chrome's Manifest V3 rule): Pyodide, pypdf, pdf.js and the Read It Over engine.
// The engine files come from web/public/engine, which `cd web && npm run sync-engine` copies from branch `next`.
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import { join } from "node:path";
import { png } from "./icon.mjs";

const root = join(import.meta.dirname, "..");
const web = join(root, "..", "web");
const dist = join(root, "dist");
const nm = join(root, "node_modules");

rmSync(dist, { recursive: true, force: true });
cpSync(join(root, "src"), dist, { recursive: true });

const PYODIDE_FILES = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"];
mkdirSync(join(dist, "vendor", "pyodide"), { recursive: true });
for (const f of PYODIDE_FILES) cpSync(join(nm, "pyodide", f), join(dist, "vendor", "pyodide", f));

mkdirSync(join(dist, "vendor", "pdfjs"), { recursive: true });
for (const f of ["pdf.min.mjs", "pdf.worker.min.mjs"]) cpSync(join(nm, "pdfjs-dist", "build", f), join(dist, "vendor", "pdfjs", f));

mkdirSync(join(dist, "fonts"), { recursive: true });
// one file for every weight, as on the site (its headlines are 650, between the fixed weights)
cpSync(join(nm, "@fontsource-variable", "lexend", "files", "lexend-latin-wght-normal.woff2"), join(dist, "fonts", "lexend.woff2"));

// Only the two wheels the worker loads (web/public/py also holds the site's own session.py, which the extension never runs).
export const WHEELS = ["pypdf-7.4.2-py3-none-any.whl", "numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl"];
mkdirSync(join(dist, "py"), { recursive: true });
for (const f of WHEELS) cpSync(join(web, "public", "py", f), join(dist, "py", f));
cpSync(join(web, "public", "engine"), join(dist, "engine"), { recursive: true });
const manifest = JSON.parse(readFileSync(join(dist, "engine", "manifest.json"), "utf8"));
for (const f of manifest.files) if (!existsSync(join(dist, "engine", f))) throw new Error("missing engine file " + f);

// The website's own silent voice, first on the fix page: it only acts when a robot drives the browser (tests, recordings),
// because even a headless browser speaks through the computer's real speakers.
const silent = stripTypeScriptTypes(readFileSync(join(web, "lib", "silent-voice.ts"), "utf8")).replace(/^export /gm, "");
writeFileSync(join(dist, "silent-voice.js"), `${silent}\nif (navigator.webdriver === true && !window.__spoken) silentVoice();\n`);

// The site's own words and logic, used as they are so the extension says exactly what the website says: what a bad file
// is called, the reading order of a page ("The file said" / "It says now"), the web copy and the
// "Can't tell" reasons. Read from web/ at build time (types stripped), never edited here.
export const SITE_FILES = {
  "reading.js": "components/player/reading.ts",
  "script.js": "components/player/script.ts",
  "webcopy.js": "lib/webcopy.ts",
  "mathtext.js": "lib/mathtext.ts",
  "mathml.js": "lib/mathml.ts",
  "readings.js": "lib/readings.ts",
  "report.js": "components/player/report.ts",
  "copy.js": "components/player/copy.ts",
  "add.js": "components/player/add.ts", // report.js counts math added by hand; the extension has none
};
mkdirSync(join(dist, "site"), { recursive: true });
for (const [out, from] of Object.entries(SITE_FILES)) {
  const code = stripTypeScriptTypes(readFileSync(join(web, from), "utf8"))
    .replace(/from "(?:@\/lib\/|\.\/)([\w-]+)"/g, (_, name) => `from "./${name}.js"`);
  for (const [, name] of code.matchAll(/from "\.\/([\w-]+)\.js"/g)) {
    if (!(`${name}.js` in SITE_FILES)) throw new Error(`${from} imports ${name}, which the extension does not bundle`);
  }
  writeFileSync(join(dist, "site", out), code);
}

// The website's sample page, so "Try New York's 2023 Grade 3 test page" works with no PDF at hand.
mkdirSync(join(dist, "samples"), { recursive: true });
cpSync(join(web, "public", "samples", "ny2023-grade3-page9.pdf"), join(dist, "samples", "ny2023-grade3-page9.pdf"));

// Icons: the site's mark, four white bars of sound on a cobalt tile, drawn here so no image tool is needed.
mkdirSync(join(dist, "icons"), { recursive: true });
for (const s of [16, 48, 128]) writeFileSync(join(dist, "icons", `${s}.png`), png(s));

console.log(`built extension/dist with engine ${manifest.ref} @ ${manifest.sha}`);
