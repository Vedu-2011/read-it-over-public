// Packs extension/dist into one zip a judge can download, unzip and pick in chrome://extensions → Load unpacked.
// Same dist in → same bytes out: files in sorted order, one fixed date, no extra fields, the same compression level.
// Usage: npm run zip   (builds first) → release/read-it-over-extension.zip, with everything inside one folder.
import { readdirSync, readFileSync, mkdirSync, writeFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { crc32, deflateRawSync } from "node:zlib";
import { createHash } from "node:crypto";

const root = join(import.meta.dirname, "..");
const dist = process.argv[2] || join(root, "dist");
const out = process.argv[3] || join(root, "release", "read-it-over-extension.zip");
export const FOLDER = "read-it-over/"; // the one folder the zip unpacks into

const DOS_TIME = 0; // 00:00:00
const DOS_DATE = (0 << 9) | (1 << 5) | 1; // 1980-01-01, the earliest date a zip can hold

function walk(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = join(dir, e.name);
    if (e.name.startsWith(".")) return []; // .DS_Store and friends never go in
    return e.isDirectory() ? walk(p) : [p];
  });
}

const files = walk(dist).map((p) => ({ path: p, name: FOLDER + relative(dist, p).split(sep).join("/") }))
  .sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));

const locals = [];
const centrals = [];
let offset = 0;
for (const f of files) {
  const data = readFileSync(f.path);
  const packed = deflateRawSync(data, { level: 9, memLevel: 9 });
  const stored = packed.length >= data.length; // already-packed files are kept as they are
  const body = stored ? data : packed;
  const name = Buffer.from(f.name, "utf8");
  const crc = crc32(data);
  const head = Buffer.alloc(30);
  head.writeUInt32LE(0x04034b50, 0);
  head.writeUInt16LE(20, 4); // version needed
  head.writeUInt16LE(0x0800, 6); // names are UTF-8
  head.writeUInt16LE(stored ? 0 : 8, 8);
  head.writeUInt16LE(DOS_TIME, 10);
  head.writeUInt16LE(DOS_DATE, 12);
  head.writeUInt32LE(crc, 14);
  head.writeUInt32LE(body.length, 18);
  head.writeUInt32LE(data.length, 22);
  head.writeUInt16LE(name.length, 26);
  head.writeUInt16LE(0, 28);
  locals.push(head, name, body);

  const cen = Buffer.alloc(46);
  cen.writeUInt32LE(0x02014b50, 0);
  cen.writeUInt16LE((3 << 8) | 20, 4); // made by: Unix, so the file modes below are read
  cen.writeUInt16LE(20, 6);
  cen.writeUInt16LE(0x0800, 8);
  cen.writeUInt16LE(stored ? 0 : 8, 10);
  cen.writeUInt16LE(DOS_TIME, 12);
  cen.writeUInt16LE(DOS_DATE, 14);
  cen.writeUInt32LE(crc, 16);
  cen.writeUInt32LE(body.length, 20);
  cen.writeUInt32LE(data.length, 24);
  cen.writeUInt16LE(name.length, 28);
  cen.writeUInt32LE(((0o100644) << 16) >>> 0, 38); // a plain readable file, whatever the mode on this computer
  cen.writeUInt32LE(offset, 42);
  centrals.push(cen, name);
  offset += head.length + name.length + body.length;
}
const cd = Buffer.concat(centrals);
const end = Buffer.alloc(22);
end.writeUInt32LE(0x06054b50, 0);
end.writeUInt16LE(files.length, 8);
end.writeUInt16LE(files.length, 10);
end.writeUInt32LE(cd.length, 12);
end.writeUInt32LE(offset, 16);
const zip = Buffer.concat([...locals, cd, end]);
mkdirSync(join(out, ".."), { recursive: true });
writeFileSync(out, zip);
const mb = (n) => (n / 1024 / 1024).toFixed(1) + " MB";
const raw = files.reduce((s, f) => s + statSync(f.path).size, 0);
console.log(`${relative(process.cwd(), out)}: ${files.length} files, ${mb(raw)} unpacked → ${mb(zip.length)}, sha256 ${createHash("sha256").update(zip).digest("hex").slice(0, 16)}`);
