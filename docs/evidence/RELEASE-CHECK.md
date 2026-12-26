# Release check (branch `last-release`, December 25, 2026)

After the new way of writing stacked fractions (FRACTION-TAGS.md). The engine still reads math the same way, so the scores stand. The site, the extension
zip and the New York sample hold the same engine files (commit `913965f`).

One thing the site does by itself now: some PDFs don't say how wide their letters are. The engine counts half an em for each, and then a 3 could be read as
the top of the 5/8 after it. The site hands the engine the real widths of the standard fonts. Where nobody can say which letters stand at a spot, it says
"can't tell" and puts nothing there in the PDF. It also asks where the print can mean two things: a big A and a small a on one page, (1,150) with no
space, a flat 6x2 where x may be a letter, a mark drawn over a letter. I compared 333 pages: 326 read the same as before, and the 7 that changed are all
test pages made to be hard. The Chrome extension does not do any of this yet.

| Check | Result |
|---|---|
| Engine and scoring tests | 2,272 pass, 4 known edge cases are marked xfail |
| Types and lint | pass |
| Unit tests of the site | 200 pass |
| Website build | pass |
| Browser tests of the site | not finished on the last build: 122 passed and 1 failed, then I stopped with 183 of 306 not run. Full run on an earlier build the same evening (`afd15e5`): 305 of 306 passed |
| Browser tests of the extension | 55 pass |

- Between `afd15e5` and the last build, one file of the site changed: `web/public/py/session.py`, the rules for when to ask.
- The 1 on the last build is not explained yet: on a very short window (426 by 240) the page stayed on guess 2 after "Right" was pressed. It passed in
  the full run on `afd15e5`. It has not been run again on the last build.
- The 1 on `afd15e5` is the same scroll test as the day before, on a phone. It passed 12 of 12 when the computer was less busy.
- The count was 2,070 the day before. `bench/test_snap_boxes.py` was left out again: it needs pymupdf, which is not installed here.
- The final test is not part of this check and was not run again.

# Release check (branch `rc`, December 24, 2026)

Engine `2b29e7a`, the locked one. No file in `engine/` differs from that commit, and the site, the extension zip and the New York sample
hold the same engine. One command runs all of it: `bash scripts/refresh-engine.sh check 2b29e7a`.

| Check | Result |
|---|---|
| Engine and scoring tests | 2,070 pass, 4 known edge cases are marked xfail |
| Types and lint | pass |
| Unit tests of the site | 162 pass |
| Website build | pass |
| Browser tests of the site | 243: 240 of 241 passed in the one full run, the other 1 passed when run again; 2 were added after it and pass |
| Browser tests of the extension | 27 pass |

- `bench/test_snap_boxes.py` was left out. It needs pymupdf, which is not installed here.
- The final test is not part of this check. It ran once on this engine and is never repeated (`bench/RUNS.md`, `docs/evidence/frozen/`).
- The site's numbers come from the reports by script (`node web/scripts/evidence-numbers.mjs --check`): no drift.
- The 1 is a scroll test (a test with a cover, on a phone): after a long scroll up the page was not at the top within 5 seconds. The computer was very
  busy then. I changed nothing for it. It passed 2 of 2 on a phone and 4 of 4 on a laptop when I ran it again.
- After the full run I changed what the finish says when the reader can't be downloaded, and one sentence of the page description. Then I ran types,
  lint, all unit tests and these browser tests again: the ready sample, a lost connection, the Fix page and added math. I did not run all of them again.
- The sample's fixed PDF ships ready made. A test in Python and one in the browser each write a fresh one: the same bytes.
- These runs were in Chromium. An earlier build the same day also passed the Fix page's main flow in the engines of Safari and Firefox.
