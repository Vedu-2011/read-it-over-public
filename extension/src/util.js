// Small helpers shared by the popup and the fix page.
export function looksLikePdfUrl(url) {
  try {
    return /\.pdf$/i.test(new URL(url).pathname);
  } catch {
    return false;
  }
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

// Network check: which requests left this computer (Resource Timing entries from the page and the reader's worker).
// The extension's own files are packed inside it and never leave the computer, so they don't count.
export function networkSummary(entries, extensionOrigin, pdfUrl) {
  const out = [...new Set(entries)].filter((e) => /^https?:/i.test(e) && !e.startsWith(extensionOrigin));
  const pdf = pdfUrl ? out.filter((e) => e === pdfUrl).length : 0;
  const other = out.filter((e) => e !== pdfUrl);
  return { total: out.length, pdf, other };
}
