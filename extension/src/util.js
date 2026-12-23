export function looksLikePdfUrl(url) {
  try {
    return /\.pdf$/i.test(new URL(url).pathname);
  } catch {
    return false;
  }
}

export function looksLikePdf(bytes) {
  return new TextDecoder().decode(bytes.slice(0, 1024)).includes("%PDF-");
}

export function baseName(name) {
  return name.replace(/\.pdf$/i, "").replace(/[^\w\- ]+/g, "").trim() || "worksheet";
}

export function fileNameFromUrl(url) {
  try {
    const last = decodeURIComponent(new URL(url).pathname.split("/").pop() || "");
    return last || "worksheet.pdf";
  } catch {
    return "worksheet.pdf";
  }
}

// "Can't tell" first, then page order, then top to bottom, left to right (same order as the website).
export function orderForReview(readings) {
  return [...readings].sort((a, b) => {
    if (a.status !== b.status) return a.status === "cant_tell" ? -1 : 1;
    if (a.page !== b.page) return a.page - b.page;
    if (Math.abs(a.bbox[3] - b.bbox[3]) > 2) return b.bbox[3] - a.bbox[3];
    return a.bbox[0] - b.bbox[0];
  });
}

export function whyText(r) {
  switch (r.why) {
    case "low_confidence": return "I'm not sure how these marks fit together.";
    case "glyph_unused": return "Some marks were left over, so my reading may be missing a piece.";
    case "layout_mismatch": return "My reading doesn't line up with where the marks sit on the page.";
    case "unknown_symbol": return "There's a symbol here I don't know yet.";
    case "picture_only": return "This part is a picture, not text, so I can't read it.";
    default: return (r.problems && r.problems[0]) || "I'm not sure about this one.";
  }
}

// Network check: which requests left this computer (Resource Timing entries from the page and the reader's worker).
// The extension's own files are packed inside it and never leave the computer, so they don't count.
export function networkSummary(entries, extensionOrigin, pdfUrl) {
  const out = [...new Set(entries)].filter((e) => /^https?:/i.test(e) && !e.startsWith(extensionOrigin));
  const pdf = pdfUrl ? out.filter((e) => e === pdfUrl).length : 0;
  const other = out.filter((e) => e !== pdfUrl);
  return { total: out.length, pdf, other };
}

// What the fixed copy still leaves for a person, in plain words (engine report fields, docs/CONTRACTS.md).
// Every line names its pages, so the teacher knows where to look.
export function pagesText(pages) {
  const list = [...new Set(pages)].sort((a, b) => a - b);
  if (list.length === 1) return `page ${list[0]}`;
  return `pages ${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`;
}

// Plain words for the two page-level reasons in engine/fix.py (BROKEN_WHY, FORM_WHY).
function notFixedText(p) {
  const n = p.formulas.length;
  const math = count(n);
  if (/^some drawing commands/i.test(p.why || "")) {
    return `I read ${math} but left the page as it was: some of its drawing commands are broken, and rewriting them could change how it looks.`;
  }
  if (/drawn group|form xobject/i.test(p.why || "")) {
    return `I read ${math} but left ${n === 1 ? "it" : "them"} untagged: ${n === 1 ? "it sits" : "they sit"} in a drawing the page reuses, so a tag could land in the wrong places too.`;
  }
  return `I read ${math} but could not tag ${n === 1 ? "it" : "them"}.`;
}

// Reasons already covered by a page-level line above, so they are not repeated per expression.
const COVERED = new Set(["page_commands_broken", "page_already_tagged", "inside_form_xobject"]);

function pageOf(id) {
  const m = /^p(\d+)-/.exec(id || "");
  return m ? Number(m[1]) : null;
}

function skippedNotes(skipped) {
  const shared = [];
  const unsure = [];
  for (const s of skipped) {
    if (COVERED.has(s.why)) continue;
    const page = pageOf(s.id);
    if (page === null) continue;
    (s.why === "glyph_in_two_formulas" ? shared : unsure).push(page);
  }
  const notes = [];
  if (unsure.length) notes.push(`${cap(pagesText(unsure))}: ${count(unsure.length)} I wasn't sure about and had no answer for, so I left ${unsure.length === 1 ? "it" : "them"} untagged.`);
  if (shared.length) notes.push(`${cap(pagesText(shared))}: ${count(shared.length)} shared marks with an earlier one, so I left ${shared.length === 1 ? "it" : "them"} out.`);
  return notes;
}

function count(n) {
  return n === 1 ? "1 expression" : `${n} expressions`;
}

export function reportNotes(report) {
  const notes = [];
  const pictures = report.pages_picture_only || [];
  if (pictures.length) notes.push(`${cap(pagesText(pictures))}: the page is one picture with no text, so I could not read it.`);
  const notFixed = (report.pages_not_fixed || []).filter((p) => Array.isArray(p.formulas) && p.formulas.length > 0);
  for (const p of notFixed) notes.push(`${cap(pagesText([p.page]))}: ${notFixedText(p)}`);
  const drawings = (report.pages_with_unread_drawings || []).map((p) => p.page);
  if (drawings.length) notes.push(`${cap(pagesText(drawings))}: a table, graph or picture that nothing reads aloud. A person needs to describe it.`);
  const tagged = report.pages_already_tagged || [];
  if (tagged.length) notes.push(`${cap(pagesText(tagged))}: the file already has its own tags here, so I left ${tagged.length === 1 ? "it as it was" : "them as they were"}.`);
  return [...notes, ...skippedNotes(report.formulas_skipped || [])];
}

function cap(s) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}
