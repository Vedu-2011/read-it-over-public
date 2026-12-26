# Read It Over

Read It Over is for students who use a screen reader. It finds the math in a worksheet PDF and writes it into the same file as words. It runs on
your computer or in your browser, and the PDF is never uploaded.

It misses a lot of the math, so a teacher still has to check the page and add the rest. In one final test on files it had never practiced on, it read
68% of the math right on Massachusetts state tests and 41% on real worksheets and lessons, but only 6% on New York and Oklahoma test questions and
Core Knowledge lessons.

**Live site:** https://read-it-over.vercel.app · **Video:** https://youtu.be/g0yurxSrsiw · **Code:** https://github.com/Vedu-2011/read-it-over-public

![Question 16 of the New York 2023 grade 3 test on the Read It Over home page: the printed fractions on the left, and on the right the words after the fix, like "four fourths" and "two halves"](docs/evidence/readme-question16.jpg)

**What's new here: the app has to check its own reading.** Before it writes its own words, every mark in the math must be used once, the math it
rebuilt must land where the page drew it, and the words must turn back into the same math. If one check fails, it says "Can't tell" and
asks the teacher.

**Check it in 60 seconds:** open the live site and press **Try a sample worksheet**. It reads a page of New York's 2023 Grade 3 test aloud.
Then press **Download the fixed PDF**. For your own file, press **Choose a PDF**, and if the app misses a piece, **Add math it missed**. To see the tags without a screen reader:
`python -m engine.dev.reading_order "<the downloaded file>.pdf" --page 1` (after the install below) prints
`Formula  Alt="four fourths"` where the original file only stores "4", "4". The reports behind every number below are in
[`docs/evidence/`](docs/evidence/).

## What it does
On page 9 of the PDF of the New York 2023 grade 3 released math test (printed page 8), question 16 asks "Which fraction is equivalent to
4/4?". In the original file, the text, in the order it's stored, gives "4", "4" after the question mark. After the fix, the fraction is a
Formula tag with the words "four fourths", in the right place in the sentence, and the four answer
choices read "A, two over one", "B, two halves", "C, four over one", "D, four halves". The page looks exactly the same.

Fractions are read the way a teacher reads them ("three fourths", "two and one half"). A researcher who studies STEM
education for blind students suggested this; it is one person's advice, not an endorsement. A whole number over 2 to 20
or 100 gets ordinal words. Everything else keeps "over" ("two over one", "x over four"), and so does any fraction whose
ordinal words could be heard two ways ("twenty fourths" could mean 20/4 or 1/24, so 20/4 is "twenty over four").
The engine reads its own words back. If they do not give the same expression, it says it can't tell.
Add `--fraction-style over` for the Massachusetts answer-key wording ("four over four").

It runs on your computer. No cloud AI, no paid API: just numpy and pypdf.

## Run it (two commands)

