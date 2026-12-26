import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { fingerprints, lock } from "../../scripts/lock-site.mjs";

const page = (html: string) => {
  const out = mkdtempSync(path.join(tmpdir(), "lock-"));
  writeFileSync(path.join(out, "index.html"), html);
  return out;
};

describe("the headers written after a build", () => {
  it("name each inline script once, by the fingerprint a browser computes", () => {
    // echo -n 'alert(1)' | openssl dgst -sha256 -binary | base64
    const alert1 = "'sha256-bhHHL3z2vDgxUt0W3dWQOrprscmda2Y5pLsLg4GF+pI='";
    expect(fingerprints([["a", "<script>alert(1)</script><script src=/x.js></script>"], ["b", '<script id="x">alert(1)</script>']])).toEqual([alert1]);
  });
  it("are the same for Vercel and Netlify, on every address", () => {
    const out = page("<script>alert(1)</script>");
    lock(out);
    const all = JSON.parse(readFileSync(path.join(out, "vercel.json"), "utf8")).headers[0];
    expect(all.source).toBe("/(.*)");
    const netlify = readFileSync(path.join(out, "_headers"), "utf8");
    for (const h of all.headers) expect(netlify).toContain(`  ${h.key}: ${h.value}\n`);
  });
  it("leave out what Python wrote next to the engine, which holds this computer's folder names", () => {
    const out = page("<script>alert(1)</script>");
    mkdirSync(path.join(out, "engine", "__pycache__"), { recursive: true });
    writeFileSync(path.join(out, "engine", "__pycache__", "fix.cpython-312.pyc"), "/home/pyodide/fix.py");
    writeFileSync(path.join(out, "engine", "fix.py"), "x = 1");
    lock(out);
    expect(existsSync(path.join(out, "engine", "__pycache__"))).toBe(false);
    expect(existsSync(path.join(out, "engine", "fix.py"))).toBe(true);
    // file names stand in a zip as plain letters
    expect(readFileSync("public/downloads/read-it-over-extension.zip").includes("__pycache__")).toBe(false);
  });
  it("stop the build when a page holds code the rule would block, or no pages were built", () => {
    expect(() => lock(page('<script>1</script><p onclick="x()">'))).toThrow(/code inside a tag/);
    expect(() => lock(page("<p>no scripts</p>"))).toThrow(/no inline scripts/);
    expect(() => lock(mkdtempSync(path.join(tmpdir(), "lock-")))).toThrow(/no built pages/);
  });
});
