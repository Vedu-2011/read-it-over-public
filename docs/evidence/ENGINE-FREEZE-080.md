# Engine freeze check (job fh7 050, finishing fh4 080, Dec 24 2026)

Engine code checked: commit 2b29e7a (branch tagged, then next). The commits after it only add these evidence files.
It replaces a3b16bd (ENGINE-FREEZE-070.md) as the commit to freeze. All numbers are on practice files. No frozen file
or frozen label was on the computer this ran on, and nothing was tuned on one. The first-look numbers of every set
stay as they were first written; the tables below are practice numbers.

## What changed after a3b16bd

- fh4 080 (before this job): a plain percent in a sentence is read ("About 70% of the class"); an open sum with blank
  room to write is read ("8 + 11 =", "F0 + F1 = ____"); percents in a list are read one by one; a problem number with
  a full stop is never the whole number of a mixed number. DEV-5 can be scored as practice.
- 4964be7: the branch where a teacher adds math the app missed is merged in (engine/added.py, engine/marking.py,
  engine/fix.py). The app's own readings did not change: sure readings 15,631 before and after, 0 lost, 0 new.
- 017cb62 (strict read item 6, wrong but sure): a dot drawn over a digit (7.5716 with a repeating dot) and a number
  with a unit rate (3 m/s) are "can't tell". This took away 4 wrong sure readings on the practice files.
- 229af25 (item 3): typing an answer for a "can't tell" can no longer push a sure piece out of the saved PDF. 36
  answers tried on 6 files: 16 written, 0 other pieces pushed out.
- f69bf84 (item 12): marks inside a web address are never boxed as math (engine/links.py).
- b5bfc05 (item 13): on a page without tags, a question number that the file draws last is read before its question
  when it stands in a small painted box of its own, as on the New York tests (engine/in_place.py). 58 question numbers
  move on 6 New York files. Nothing drawn changes.
- 34553a1: black ink under a page's own ICC color profile is read as black. On DEV-5's files 437 more readings are
  sure and none is lost; they were read through against the pages and are right. A section name like 2-A is never sure.
- 7bc9d0a, 6f4a68b, 4e38182, f56cfc0, 72cdb5c, 2b29e7a: fixes from the reviewer rounds below.

Sure readings on the 51 practice files: 15,202 at a3b16bd, 15,624 now. 6 are gone: 4 were wrong
("four point five four three divided by zero point six equals seven point five seven one six", where the page has a
repeating dot; "three m divided by s equals x over three"; "two m divided by s equals x over two"; "one hundred eleven
m divided by s") and 2 are part of a longer amount ("four fifths" and "minus four fifths" on orcca-p1 p277, printed
"4/5 thousand"). 428 are new: 408 percents in sentences, 16 numbered problems, and a few listed percents and open sums.

## Checks on 2b29e7a

| check | a3b16bd (070) | 2b29e7a |
|---|---|---|
| DEV-3 old rule: found / right / right with wording / wrong ok / can't tell / missed | 166 / 109 / 156 / 4 / 6 / 35 | 167 / 110 / 157 / 4 / 6 / 34 |
| DEV-3 same-height rule | 180 / 115 / 167 / 6 / 7 / 21 | 181 / 116 / 168 / 6 / 7 / 20 |
| DEV-4 old rule (293 AI labels, practice) | 166 / 128 / 128 / 1 / 37 / 127 | 167 / 135 / 135 / 1 / 31 / 126 |
| DEV-4 same-height rule | 231 / 177 / 177 / 1 / 53 / 62 | 231 / 194 / 194 / 1 / 36 / 62 |
| DEV-5 old rule (149 labels, now practice) | 65 / 39 / 39 / 0 / 26 / 84 | 70 / 60 / 60 / 0 / 10 / 79 |
| DEV-5 same-height rule | 69 / 39 / 39 / 0 / 30 / 80 | 75 / 61 / 61 / 0 / 14 / 74 |
| guard: DEV wrong ok, DEV found, NY ok (same as picture) | 0, 90/108, 159 (158) | 0, 90/108, 168 (158); GUARD: PASS; demo ny2023g3 32 sure, 31 expected |
| sure readings on all 51 practice files | 15,202 | 15,624 (6 gone, 428 new, listed above) |
| made-up Word pages (200): sure with lying map = with honest map, wrong ok, letters read as a word | 1,842 = 1,842, 0, 0 | 1,842 = 1,842, 0, 0 |
| tests (tests/engine + bench, without test_snap_boxes) | 1,613 passed, 4 expected fails, 22 subtests | 2,021 passed, 4 expected fails, 22 subtests |

