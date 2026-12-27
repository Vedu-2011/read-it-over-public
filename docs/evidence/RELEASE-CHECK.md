# Release check (branch `last-release`, December 26, 2026)

After the new way of writing stacked fractions (FRACTION-TAGS.md). The engine still reads math the same way, so the scores stand. The site, the extension
zip and the New York sample hold the same engine files (commit `913965f`).

The site asks about more than the engine does. Some PDFs don't say how wide their letters are. The engine counts half an em for each, and then a 3 could
be read as the top of the 5/8 after it. The site hands the engine the real widths of the standard fonts. Where nobody can say which letters stand at a
spot, it says "can't tell" and puts nothing there in the PDF. It also asks where the print can mean two things:

- a question number, a letter or a card's number that may be part of the math ("2:4 + 6 = 10", "Station 1 - 3x + 5 = 20", "1.2 x + 5 = 9")
- what the question is worth, or the answer's letter, right after the math ("5 x 6 (1)", "5 + 6 = 11 T")
- a note, a score, an answer or the next problem printed right beside the math ("3x = 15 (-5)", "2(3 + 4) 14", "√16 √25")
- a ratio with an empty place at its end ("2:3 = 8:___")
- two facts on one line, or a line with the next step right under it, which looks like a fraction
- a big A and a small a on one page, (1,150) with no space, a flat 6x2 where x may be a letter, a mark drawn over a letter

I compared 333 pages with what the engine alone says: 314 read the same. Of the 19 that changed, 9 are test pages I made to be hard. Ten are real
worksheet pages. "n = 33.", "23 – x = 14" and three lines with a mixed number set with a wide gap are now questions, and so is "(CC BY-NC 4.0)", a license
note at the foot of five pages, which is not math. The Chrome extension does not do any of this yet.

| Check | Result |
|---|---|
| Engine and scoring tests | 2,826 pass, 4 known edge cases are marked xfail |
| Types and lint | pass |
| Unit tests of the site | 200 pass |
| Website build | pass |
| Browser tests of the site | all 315 pass, in one full run on the build just before the last change, which only makes the site ask about more lines |
| Browser tests of the extension | 55 pass on December 25. Nothing in the extension changed since |

- The test that was not explained on December 25 is explained now. On a very short window, a voice that had already been stopped still moved the page, so
  the guess was off the screen when "Right" was pressed. A stopped voice no longer moves the page, and the test runs on more window sizes.
- `bench/test_snap_boxes.py` was left out again: it needs pymupdf, which is not installed here.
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
