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
// The extension's own files are packed inside it and never leave the computer, so they don't count. An address asked two
// times counts two times. `movedTo` is where websites passed downloads on to: Resource Timing never names those.
export function networkSummary(entries, extensionOrigin, pdfUrl, movedTo = []) {
  const plain = (u) => (URL.canParse(u) ? new URL(u).href.split("#")[0] : u); // the part after # is never sent
  const out = [...entries, ...movedTo].filter((e) => /^https?:/i.test(e) && !e.startsWith(extensionOrigin));
  const isPdf = (e) => !!pdfUrl && plain(e) === plain(pdfUrl);
  const pdf = out.filter(isPdf).length;
  const other = out.filter((e) => !isPdf(e));
  return { total: out.length, pdf, other };
}
