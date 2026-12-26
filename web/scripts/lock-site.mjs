// Runs after `next build`: writes the protective headers into the built site, as out/vercel.json (Vercel) and out/_headers (Netlify
// previews). The script rule names every inline script the build wrote by its fingerprint, so the browser runs those and no others.
// It also takes out what Python leaves behind when tests run next to the engine files: those hold this computer's folder names.
// One rule for every address: it also covers the worker that runs Python, so even that code can only talk to this site.
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const LONGEST = 12_000; // Vercel takes 32,768 letters per header, but a long header slows every answer

/** Every inline script in the pages, as the fingerprints a browser compares. */
export function fingerprints(pages) {
  const found = new Set();
  for (const [name, html] of pages) {
    const tags = html.replace(/<script\b([^>]*)>([\s\S]*?)<\/script>/g, (_, attrs, code) => {
      if (!/\ssrc=/.test(attrs) && code) found.add(`'sha256-${createHash("sha256").update(code).digest("base64")}'`);
      return "";
    });
    const handler = tags.match(/<[^>]*\son[a-z]+\s*=/i);
    if (handler) throw new Error(`${name} has code inside a tag, which the script rule would block: ${handler[0].slice(0, 80)}`);
  }
  return [...found].sort();
}

export function policy(hashes) {
  return [
    "default-src 'self'",
    `script-src ${["'self'", "'wasm-unsafe-eval'", ...hashes].join(" ")}`, // wasm: Python runs as WebAssembly
    "style-src 'self' 'unsafe-inline'", // React and pdf.js set styles on elements
    "img-src 'self' data: blob:",
    "font-src 'self' data: blob:", // pdf.js loads the letters stored in a PDF
    "connect-src 'self'",
    "worker-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

/** What every answer of the site carries. The page asks for no camera, microphone, place or payment, so those are off. */
export function headers(hashes) {
  return {
    "Content-Security-Policy": policy(hashes),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=(), bluetooth=(), hid=(), midi=(), display-capture=()",
    "Cross-Origin-Opener-Policy": "same-origin",
  };
}

const KEEP = { source: "/pyodide/(.*)", splat: "/pyodide/*", key: "Cache-Control", value: "public, max-age=31536000, immutable" }; // its address holds its version

export function lock(out) {
  for (const f of readdirSync(out, { recursive: true }).map(String).filter((f) => path.basename(f) === "__pycache__")) rmSync(path.join(out, f), { recursive: true });
  const pages = readdirSync(out, { recursive: true }).map(String).filter((f) => f.endsWith(".html"));
  if (!pages.includes("index.html")) throw new Error(`no built pages in ${out}`);
  const hashes = fingerprints(pages.map((f) => [f, readFileSync(path.join(out, f), "utf8")]));
  if (!hashes.length) throw new Error("found no inline scripts: Next.js always writes some, so this check is broken");
  const all = headers(hashes);
  if (all["Content-Security-Policy"].length > LONGEST) throw new Error(`the script rule is ${all["Content-Security-Policy"].length} letters long`);
  const list = Object.entries(all).map(([key, value]) => ({ key, value }));
  const vercel = { headers: [{ source: "/(.*)", headers: list }, { source: KEEP.source, headers: [{ key: KEEP.key, value: KEEP.value }] }] };
  writeFileSync(path.join(out, "vercel.json"), JSON.stringify(vercel, null, 2) + "\n");
  writeFileSync(path.join(out, "_headers"), `/*\n${list.map((h) => `  ${h.key}: ${h.value}\n`).join("")}\n${KEEP.splat}\n  ${KEEP.key}: ${KEEP.value}\n`);
  return { pages: pages.length, hashes: hashes.length, letters: all["Content-Security-Policy"].length };
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const out = path.resolve(import.meta.dirname, "..", "out");
  if (!existsSync(out)) throw new Error("run next build first");
  const r = lock(out);
  console.log(`locked ${r.pages} pages: ${r.hashes} inline scripts allowed, script rule ${r.letters} letters`);
}