I run it with Python 3.12, and the site and extension with Node 25.

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m engine fix worksheet.pdf -o worksheet.fixed.pdf --report report.json
```

No worksheet at hand? Use the New York sample page: `web/public/samples/ny2023-grade3-page9.pdf`.
`report.json` lists every formula written and every formula skipped, with the reason.
`.venv/bin/python -m engine read worksheet.pdf` prints what the engine found, one JSON line per expression.
If a person has checked some words, pass them in with `--answers answers.json`
(`{"p9-e1": "four fourths"}`). This also writes formulas the engine marked "can't tell".
`--mode model` builds the trees with the trained relation model instead of the rules (the default stays `rules`).
`--fraction-style over` says 3/4 as "three over four" instead of "three fourths".

## The website and the Chrome extension

Both run this same engine inside the browser. The PDF is never uploaded.

```
(cd web && npm ci && npm run dev)                  # the site, at http://localhost:3000
(cd extension && npm install && npm run build)     # then load extension/dist at chrome://extensions
```

| Folder | What is in it |
|---|---|
| `engine/` | Finds, reads, checks and writes the math (Python) |
| `web/` | The website ([more](web/README.md)) |
| `extension/` | The Chrome extension ([more](extension/README.md)) |
| `data/` | Links to the public tests and worksheets I used. The PDFs themselves are not here |
| `bench/` | The scoring code and the practice labels |
| `docs/evidence/` | The reports behind every number on this page |
| `tests/` | Engine tests |

## How it works

1. `engine/glyphs.py` reads every glyph on a page: its character, box, font and the operator that draws it.
   It also finds the thin bars used as fraction lines.
2. `engine/finder.py` finds the math. A small neural net (numpy only, 146 KB) looks at every number, word and
   symbol, its neighbours, and what sits above and below it, and says how likely it is to be math. Position rules
   (`engine/rules.py`) also find fraction bars, powers and roots. Both are used (`--finder both`, the default).
   The net never sees PDF tags, descriptions or font names. Training: `python -m engine.dev.train_finder`
   (seed fixed; Massachusetts tests 2021–2023 + made-up worksheets).
   `engine/rules.py` then builds each expression: fractions, mixed numbers, powers, subscripts and roots.
3. `engine/check.py` checks each reading. Every glyph must be used exactly once, the layout must match within
   stated tolerances, and the speech must read back to the same tree. If any check fails, the reading
   is "can't tell", with the reason, and it is not written into the file unless a person gives or accepts the words.
4. In `--mode model`, `engine/relations.py` builds the expression instead of the rules: a small neural net (numpy only, weights in
   `engine/model/relations.json`, 59 KB) labels each pair of marks as over / under / power / subscript /
   inside root / next to / separate, and the tree is built from those labels. Its confidence is calibrated on
   documents it never trained on, and readings below the cut (0.9285, picked on DEV) become "can't tell".
   Training: `python -m engine.dev.train_relations` (seed fixed; made-up pages + MA 2021–2023).
5. `engine/fix.py` wraps the drawing operators in marked content and adds Formula elements with Alt text to
   the tag tree. The page should look the same (one rare pixel case is under Limits).

## The final test

I locked the engine (commit 2b29e7a), then ran it once on three sets of files it never practiced on, on December 24, 2026. The run was logged
before it started and is never repeated (`bench/RUNS.md`, `docs/evidence/frozen/`). Math it missed counts against it.
The test scores the reading, not how much was written into the PDF.

| | A: Massachusetts 2025 state tests | B: New York and Oklahoma test questions, Core Knowledge lessons | C: real worksheets and lessons, openly licensed |
|---|---:|---:|---:|
| Pieces of math | 328 in 7 files | 72 in 12 files | 208 in 12 files |
| Answers from | the state's own spoken text | AI | AI |
| Found | 255 (77.7%) | 5 (6.9%) | 147 (70.7%) |
| **Right, other wording allowed** | **223 (68.0%)** | **4 (5.6%)** | **86 (41.3%)** |
| 95% range, by file | 60% to 78% | 0% to 18% | 26% to 53% |
| Right, exact words | 170 (51.8%) | 4 (5.6%) | 63 (30.3%) |
| Can't tell | 24 | 1 | 59 |
| Missed | 73 | 67 | 61 |
| Wrong but sure | 8 | 0 | 2 |

Set A is home ground: the finder learned from older Massachusetts tests (2021 to 2023). In set C the engine read 60 of 100 pieces right in the AMSI teacher modules
and the ORCCA algebra book, but only 26 of 108 in the NASA and Utah worksheets. I practiced on other files from the same four publishers.

**Set B is a bad result.** The app found 5 of 72 pieces. 48 of the 72 have no letters or numbers stored in the PDF at that spot, so there
is nothing for the app to read there. The rest do, and it still missed most of them.
On the New York tests in set B, the same series as my demo page, it read only 2 of 21 right.

When the app does answer, it is rarely wrong, except on powers: 313 of 323 answers were right (97%), but 8 of its 20 answers on powers were wrong. That leaves out all it missed or couldn't tell. It also
gave 58 answers on pieces my keys don't cover, and nobody has graded those. Counting
everything, it is 68% (A), 6% (B) and 41% (C). So it is a helper that saves typing. The teacher checks the page and adds what it missed.

For set C, 72 of the 208 AI answers were corrected before any run (`docs/evidence/ANSWER-KEYS.md`). I chose the main score, and the rule that
matches readings to answers, on December 23, before any scored run. By the older matching rule, 222, 4 and 79 are right.

## Practice checks (on files I used to find and fix mistakes, so not test results)

DEV files are the ones I used to find and fix mistakes. The final test used other files. The engine never ran on them before that one run.

On `ny2023g3.pdf`, an earlier build found 31 expressions and all 31 passed the checker (the final engine gives 32, `docs/evidence/ENGINE-FREEZE-080.md`). Only Question 16's 5 expressions there have
labels (`bench/ny2023g3-dev.jsonl`); they are part of the 108 below.
An earlier build, with 22 of those expressions, was checked in five ways:
- PDFium (Chrome's PDF renderer) shows the same pixels at 150 dpi on all 29 pages.
- No text was lost: pdfminer reads the same 14,640 characters.
- `qpdf --check` is clean.
- veraPDF (PDF/UA-1) shows no new failure types, and one old type (missing MarkInfo) is gone.
- Chrome 160 opens it with no errors. So does macOS PDFKit, the library Preview uses: all 29 pages, same page 9 text,
  and an identical Quick Look thumbnail. Acrobat Reader is not installed here, so I did not check it.

A build from December 23 was checked with a different renderer (poppler at 60 dpi, `python -m engine.dev.poppler_check`): all six
NY 2023 tests, grades 3 to 8, 198 pages, 0 pages look different (`docs/evidence/poppler-check.json`). The final
engine also reads 58 question numbers on those tests before their questions instead of after them. The pages still look the same (`docs/evidence/ENGINE-FREEZE-080.md`).

Proof is in `docs/evidence/`. To run the tests: `.venv/bin/pip install -r requirements-dev.txt`, then
`.venv/bin/python -m pytest tests/engine bench --ignore=bench/test_snap_boxes.py` (with the PDFs below, 2,021 passed when I locked the engine, `docs/evidence/ENGINE-FREEZE-080.md`, then 48 more came with the drawn-math check I added to the site and 1 with the sample's ready-made PDF; 4 known failures are marked xfail). Some tests, and the score commands below, need the states'
own PDFs: `.venv/bin/pip install -r data/requirements.txt && .venv/bin/python -m data.fetch` downloads them (up to 300 MB) into
`~/Hackathons/_data/forge`. The scores also need the Massachusetts answer key taken from its PDFs
(`python -m data.labels_ma`) and the worksheets (`python -m data.worksheets fetch`).

**Practice score (`python -m engine.dev.dev_table`, `python -m engine.dev.finder_table`; reports in `docs/evidence/`).**
On 108 labelled expressions (MA 2024 grade 10 + NY Q16) the engine finds 90 (the position rules alone find 46, `docs/evidence/FINDER.md`),
and all 90 readings match the label's meaning (59 match its exact words; the rest differ only in wording, compared
with the rules in `engine/dev/wording.py`). It also marked 60 regions that have no label, which are not scored. The other 18 are on one reference sheet
whose letters are drawn as shapes. I used these pages to find and fix mistakes, so this is practice, not a test
result. The file's stored text gets 36 of 108 (32 with exact words), and 0 of the 37
with a fraction, power or root.

**Practice score on real worksheets (`python -m bench.worksheets_report`; `docs/evidence/WORKSHEETS.md`).** 201 labelled
expressions from 17 free worksheets and lessons, not state tests. The labels are AI labels, made from page pictures.
95% intervals redraw whole documents.

| | Before | Now |
|---|---:|---:|
| Found | 55% (34% to 74%) | 83% (74% to 91%) |
| Right, exact words | 22% (10% to 37%) | 55% (39% to 71%) |
| Right, other wording allowed | 29% (16% to 44%) | 78% (70% to 85%) |
| Can't tell | 24% (11% to 36%) | 3% (1% to 6%) |
| Said ok, but means something else | 2% (0% to 5%) | 2% (0% to 5%) |

"Other wording allowed" uses `engine/dev/wording.py` plus two rules I added after seeing these results ("negative two" =
"minus two", and "three times open parenthesis" = "three open parenthesis"); `docs/evidence/WORKSHEETS.md` lists every case.
The last row is 4 readings. A Claude session checked all 4 against the page: my app says where the root ends and the label does not, so the
readings are right. I tuned on these pages, so this is practice too. The final test (set C) used 12 other worksheets.

**First looks at worksheets it had never seen.** I ran the app once on each set on December 23, before fixing anything it showed. Both have AI labels.

| | DEV-4: 40 pages, 12 files | DEV-5: 50 pages, 16 files |
|---|---:|---:|
| Pieces of math | 293 | 149 |
| Found | 154 (53%, range 26% to 80%) | 69 (46%, range 22% to 68%) |
| Right, other wording allowed | 110 (38%, range 16% to 60%) | 39 (26%, range 5% to 45%) |
| Can't tell | 43 | 30 |
| Said ok, but wrong | 1 | 0 |
| Missed | 139 | 80 |
| Words written into the PDF | 90 | 37 |

DEV-5 uses a newer rule to match readings to labels (`docs/CONTRACTS.md`). By the old rule, the one DEV-4 uses, it found 65 (44%), said
"can't tell" on 26 and missed 84. The 39 right and 0 wrong stay the same.

In these two early looks the app missed about half of the math. The final test above is the newer result.
The teacher can add what it missed by hand, with **Add math it missed**. I have since used both sets to fix mistakes, so they are practice now too
(`docs/evidence/DEV4-FIRST-LOOK.md`, `docs/evidence/DEV5-FIRST-LOOK.md`).

A separate finder, trained the same way but with every 2023 test held out (it is not the one the app ships), marked 1,295 of the 1,322 math pieces in the seven 2023 tests (98.0%),
and 99.0% of what it marked was math. That is about finding math, not reading it, and some 2023 formulas repeat from
earlier years (`docs/evidence/FINDER.md` lists what it does not show).

The whole engine, trained finder included, runs in the browser through Pyodide. In headless Chromium the 29-page NY grade 3
file takes 5.1 processor seconds to read and fix (the first time, loading Pyodide took another 8.3 seconds by the clock), and grade 8 (36 pages) takes 7.1. By the clock that was 3 and 10 seconds on a
fairly quiet Mac mini, and 16 and 13 on the same Mac when it was busy with other work. The slowest algebra book pages take 0.49
processor seconds a page. On all six files I timed, the fixed file is byte-identical to the one desktop Python makes
(`docs/evidence/browser-speed.json`). Phones and school laptops will be slower; I have not timed one.

## Compared with plain Claude

I asked Claude Opus 5.6 to list the math on the final test pages, once, after my own run (`docs/evidence/FAIR-TEST.md`). My app never calls it.
Claude reads more. This table matches words on a page, so my numbers can differ a little from the ones above, which match boxes.

| Right, other wording allowed | A (328) | B (72) | C (208) |
|---|---:|---:|---:|
| Claude, from a picture of the page | 305 | 61 | 155 |
| Claude, from the stored text | 292 | 14 | 152 |
| My app | 228 | 4 | 88 |
| My app with its trained finder off | 127 | 2 | 26 |
| The stored text in order, given the box around each piece | 71 | 5 | 82 |

In set B, and in set C once you count the uncertainty, my app does not beat plain stored text. I also sorted 100 of my misses by cause (`docs/evidence/WHY-IT-MISSES.md`).

On the practice pages (`docs/evidence/PLAIN-AI.md`):

- **From a picture of each page, Claude finds more than my app does:** 106 of 108 labels, and my app finds 90. From the file's
  stored text Claude still finds 103 of them.
- **Where the file stores letters broken or marks out of order, the stored text is not enough for Claude.** On five New York
  tests (grades 4 to 8), 114 of the 168 expressions my app reads came back right. The rest were mostly "can't tell".
- **Claude also lists more:** from the pictures of those five tests it listed 341 items, and 188 are not in my app's list. Many
  are single letters or point names, which I leave out on purpose; the real misses are mostly fractions and inequalities.
- **158 of my app's 168 confident readings on those five tests match what Claude read from the pictures.** Nine of the others are
  percents inside sentences, which Claude did not list. The last is "x equals blank" for a printed "x = ______", where Claude wrote only "x equals".
- Both numbers are counted on the readings my app gives. Earlier builds gave 150 and then 159, so the bottom number moved because the
  app reads more now.

So my app is not a better reader than a big AI model. It writes the words into the same PDF, on the right marks, in the
browser, with nothing uploaded and no cost per page, and it says "can't tell" when its checks fail.

## Limits (read these)

- Pages that are one big picture are not read at all. That is 19 of the 198 pages in New York's 2023 tests. The report
  lists them (`pages_picture_only`).
- Numbers and fractions inside drawn tables and diagrams are often shapes, not text, and are missed.
- After the final test I added a check to the site that tells the teacher where a page holds math I can't read because it was drawn, not typed.
  It does not change the final test's numbers. It misses some spots, so its count means "at least these".
- Rules build the expressions by default. The relation model did not beat them on real DEV files, so it is opt-in.
  Fractions and mixed numbers are checked on real files most; powers and roots have few real examples.
- Pages whose letters are drawn as shapes, with hidden machine-read text behind them, are not read.
- A symbol drawn as a shape (some files draw π, θ or √ that way) cannot be read. The expression comes out as
  "can't tell".
- "Can't tell" is also the answer when the words beside the math are part of it ("20 divided by 4 = 5", "5 feet 6 inches =
  66 inches", "13 ÷ 4 = 3 R 1"), and when two sums on one line cannot be told apart.
- Columns of numbers to add or subtract are not marked as math.
- Pages that already have reading tags keep them, and the math goes in only where the engine finds a safe place for it. On my 17 practice
  worksheets the words went into 143 of all 201 pieces, and into 101 of the 144 that are on pages with tags (`docs/evidence/TAGGED-PAGES.md`).
  The report says why it left out a piece it found, and the site puts those in a web copy. Pieces it never found are in neither.
- Math drawn inside a form XObject is read, but it cannot be tagged. The report lists those pages (`pages_not_fixed`).
- In rules mode the `confidence` numbers are fixed (0.9 for ok, 0.2 for can't tell) and not calibrated.
  In model mode they are calibrated, but on only a few real documents.
- One screen reader was tried, by a script, and no blind person has tried it yet. In Preview on a Mac, VoiceOver gave the app's words for
  all 5 fractions on New York's Question 16 page, 4 of 4 pieces on a Census page, and all 21 on a NASA page (the 21 are from the build
  before; on this one the script reached the first 10 there, and got all 10). It calls each one an image. NVDA and JAWS have not been
  tried (`docs/evidence/VOICEOVER.md`).
- The reading order in `docs/evidence/` comes from a program walking the tag tree. What Chrome, Apple's PDFKit and Firefox offer to a
  screen reader was read by a script, and it differs: with the new way of writing fractions the words, or in Firefox the math itself,
  came through for 5, 41 and 41 of 41 pieces of math, and before it the words came through for 0, 30 and 11 (`docs/evidence/FRACTION-TAGS.md`, `docs/evidence/WHAT-THE-BROWSER-HANDS-OVER.md`).
- Known edge case: when every glyph lands exactly on a half pixel, splitting one text-show operator in two can
  move a glyph by one pixel in PDFium. I have only seen this with a made-up test font. The real NY file
  shows 0 changed pixels.
- The NY 2023 grade 3 file is a practice file. The final test ran once, on December 24, and is never repeated.
- In the final test the engine read 12 of 32 powers and 0 of 3 roots right, and 8 of its 10 sure mistakes were powers.

## License and other people's work

My code is under the [MIT license](LICENSE). The test pages, worksheet crops, font outlines and libraries that are not mine keep
their own terms. [`docs/CREDITS.md`](docs/CREDITS.md) lists every picture, PDF, font and data file with its source, license and
a link to the license page.

- The New York pictures and the sample page are from the New York State Education Department. *Grade 3–8 Mathematics Tests,
  2023 Released Questions.* Internet. Available from <https://www.nysedregents.org/ei/ei-math.html>; accessed 22 December 2026.
  [Their terms](https://www.nysed.gov/terms-of-use) allow free educational use with this credit. Any commercial use needs their
  written permission first.
- The worksheet crops in `docs/evidence/worksheets/` are from CC BY and US government (public domain) worksheets. Worksheets whose
  license allows no changed copies get no picture.
- `web/public/py/` holds numpy and pypdf (BSD-3-Clause; numpy also bundles parts under other open licenses). `web/public/pdf.worker.min.mjs` is
  Mozilla's pdf.js (Apache-2.0). The site serves Pyodide (MPL-2.0) itself and loads it when you fix a file. The type is
  Lexend (SIL Open Font License, [notice](submission/fonts/OFL-Lexend.txt)).

## AI use

Claude helped me plan, and Claude Code and Codex wrote the code. [docs/AGENTS-LOG.md](docs/AGENTS-LOG.md) says which one did what,
mistakes included. The page checks described here ("I looked at") were done by those AI agents too, not by a person. No AI service is called when you use the app.
Commit ids written in the docs come from the private repo I built in. The public copy also gets a file, `docs/COMMIT-MAP.txt`, that matches
each one to its commit there. It is made together with the public copy, so it is not in the private repo.

I built this in December 2026 for three online hackathons.
