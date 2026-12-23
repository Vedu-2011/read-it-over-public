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

// Network check: every resource this page loaded, grouped. Only GET requests are ever made by this page
// (fetch of the PDF, and the extension's own files); nothing is posted anywhere.
export function networkSummary(entries, extensionOrigin, pdfUrl) {
  const own = entries.filter((e) => e.startsWith(extensionOrigin));
  const pdf = pdfUrl ? entries.filter((e) => e === pdfUrl) : [];
  const other = entries.filter((e) => !e.startsWith(extensionOrigin) && e !== pdfUrl && !e.startsWith("blob:") && !e.startsWith("data:"));
  return { own: own.length, pdf: pdf.length, other };
}
