// pdf.js (Mozilla's PDF reader, the one inside Firefox) reads each PDF: page text in its own order, and the
// structure tree with the text under every tag. Nothing of ours is used to read the file.
// usage: node outside_readers/pdfjs_read.mjs out.json a.pdf [b.pdf ...]
// pdf.js comes from the site's node_modules (already on this Mac); PDFJS_DIR can point somewhere else.
import fs from "node:fs";
import path from "node:path";

const DIR = process.env.PDFJS_DIR ||
  path.join(process.env.HOME, "Hackathons/work/forgehacks--site/web/node_modules/pdfjs-dist");
const pdfjs = await import(path.join(DIR, "legacy/build/pdf.mjs"));
const [outFile, ...files] = process.argv.slice(2);

function textOf(items) {
  // Returns the page's text in pdf.js order, and the text under every marked-content id.
  const stream = [];
  const byId = {};
  const boxId = {};
  const open = [];
  for (const it of items) {
    if (it.type === "beginMarkedContentProps" || it.type === "beginMarkedContent") {
      open.push(it.id || null);
      continue;
    }
    if (it.type === "endMarkedContent") { open.pop(); continue; }
    if (typeof it.str !== "string") continue;
    stream.push(it.str);
    const id = [...open].reverse().find(Boolean);
    if (id) byId[id] = (byId[id] || "") + it.str;
    if (id && it.str.trim() && it.transform) {
      // pdf.js gives each piece of text a baseline point, a width and a height (PDF units, y up); keep every piece.
      const [, , c, d, x, y] = it.transform;
      const h = it.height || Math.hypot(c, d) || 1;
      (boxId[id] ||= []).push([x, y - 0.2 * h, x + (it.width || 0), y + 0.8 * h]);
    }
  }
  return { stream, byId, boxId };
}

function walk(node, byId, out, depth = 0, boxId = {}) {
  // Depth-first, in the order pdf.js gives the children. A tag with Alt is one unit; text under it is kept beside.
  if (!node || depth > 200) return;
  if (node.type === "content") {
    out.push({ kind: "text", text: byId[node.id] || "", id: node.id, boxes: boxId[node.id] || [] });
    return;
  }
  if (node.type === "object" || node.type === "annotation") return;
  const kids = node.children || [];
  if (node.alt !== undefined && node.alt !== null) {
    const inner = [];
    for (const k of kids) walk(k, byId, inner, depth + 1, boxId);
    out.push({ kind: "alt", role: node.role, alt: node.alt, inner: inner.map(u => u.text || u.alt || "").join(""),
      boxes: inner.flatMap(u => u.boxes || []) });
    return;
  }
  for (const k of kids) walk(k, byId, out, depth + 1, boxId);
}

const result = { reader: `pdf.js ${pdfjs.version}`, files: {} };
for (const file of files) {
  const entry = { pages: [], meta: null, error: null };
  try {
    const data = new Uint8Array(fs.readFileSync(file));
    const doc = await pdfjs.getDocument({ data, verbosity: 0, isEvalSupported: false,
      standardFontDataUrl: path.join(DIR, "standard_fonts") + "/", cMapUrl: path.join(DIR, "cmaps") + "/",
      cMapPacked: true }).promise;
    const meta = await doc.getMetadata().catch(() => null);
    const outline = await doc.getOutline().catch(() => null);
    const labels = await doc.getPageLabels().catch(() => null);
    const fields = await doc.getFieldObjects().catch(() => null);
    const markInfo = await doc.getMarkInfo().catch(() => null);
    const flat = (o) => (o || []).map(x => [x.title, flat(x.items)]);
    entry.meta = { numPages: doc.numPages, title: meta?.info?.Title ?? null, lang: meta?.info?.Language ?? null,
      outline: flat(outline), labels, fields: fields ? Object.keys(fields).sort() : [], markInfo };
    for (let i = 1; i <= doc.numPages; i++) {
      const page = await doc.getPage(i);
      const tc = await page.getTextContent({ includeMarkedContent: true });
      const { stream, byId, boxId } = textOf(tc.items);
      const tree = await page.getStructTree().catch(e => ({ error: String(e) }));
      const seq = [];
      if (tree && !tree.error) walk(tree, byId, seq, 0, boxId);
      const links = (await page.getAnnotations()).filter(a => a.subtype === "Link")
        .map(a => a.url || a.unsafeUrl || (a.dest ? JSON.stringify(a.dest) : null));
      entry.pages.push({ page: i, stream, seq, tagged: !!(tree && !tree.error && seq.length), links });
      page.cleanup();
    }
    await doc.loadingTask?.destroy?.();
  } catch (e) { entry.error = String(e).slice(0, 300); }
  result.files[path.basename(file)] = entry;
}
fs.writeFileSync(outFile, JSON.stringify(result));
console.log(`pdf.js ${pdfjs.version}: ${files.length} files -> ${outFile}`);
