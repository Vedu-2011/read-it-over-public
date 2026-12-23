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

export function reportNotes(report) {
  const notes = [];
  const pictures = report.pages_picture_only || [];
  if (pictures.length) notes.push(`${cap(pagesText(pictures))}: the page is one picture with no text, so I could not read it.`);
  const notFixed = report.pages_not_fixed || [];
  for (const p of notFixed) notes.push(`${cap(pagesText([p.page]))}: I read the math but could not tag it. ${p.why || ""}`.trim());
  const drawings = (report.pages_with_unread_drawings || []).map((p) => p.page);
  if (drawings.length) notes.push(`${cap(pagesText(drawings))}: a table, graph or picture that nothing reads aloud. A person needs to describe it.`);
  const tagged = report.pages_already_tagged || [];
  if (tagged.length) notes.push(`${cap(pagesText(tagged))}: the file already has its own tags here, so I left ${tagged.length === 1 ? "it" : "them"} as they were.`);
  return notes;
}

function cap(s) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}
