// Serves the static export in out/ the way the live site does, for the Playwright tests: the same files, and the same headers
// (read from out/vercel.json, which `npm run build` writes). Usage: node scripts/serve-out.mjs [port]
import http from "node:http";
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..", "out");
const port = Number(process.argv[2] || 3120);
const types = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".pdf": "application/pdf", ".whl": "application/zip", ".zip": "application/zip", ".py": "text/plain; charset=utf-8",
  ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8",
  ".wasm": "application/wasm", ".xml": "application/xml",
};
const PRIVATE = new Set(["vercel.json", "_headers"]); // settings for the host, which it never serves

// read again for every answer, so a new build needs no new server
function headersFor(pathname) {
  const { headers } = JSON.parse(fs.readFileSync(path.join(root, "vercel.json"), "utf8"));
  const out = {};
  for (const rule of headers) if (new RegExp(`^${rule.source}$`).test(pathname)) for (const h of rule.headers) out[h.key] = h.value;
  return out;
}

http
  .createServer((req, res) => {
    let pathname, wanted;
    try {
      pathname = new URL(req.url || "/", "http://localhost").pathname;
      wanted = decodeURIComponent(pathname);
    } catch {
      return res.writeHead(400).end();
    }
    const headers = headersFor(pathname);
    let file = path.join(root, wanted);
    if (wanted.includes("\0") || (file !== root && !file.startsWith(root + path.sep))) return res.writeHead(403, headers).end();
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    if (!fs.existsSync(file) || PRIVATE.has(path.relative(root, file))) {
      res.writeHead(404, { ...headers, "content-type": types[".html"] });
      return fs.createReadStream(path.join(root, "404.html")).pipe(res);
    }
    res.writeHead(200, { ...headers, "content-type": types[path.extname(file)] || "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  })
  .listen(port, "127.0.0.1", () => console.log(`serving ${root} on http://localhost:${port}`));
