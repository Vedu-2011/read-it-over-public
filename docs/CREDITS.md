# Credits and rights

Every picture, PDF, font and data file in this repository, where it came from, its license, and whether it may be shared here. There are no sound files: the site speaks with the browser's own voice.

**The MIT license in [LICENSE](../LICENSE) covers the code and the files I made from nothing.** It does not cover the test pages and worksheet crops below; those stay under their owners' terms, listed row by row. If you copy this repository, keep this file.

License pages read on 2026-12-23:

| Source | Terms page | What it allows, in plain words |
|---|---|---|
| New York State Education Department (NYSED) | [nysed.gov/terms-of-use](https://www.nysed.gov/terms-of-use) | Copy, use and share NYSED material for free for personal, private and educational use. No selling it and no commercial use without written permission. Credit NYSED and the page it came from. It does not cover material NYSED credits to someone else. |
| Massachusetts (mass.gov, linked from DESE) | [mass.gov permissions](https://www.mass.gov/policy-statement/permissions-to-reproduce-content-or-images) | Copy and share for free, but only **unaltered**. A crop with boxes drawn on it is altered, so no Massachusetts picture is shared here. |
| Creative Commons BY 3.0 | [legalcode](https://creativecommons.org/licenses/by/3.0/legalcode) | Share and change, with credit, a link to the license, and a note of what changed. |
| Creative Commons BY 4.0 | [legalcode](https://creativecommons.org/licenses/by/4.0/legalcode) | Same as above. |
| Creative Commons BY-NC-ND 3.0 (AMSI worksheets) | [legalcode](https://creativecommons.org/licenses/by-nc-nd/3.0/legalcode) | Share only whole and unchanged, not for money. Crops with boxes are changed copies, so the two AMSI crops were taken out of this repository and its history. |
| NASA | [NASA images and media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) | Generally not under copyright in the US (17 U.S.C. 105). Credit NASA; never suggest NASA endorses this. |
| U.S. Census Bureau | [citation guide](https://www.census.gov/about/policies/citation.html) | US government work (17 U.S.C. 105). Credit "U.S. Census Bureau". |
| SIL Open Font License 1.1 (Lexend) | [OFL.txt in the Lexend repo](https://github.com/googlefonts/lexend/blob/main/OFL.txt) | Use, change and share the font, keeping its copyright notice and license. Changed versions may not use the reserved name "RevReading Lexend". |

Credit line for every New York picture and PDF below, in the form NYSED asks for: *From the New York State Education Department. Grade 3–8 Mathematics Tests, 2023 Released Questions. Internet. Available from https://www.nysedregents.org/ei/ei-math.html; accessed 22 December 2026.*

## Pictures and PDFs

| File(s) | What it is | Source | License | Changed? | OK to share here? |
|---|---|---|---|---|---|
| `web/public/samples/ny2023-grade3-page9.pdf` | One page of the 2023 Grade 3 test | NYSED | NYSED terms | Cut to one page | Yes, educational, free |
| `web/public/samples/baked/ny2023-grade3-page9.json` | Words the engine wrote for that page | Made by this code from the NYSED page | NYSED terms for the page text | — | Yes |
| `web/public/q16/*.png`, `page.webp`, `page9.webp`, `bars.webp` | Question 16 of that page and its single marks, cut by `web/scripts/q16-sprites.py` | NYSED | NYSED terms | Cropped; `blank.png` has marks painted out | Yes, educational, free |
| `web/public/reel/ny2023g5-p10-e4.png`, `ny2023g5-p21-e3.png`, `ny2023g6-p10-e1.png`, `ny2023g8-p9-e4.png`, `ny2023g8-p11-e2.png`, `ny2023g8-p12-e2.png`, `ny2023g8-p33-e1.png` | Single expressions from the 2023 Grade 5, 6 and 8 tests, cut by `web/scripts/reel-crops.py` (the site draws them from `web/lib/reel-shapes.json`; these PNGs are kept as the record) | NYSED | NYSED terms | Cropped | Yes, educational, free |
| `web/public/how/letters-line.png`, `q20-window.png` | Parts of 2023 Grade 8 page 12, cut by `web/scripts/how-story.py` | NYSED | NYSED terms | Cropped | Yes, educational, free |
| `web/public/hero/part-*.png`, `web/public/hero/part-*.webp` | Clay renders of the fraction 4/4 and "?" made in the site's 3D scene | Mine; letter shapes from Lexend | MIT for the render; Lexend outlines OFL 1.1 | — | Yes |
| `web/public/depth/ask.webp`, `two.webp`, `four.webp`, `five.webp` | Clay renders of single marks traced from the New York pages above (`web/scripts/depth-stills.mjs`) | Mine, outlines traced from NYSED pages | NYSED terms for the outlines | Traced and rendered in 3D | Yes, educational, free |
| `docs/evidence/fix-ny2023g3-chrome-fixed.png` | Screenshot of the fixed New York page open in Chrome | Mine, shows a NYSED page | NYSED terms for the page | — | Yes, educational, free |
| `docs/evidence/paint/*.jpg` | Screenshots of this site (Question 16 scenes) | Mine, shows a NYSED question | NYSED terms for the question | — | Yes, educational, free |
| `web/tests/fixtures/*.pdf` | Test PDFs made by `web/tests/fixtures/make.py`: made-up pages plus the same New York sample page (`cover`, `mixed`, `password`, `protected` hold it) | Mine + NYSED | MIT + NYSED terms | Locked, mixed, renamed | Yes, educational, free |
| `docs/evidence/worksheets/worst-01.png`, `worst-02.png`, `worst-03.png` | Crops of Utah Middle School Math Project, Grade 8 Chapter 7 workbook ([source](https://www.uen.org/emedia/resources/MSM/8Ch7Student_Workbook.pdf)), © 2013 Utah State Office of Education | Utah State Office of Education | CC BY 3.0 | Cropped, boxes drawn | Yes, with this credit |
| `docs/evidence/worksheets/worst-04.png` | Crop of Tyler Wallace, *Beginning and Intermediate Algebra* ([source](http://www.wallace.ccfaculty.org/book/Beginning_and_Intermediate_Algebra.pdf)) | Tyler Wallace | CC BY 3.0 | Cropped, boxes drawn | Yes, with this credit |
| `docs/evidence/worksheets/worst-05.png` | Crop of Statistics in Schools activity em-7 ([source](https://www2.census.gov/programs-surveys/sis/resources/em-7_student.pdf)) | U.S. Census Bureau | Public domain (US government work) | Cropped, boxes drawn | Yes |
| `docs/evidence/worksheets/worst-07.png`, `worst-09.png` | Crops of NASA Space Math grades 3–5, problems 4 p.50 and 5 p.23 ([4p50](https://science.gsfc.nasa.gov/attic/spacemath.gsfc.nasa.gov/Grade35/4Page50.pdf), [5p23](https://science.gsfc.nasa.gov/attic/spacemath.gsfc.nasa.gov/Grade35/5Page23.pdf)) | NASA | Public domain (US government work) | Cropped, boxes drawn | Yes, credit NASA, no endorsement |
| `docs/evidence/worksheets/worst-08.png` | Crop of *Open Resources for Community College Algebra*, edition 2 part 1. Original source material, products with readable and accessible math content, and other information freely available at pcc.edu/orcca. | Portland Community College | CC BY 4.0 | Cropped, boxes drawn | Yes, with this credit |
| `web/app/favicon.ico` | The default Next.js "N" icon from create-next-app | Vercel (Next.js, MIT) | MIT; the logo is Vercel's mark | — | Allowed, but it should be swapped for my own icon |

**Taken out of this repository and its whole history** (the public copy was built without them in every commit): `docs/evidence/worksheets/worst-06.png` and `worst-10.png` (AMSI, CC BY-NC-ND), `web/public/reel/ma2021g8-p6-e1.png`, `web/public/reel/cant-tell.png` and `web/public/depth/x.webp` (Massachusetts, no changed copies). The worksheet report now prints "No picture" for no-changes-allowed sources (`bench/worksheets_cases.py`).

## Font

| File | What it is | License |
|---|---|---|
| `web/components/three/glyphs.json` | Outlines of a few Lexend letters and digits, taken from the font by `web/scripts/glyph-paths.py` for the 3D scene | SIL OFL 1.1. Copyright 2018 The Lexend Project Authors. Notice and full license: [`web/components/three/LEXEND-OFL.txt`](../web/components/three/LEXEND-OFL.txt) |
| (no file) Lexend on the site | Loaded by `next/font/google` when the site is built | SIL OFL 1.1 |

## Code from others that is checked in

| File | License |
|---|---|
| `web/public/pdf.worker.min.mjs` | pdf.js, Apache-2.0, © Mozilla Foundation (header kept in the file) |
| `web/public/py/pypdf-7.4.2-py3-none-any.whl` | pypdf, BSD-3-Clause (license file inside the wheel) |
| `web/public/py/numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl` | NumPy, BSD-3-Clause and the bundled licenses it lists (0BSD, MIT, Zlib, CC0-1.0); license files inside the wheel |
| `web/public/engine/*.py` | Copies of `engine/` made by `npm run sync-engine` (mine, MIT) |
| Pyodide: the site loads it from cdn.jsdelivr.net (`web/public/engine-worker.js`); the extension copies it into `extension/dist` at build time. Not checked in. | MPL-2.0 |

## Data files

| File(s) | What it is | Rights |
|---|---|---|
| `data/SOURCES.csv`, `data/worksheets.csv`, `data/worksheets-files.csv` | Links, sizes, checksums and license notes for the test and worksheet PDFs. The PDFs themselves are not in git: `data/fetch.py` downloads them from the owners. | Mine (MIT). Facts and links only. |
| `bench/*.jsonl`, `bench/*.json` | Where each expression sits on a page and how it should be read aloud, written by AI labelers and checked by code | Mine (MIT). Short spoken readings, not page copies. |
| `engine/model/finder.json`, `engine/model/relations.json` and the copies `web/public/engine/model/*.json` | Weights of the two small models I trained (on Massachusetts 2021–2023 pages and made-up pages); numbers only, no page content | Mine (MIT) |
| `web/lib/*.json` (`reel.json`, `reel-shapes.json`, `q16-shapes.json`, `q16-marks.json`, `how-shapes.json`) | Outlines traced from test marks and their spoken words. `reel-shapes.json` and `reel.json` still hold two Massachusetts entries (`ma2021g8-p6-e1`, `cant-tell`); the home reel no longer shows the first; the home page's "how it works" steps still draw the second. | NYSED terms for New York outlines. The Massachusetts outlines are an open item (see below). |
| `web/data/*.json` | Numbers and words the site shows; one expert's note paraphrased by role, with no name | Mine (MIT) |
| `docs/evidence/*.json`, `docs/evidence/*/*.json`, `docs/evidence/*.jsonl`, `docs/evidence/*.txt`, `docs/a11y/*.txt` | Outputs of my own test runs | Mine (MIT) |

## Still open (needs a person or a website build)

1. **Home page "can't tell" example** (`web/components/home/HowSteps.tsx`, line 74) draws a π expression traced from the Massachusetts 2021 Grade 8 reference sheet (`cant-tell` in `web/lib/reel-shapes.json`). Swap it for a New York case and retrace it with `web/scripts/trace-marks.py`, then check the home page in a browser. The only New York 2023 "can't tell" case the engine finds is Grade 4 page 11 (`ny2023g4-p11-e1`, a "three sixths" product), so the page copy about π changes too.
2. **Favicon**: replace the Next.js default with my own icon.
3. After 1 is done, delete the two Massachusetts entries from `web/lib/reel.json` and `web/lib/reel-shapes.json` and add them to the left-out list.
