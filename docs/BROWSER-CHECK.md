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

## Whole engine in the browser (fh1, job 020, Tue Dec 22 2026)
**Answer: yes, the whole engine runs.** Not just pypdf now: `engine.reader.read` + `engine.fix.fix` run in Pyodide
in headless Chromium on the New York 2023 Grade 3 file, in rules mode and in model mode. The model weights
(`engine/model/relations.json`, 59 KB) load there.

- Page: `engine/browser_check/engine.html`. Driver: `node engine/browser_check/engine_run.mjs <in.pdf> <out-dir> <info.json>`.
  It copies the run-time package only (16 files, 206 KB: `engine/*.py` + `engine/model/*.json`) into Pyodide's file
  system, then reads and fixes the file once per mode.
- Raw numbers: `docs/evidence/browser-engine-run1.json`, `-run2.json` (both runs below).

| | run 1 | run 2 |
|---|---|---|
| Pyodide core load | 1.35 s | 1.45 s |
| numpy + micropip + pypdf | 0.98 s | 0.78 s |
| Import engine | 0.16 s | 0.16 s |
| Load model weights | 0.002 s | 0.002 s |
| Rules mode: read / fix | 2.95 s / 0.63 s | 2.93 s / 0.62 s |
| Model mode: read / fix | 2.97 s / 0.65 s | 3.01 s / 0.65 s |
| Total, page open → both fixed files ready | 10.22 s | 10.14 s |
| Downloaded (Pyodide + wheels, CDN) | 9.77 MB in 10 files | 9.77 MB |

The Pyodide load is much faster than in job 010's runs because the CDN files were already warm; a cold first visit
took 8–11 s for the core in job 010. On the Mac (CPython 3.12) the same `engine fix` takes about 1.4 s, so Pyodide is
roughly 2.5× slower for the engine itself.

Checks:
- Both browser outputs are **byte-identical** to the Mac's `python -m engine fix` output (`cmp`), in both modes.
- 22 readings, 22 ok, 22 formulas tagged, 0 skipped, in both modes. The spoken words match the Mac's `engine read` for every
  reading (e.g. "one fourth", "two eighths", "two fourths").
- On this file the model and the rules build the same trees, so the two fixed files are the same bytes too.
- Pixels: 29 of 29 pages identical to the original at 150 dpi (`engine.dev.compare_pixels`). `qpdf --check`: no errors.
- The Mac rules-mode report is the same as the step-1 evidence (`docs/evidence/fix-ny2023g3-report.json`), so the reader
  change for model mode did not change the default output.

Still not checked: Firefox and Safari, memory use, a cold-cache phone, and self-hosting Pyodide (it still comes from the CDN).

## Speed on 60 page files (fh1, job 050, Wed Dec 23 2026)
Goal: under 0.6 s a page in the browser, read and fix together. **Met on every file, in processor time.**

`node engine/browser_check/speed_run.mjs out.json files...` reads and fixes each file once, one after the other. Two runs:
the last engine commit (200d3c8) while other jobs kept the Mac busy (load about 50 on 8 cores), and 79c04b6 about 25 minutes
earlier with less going on. Processor seconds come from Chrome itself. Raw numbers: `docs/evidence/browser-speed.json`.
All numbers are seconds a page, read and fix together.

| File | Pages | Readings | Processor, busy Mac | Processor, quieter | Clock, busy Mac | Clock, quieter |
|---|---|---|---|---|---|---|
| New York 2023 grade 3 | 29 | 31 | 0.18 | 0.13 | 0.56 | 0.11 |
| New York 2023 grade 8 | 36 | 36 | 0.20 | 0.18 | 0.35 | 0.28 |
| New York pages | 60 | 65 | 0.16 | 0.14 | 0.23 | 0.18 |
| Utah grade 8 book pages | 60 | 346 | 0.26 | 0.19 | 0.56 | 0.19 |
| Algebra book, about 39 sums a page | 60 | 2,315 | 0.36 | 0.25 | 1.64 | 0.24 |
| Another algebra book, the slowest pages | 60 | 1,171 | 0.49 | 0.34 | 1.19 | 0.34 |

- By the clock, the goal is met on every file when the Mac is fairly quiet. When it is busy, the two algebra books take longer
  than 0.6 s a page (1.6 and 1.2).
- Runs differ. The highest I saw for the slowest file was 0.58 processor seconds a page, beside my own test run, so it is close to
  the goal, not far under it.
- **Same bytes as the desktop:** readings and fixed file are identical on all six files. The first time I compared the algebra
  book, 2 of its 2,315 readings differed. A tie was settled by the order inside a set, and that order is not the same in the
  browser's 32-bit Python. The tie now goes by the marks on the line, and a test watches for that pattern.
- Not timed: a phone, a school laptop, Safari, Firefox.
- 43 of the 60 Utah pages already carry tag marks, so the app leaves them alone and writes no formula into that file.

## Job 060, last check before the engine freeze (Dec 23, engine commit 1e0ab0f)

Four files, 151 pages, read in the headless browser and on the desktop. The readings and the fixed files are identical on all four.

| File | Pages | Readings | Sure | Processor seconds a page (browser, reading) |
|---|---:|---:|---:|---:|
| New York 2023 grade 3 (demo file) | 29 | 31 | 31 | 0.20 |
| Massachusetts 2024 grade 10 | 50 | 119 | 118 | 0.32 |
| Algebra book, 40 pages | 40 | 545 | 336 | 0.35 |
| Mixed worksheets | 32 | 270 | 214 | 0.71 |

The Mac was busy, so the speeds are only a rough guide. This run was for the same answers, not for speed.
