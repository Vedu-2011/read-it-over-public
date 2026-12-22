# Browser check: can the engine run inside a web page? (fh1, Tue Dec 22 2026)

**Answer: yes.** pypdf 7.4.2 + numpy run in Pyodide inside headless Chromium, open the New York 2023 Grade 3 file,
read page 9's content operators, add a marked-content wrapper, and save. The saved file passes `qpdf --check` and
renders pixel-identical to the original on all 29 pages at 150 dpi.

## What I ran
- Page: `engine/browser_check/index.html` loads Pyodide from the jsDelivr CDN, installs numpy (Pyodide build) and
  pypdf (pure-Python wheel from PyPI through micropip), then runs `engine/browser_check/probe.py`.
- Driver: `node engine/browser_check/run.mjs <in.pdf> <out.pdf> <info.json>` (Playwright, headless Chromium). The page,
  probe and PDF are served from memory; only Pyodide/numpy/pypdf come from the network.
- The edit: parse page 9 with `pypdf.generic.ContentStream` (all 282 operators), find the first `BT…ET` block that
  shows text in font `/T3_0` (the fraction digits of question 16), wrap it in `/Formula <</MCID 0>> BDC … EMC`,
  write the whole content stream back with `page.replace_contents`, save with `PdfWriter`.
- Checks on the saved file (on the Mac): `qpdf --check` (qpdf 12.4.4) and `python -m engine.dev.compare_pixels`
  (pypdfium2 5.16.0 / PDFium 161.0.8216.0, which is Chrome's PDF renderer).

## Results (raw numbers from docs/evidence/browser-check-run2.json and -run3.json)
| | run 2 | run 3 |
|---|---|---|
| Pyodide core load | 10.85 s | 8.41 s |
| numpy + micropip + pypdf | 5.93 s | 5.68 s |
| Total (page open → edited file ready) | 22.62 s | 17.95 s |
| Edit itself (parse + wrap + save, in Pyodide) | 0.82 s | 0.98 s |
| Downloaded | 9.76 MB in 10 files | 9.76 MB |

A first run (before the version fix below) took 5.53 s total, so the time depends a lot on the network and the CDN cache.
Biggest downloads: pyodide.asm.wasm 3.44 MB, numpy wheel 2.93 MB, python_stdlib.zip 2.51 MB, pypdf wheel 0.44 MB.

Versions: Pyodide 314.0.8 (Python 3.14.2), numpy 2.4.6, pypdf 7.4.2, Chromium 159.0.8154.6 (Playwright).

- `qpdf --check`: "No syntax or stream encoding errors found" (exit 0), same as the original.
- Pixels: 29 of 29 pages identical at 150 dpi (0 different pixels).
- The new `BDC /Formula <</MCID 0>>` … `EMC` pair is in page 9's stream (checked with pikepdf).
- Catalog keys unchanged (AcroForm, Lang, Metadata, OutputIntents, StructTreeRoot … all kept).

## Problem found and fixed
pypdf's writer saves files as `%PDF-1.3` unless told otherwise. The original is 1.7. Fix: copy
`reader.pdf_header` to the writer. The engine must do this everywhere it saves.

## Not checked yet
- Firefox and Safari (only Chromium was run).
- Files with inline images (`BI … ID … EI`) or broken streams; this file has neither on page 9.
- Memory use in the browser.
- Running the site offline: Pyodide currently comes from a CDN. To promise "your file stays on this computer",
  the site should host Pyodide + wheels itself, and the network tab should show only those files and no PDF upload.
