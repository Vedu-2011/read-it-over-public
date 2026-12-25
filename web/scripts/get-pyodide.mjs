// Runs before every build: puts Python for the browser (Pyodide, MPL-2.0) into public/pyodide/, so the site serves it itself
// and the pages ask no other company for anything. The npm package holds the same bytes as Pyodide's own download, and
// package-lock.json pins them. The folder is not checked in.
import { cpSync, mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const web = join(import.meta.dirname, "..");
const from = join(web, "node_modules", "pyodide");
const { version } = JSON.parse(readFileSync(join(from, "package.json"), "utf8"));
const worker = readFileSync(join(web, "public", "engine-worker.js"), "utf8");
const wanted = worker.match(/PYODIDE_VERSION = "([^"]+)"/)?.[1];
if (version !== wanted) throw new Error(`engine-worker.js wants Pyodide ${wanted}, node_modules has ${version}`);

const to = join(web, "public", "pyodide", `v${version}`);
mkdirSync(to, { recursive: true });
for (const f of ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"]) cpSync(join(from, f), join(to, f));
console.log(`Pyodide ${version} is in public/pyodide/`);
