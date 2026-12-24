// Copies the engine's run-time Python files from the `next` branch (fh1 owns engine/) into public/engine/,
// plus the trained weights in engine/model/*.json (finder.py and relations.py read them at run time, with numpy),
// so the browser can load them into Pyodide. Never edit public/engine/ by hand: rerun this script.
// usage: node scripts/sync-engine.mjs [git ref, default origin/next]
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync, rmSync } from "node:fs";
import { join } from "node:path";

const ref = process.argv[2] || "origin/next";
const git = (...args) => execFileSync("git", args, { encoding: "utf8", maxBuffer: 1 << 26 });
const sha = git("rev-parse", "--short", ref).trim();
const files = git("ls-tree", "-r", "--full-tree", "--name-only", ref, "engine/")
  .split("\n")
  .map((p) => p.replace(/^engine\//, ""))
  .filter((f) => (!f.includes("/") && f.endsWith(".py") && f !== "__main__.py") || /^model\/[^/]+\.json$/.test(f));
if (!files.includes("model/finder.json")) throw new Error(`engine/model/finder.json is missing on ${ref}`);
const out = join(import.meta.dirname, "..", "public", "engine");
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
mkdirSync(join(out, "model"), { recursive: true });
for (const f of files) writeFileSync(join(out, f), git("show", `${ref}:engine/${f}`));
writeFileSync(join(out, "manifest.json"), JSON.stringify({ ref, sha, files }, null, 2) + "\n");
console.log(`copied ${files.length} engine files from ${ref} @ ${sha}`);