The rows' "wrong ok" counts wrong readings said ok, with wording allowed. The 10 New York readings that go past the
158 matched pictures were each looked at on the page and are right. bench/test_snap_boxes.py is left out because it
needs pymupdf, which is not in the venv (no installs), as in 070.

The DEV-5 rows are practice. Its one honest look is DEV5-FIRST-LOOK.md, taken before the fixes, and it does not change.
The black-ink fix (34553a1) was found by looking at DEV-5's pages, so the rise from 39 to 61 says nothing about new files.

## Random pages and outside checks on 2b29e7a

`python -m engine.dev.fuzz --pages 2000 --real --worksheets 10 --pixels ma2021g7 ma2022g5 ma2023g8 ma2024g10
ny2023g4 ny2023g6 --jobs 3` (docs/evidence/fuzz-080.json):

| part | pages | crashes | slower than 2 s | slowest |
|---|---|---|---|---|
| made-up pages (synth, worksheet, random, mutated: 500 each) | 2,000 | 0 | 0 | 0.655 s |
| real practice files (34) | 967 | 0 | 0 | 1.041 s (ma2024g10 p48) |
| DEV-3 worksheets (17 files, up to 10 pages each) | 124 | 0 | 1 | 2.203 s (sis-mm5 p6) |
| page pictures before and after the fix (6 files, PDFium 150 dpi) | 199 | - | - | all the same |

The one slow page came while other checks were running. Timed alone, 3 runs each, reading sis-mm5 p6 takes 1.55 s on this commit and 1.57 s
on a3b16bd, under the 2 s limit on the same computer. The page was also slow in the runs for 060 and 070.

Tagged and untagged files (`python -m engine.dev.tagged_check --next <a3b16bd's engine>`, docs/evidence/tagged-check-080.json),
51 practice files: 20,962 readings, 14,149 written, 2,331 into tags, 1,088 already spoken. Page pictures changed: none. 26 pages changed. The command exits 1 because it lists
six New York 2023 files (grades 3 to 8): there a question number is now read before its question instead of after it.
That is step b5bfc05, on purpose. Those 58 moves were listed one by one, and no other text on those pages moves.
orcca-p1 and wallace-algebra (untagged) are the same as a3b16bd's fix.

## Dry run

`python -m bench.run_frozen --rehearse` (practice files, exit 0):

| set (practice stand-in) | labels | right, wording (same-height) | old rule | wrong ok, wording | at a3b16bd |
|---|---|---|---|---|---|
| A: MA 2024 grade 10 | 103 | 85 (82.5%) | 85 | 0 | 85, old rule 85 |
| B: NY 2023 (DEV-2) | 51 | 33 (64.7%) | 33 | 0 | 32, old rule 32 |
| C: DEV-3 | 201 | 168 (83.6%) | 157 | 6 (old rule 4) | 167, old rule 156 |

## Reviewers

Six rounds of fresh Claude reviewers made up school pages and ran them on this engine and on a3b16bd. Each main fix has a test.

- Round 1 (on 34553a1): problem numbers with a hyphen (1-  8 + 11), percents whose sentence goes on in another line,
  axes with wide steps. Fixed in 7bc9d0a.
- Round 2 (on 7bc9d0a): about 1,600 pages. Starts that can name a problem (1b 9 - 4 =, 1.8 + 11 =), percents that go on in the
  next line, divided money, bare numbers of figures, tables and rulers moved like question numbers. About 2,000 random saved PDFs: no
  crash, no lost text, no broken tags. Fixed in 6f4a68b.
