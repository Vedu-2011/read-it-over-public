# Read It Over

Read It Over finds the math in a worksheet PDF and writes it into the same file as words, for students who use screen readers.
In the New York 2023 grade 3 released math test (page 9 of the PDF), question 16 asks "Which fraction is equivalent to
4/4?". In the original file, the text, in the order it's stored, gives "4", "4" after the question mark. After the fix, the fraction is a
Formula tag with the words "four fourths", in the right place in the sentence, and the four answer
choices read "A, two over one", "B, two halves", "C, four over one", "D, four halves". The page looks exactly the same.

Fractions are read the way a teacher reads them ("three fourths", "two and one half"). A researcher who studies STEM
education for blind students suggested this; it is one person's advice, not an endorsement. A whole number over 2 to 20
or 100 gets ordinal words. Everything else keeps "over" ("two over one", "x over four"), and so does any fraction whose
ordinal words could be heard two ways ("twenty fourths" could mean 20/4 or 1/24, so 20/4 is "twenty over four").
The engine reads its own words back and only keeps them if they give the same expression.
Add `--fraction-style over` for the Massachusetts answer-key wording ("four over four").

It runs on your computer. No cloud AI, no paid API: just numpy and pypdf.

## Run it (two commands)

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m engine fix worksheet.pdf -o worksheet.fixed.pdf --report report.json
```

`report.json` lists every formula written and every formula skipped, with the reason.
`python -m engine read worksheet.pdf` prints what the engine found, one JSON line per expression.
If a person has checked some words, pass them in with `--answers answers.json`
(`{"p9-e1": "four fourths"}`). This also writes formulas the engine marked "can't tell".
`--mode model` builds the trees with the trained relation model instead of the rules (the default stays `rules`).
`--fraction-style over` says 3/4 as "three over four" instead of "three fourths".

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
   is "can't tell", with the reason, and it is never written into the file.
4. In `--mode model`, `engine/relations.py` builds the expression instead of the rules: a small neural net (numpy only, weights in
   `engine/model/relations.json`, 59 KB) labels each pair of marks as over / under / power / subscript /
   inside root / next to / separate, and the tree is built from those labels. Its confidence is calibrated on
   documents it never trained on, and readings below the cut (0.9285, picked on DEV) become "can't tell".
   Training: `python -m engine.dev.train_relations` (seed fixed; made-up pages + MA 2021–2023).
5. `engine/fix.py` wraps the drawing operators in marked content and adds Formula elements with Alt text to
   the tag tree. Nothing that draws is changed.

## What I checked (on the DEV file, so these are dev checks, not test results)

On `ny2023g3.pdf`, the engine finds 31 expressions and all 31 pass the checker.
An earlier build, with 22 of those expressions, was checked in five ways:
- PDFium (Chrome's PDF renderer) shows the same pixels at 150 dpi on all 29 pages.
- No text was lost: pdfminer reads the same 14,640 characters.
- `qpdf --check` is clean.
- veraPDF (PDF/UA-1) shows no new failure types, and one old type (missing MarkInfo) is gone.
- Chrome 160 opens it. So does macOS PDFKit, the library Preview uses: all 29 pages, same page 9 text,
  and an identical Quick Look thumbnail. Acrobat Reader is not installed here, so I did not check it.

The current build was checked again with a different renderer (poppler, `python -m engine.dev.poppler_check`): all six
NY 2023 tests, grades 3 to 8, 198 pages at 60 dpi, 0 pages look different (`docs/evidence/poppler-check.json`).

Proof is in `docs/evidence/`. Run `python -m pytest` for the tests (762 pass, 1 known edge case marked xfail).

**Practice score (`python -m engine.dev.dev_table`, `python -m engine.dev.finder_table`; reports in `docs/evidence/`).**
On 108 labelled expressions (MA 2024 grade 10 + NY Q16) the engine finds 90, up from 39 before the trained finder,
and all 90 readings match the label's meaning (59 match its exact words; the rest differ only in wording, compared
with the rules in `engine/dev/wording.py`). It also marked 60 regions that have no label, which are not scored. The other 18 are on one reference sheet
whose letters are drawn as shapes. I used these pages to find and fix mistakes, so this is practice, not a test
result. The test files stay closed until one single run. The file's stored text gets 36 of 108, and 0 of the 37
with a fraction, power or root.

**Practice score on real worksheets (`python -m bench.worksheets_report`; `docs/evidence/WORKSHEETS.md`).** 201 labelled
expressions from 17 openly licensed worksheets and lessons, not state tests. The labels are AI labels, made from page pictures.
95% intervals redraw whole documents.

| | Before | Now |
|---|---:|---:|
| Found | 55% (34% to 74%) | 81% (72% to 89%) |
| Right, other wording allowed | 29% (16% to 44%) | 76% (68% to 83%) |
| Can't tell | 24% (11% to 36%) | 3% (1% to 6%) |
| Said ok, but not what the label says, other wording allowed | 2% (0% to 5%) | 2% (0% to 5%) |

The app also gave 113 readings that match no label: 95 on pages where only some of the math was labelled, 18 elsewhere. I did not
check them all. The last row is 4 readings. A Claude session checked all 4 against the page: my app says where the root ends and the label does not, so the
readings are right. I tuned on these pages, so this is practice too. It is about reading,
not writing: 144 of the 201 sit in PDFs that already have tags, and the app doesn't write into tagged pages yet. Sixteen other worksheets are kept closed for one test run.

A finder that never saw any 2023 test still marked 1,295 of the 1,322 math pieces in the seven 2023 tests (98.0%),
and 99.0% of what it marked was math. That is about finding math, not reading it, and some 2023 formulas repeat from
earlier years (`docs/evidence/FINDER.md` lists what it does not show).

The whole engine, trained finder included, runs in the browser through Pyodide. In headless Chromium the 29-page NY grade 3
file takes 5.1 processor seconds to read and fix, and grade 8 (36 pages) takes 7.1. By the clock that was 3 and 10 seconds on a
fairly quiet Mac mini, and 16 and 13 on the same Mac when it was busy with other work. Loading the engine takes about 8 seconds first. The slowest algebra book pages take 0.49
processor seconds a page. On all six files I timed, the fixed file is byte-identical to the one desktop Python makes
(`docs/evidence/browser-speed.json`). Phones and school laptops will be slower; I have not timed one.

## Compared with plain Claude

I asked Claude Opus 5.6 to list the math on the same practice pages (`docs/evidence/PLAIN-AI.md`). My app never calls it.

- **From a picture of each page, Claude finds more than my app does:** 106 of 108 labels, and my app finds 90.
- **From the text stored in the file, the way you would paste it, it does well on answer-key pages and worse on New York's.**
  It got 103 of the 108 labels (my app 90). On five New York tests (grades 4 to 8), 111 of the 158 expressions my app reads
  came back right. The rest were mostly "can't tell".
- **157 of my app's 158 confident readings on those five tests match what Claude read from the pictures.** The other one is
  "x equals blank" for a printed "x = ______". Claude's list does not have it; On the page, the reading is right.
- Both numbers are counted on the readings my app gives. An earlier build gave 150, so the bottom number moved because the
  app reads more now.

So my app is not a better reader than a big AI model. It writes the words into the same PDF, on the right marks, in the
browser, with nothing uploaded and no cost per page, and it says "can't tell" when its checks fail.

## Limits (read these)

- Pages that are one big picture are not read at all. That is 19 of the 198 pages in New York's 2023 tests. The report
  lists them (`pages_picture_only`).
- Numbers and fractions inside drawn tables and diagrams are often shapes, not text, and are missed.
- Rules build the expressions by default. The relation model did not beat them on real DEV files, so it is opt-in.
  Fractions and mixed numbers are checked on real files most; powers and roots have few real examples.
- Pages whose letters are drawn as shapes, with hidden machine-read text behind them, are not read.
- A symbol drawn as a shape (some files draw π, θ or √ that way) cannot be read. The expression comes out as
  "can't tell".
- "Can't tell" is also the answer when the words beside the math are part of it ("20 divided by 4 = 5", "5 feet 6 inches =
  66 inches", "13 ÷ 4 = 3 R 1"), and when two sums on one line cannot be told apart.
- Columns of numbers to add or subtract are not marked as math.
- Pages that already have tags are left alone, so already-tagged files (like the MA 2022 test) get no
  formulas yet.
- Math drawn inside a form XObject is read, but it cannot be tagged. The report lists those pages (`pages_not_fixed`).
- In rules mode the `confidence` numbers are fixed (0.9 for ok, 0.2 for can't tell) and not calibrated.
  In model mode they are calibrated, but on only a few real documents.
- No screen reader was tested and no screen reader user has tried it. The reading order in `docs/evidence/`
  comes from a program walking the tag tree. Chrome's own accessibility tree did not show the PDF content
  through CDP, so I could not check it that way (`docs/evidence/READING-ORDER.md`).
- Known edge case: when every glyph lands exactly on a half pixel, splitting one text-show operator in two can
  move a glyph by one pixel in PDFium. I have only seen this with a made-up test font. The real NY file
  shows 0 changed pixels.
- The NY 2023 grade 3 file is the DEV file. The engine has not run on a frozen test file. One logged run counted Frozen A's labels
  (`bench/RUNS.md`).