- Round 3 (on 6f4a68b): about 900 pages. Small raised cents before %, a range word in its own column, a tab before the hyphen,
  three-digit problem numbers, a colon after the number, a percent of a drawn blank; plain drills such as 1.5 + 2.4 = had been
  dropped and read again. 1,186 saved PDFs: no lost or doubled text, no crash, every added drawing heard; two order problems
  (a drawing between a label and its question; boxed calendar and game-board numbers). Fixed in 4e38182.
- Round 4 (on 4e38182): the rules nobody had attacked. Black ink, web addresses and dots held up. A drawn answer line switched
  the numbered-problem rules off; part letters (1. a - 8 + 11 =) and section names were sure again; numbered lists with an inch or
  more between rows were missed; mL/h was read as a division; pictures under a row of labels waited for the next label. Fixed in f56cfc0.
- Round 5 (on f56cfc0): 3,650 pages, no crash, nothing newly wrong and sure. A small drawing under "Step 1:" was read before the words of
  the step, and labelled sheets ("1) 9 - 4 + 2 =" over "2) 8 - 3 + 5 =") had been dropped. Fixed in 72cdb5c, which also takes a
  label from its own line only.
- Round 6 (on 72cdb5c only): 10,946 made-up pages, 440 pages with drawings and 124 real or Word-made files. 72cdb5c had made one thing
  worse: a small stacked fraction or a big number left of a dash was not seen, so "3/4 - 8 + 11 =" gave a sure "minus eight plus eleven".
  Pictures under "Figure 1" waited for "Figure 2: a square", and "(5)" before every sum was taken for a label. Fixed in 2b29e7a. The round's
  made-up pages were run again on 2b29e7a; what is left is in the known limits (points before a problem number). No further round was run on 2b29e7a.

## Known limits (not fixed)

All of 070's known limits still hold. New or newly seen:

Wrong or partial, and still sure:
- A finished sum with its problem number run in: "1 - 8 + 11 = 19", "1.8 + 11 = 19", "2-A 3 + 4 = 7", "1b 9 - 4 = 5".
- Problem numbers typed as decimals that do not count on: "1.8 + 11 =" beside "3.7 + 5 =", or one alone on a page. They look
  just like decimal drills.
- "1/8 + 11 =" when "1/" is the number of the problem.
- A problem number run into its sum with something that looks like a label in front, such as points: "(2) 1 - 8 + 11 =" over "(3) 2 - 9 + 4 =".
- Percents: "10% and 5% is 15%" and "40% is twice 20%" give only a part; "20% of 2," at the end of a line; "20%" with "of 60" in
  another table column; "5% of 80" with "x 3" on the next line; "15% (n = 200)"; a percent of a stacked fraction.
- Sums whose first words are on the line above: "half of" over "3 + 4 =", "5 x" over "3 + 4 =".
- Units: "w = $12/h", "12 in = 1 ft", "v = 60 C/s", "v = 12 (km/h)", "65 KM/H".
- Repeat dots drawn as a square, as two dots, very small, or far off the middle of the digit.
- A color profile that lies about itself (a Lab profile under the name of RGB).

Can't tell, though a person could read it:
- An open sum with a typed hyphen and two or more signs ("15 - 7 - 6 =", with or without a line for the answer), unless a number label
  ("1.") stands before it. Also decimals without a label next to a list that counts on ("1.5 + 2.4 =" beside "2. 3 + 4 =").
- "a) 12 - 3 x 2 =" and "1. x - 3 + 2 =", and drills of decimals without labels that happen to count on.

Reading order in the saved file (nothing drawn changes):
- A question number is moved only when it stands in its own small box and is drawn after its question.
- A boxed badge centered beside a two-line step may be read between the lines.
- A drawing under a line with very wide gaps, or under a sentence with a drawn blank, may be read inside that line.
- Half-pixel shifts on some saved pages (about 125 pixels, up to 1,265 on random pages), also in a3b16bd; kept as an expected fail.
- When a teacher types many answers on one page, at most 12 ways to fit them are tried.
