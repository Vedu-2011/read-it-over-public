# Engine freeze check (job fh4 050, Dec 23 2026)

Engine code checked: commit 256e51a (branch next). The commit after it only adds these evidence files.
All numbers are on practice files. No frozen file or frozen label was opened.

## What changed in the math reading after 1e0ab0f

Files under engine/ that read math and changed: around.py, beside.py, doubts.py, fontfile.py, fonts.py, glyphs.py,
and the new lookalikes.py. fix.py, marking.py and structure.py changed too, but that is the tagged-page writer
(job 040), which writes the words into the file and does not change what is read. engine/dev/ is dev tools only.

Every change only takes a reading from "sure" to "can't tell", except one: Word's Cambria Math fonts. Word empties
the Mac drawings of "(", ")", "=", "+" in the cut-down font; the Windows Unicode table still gives the real drawing,
and viewers draw through that table, so those signs are now read.

| check | 1e0ab0f | 256e51a |
|---|---|---|
| DEV-3 (201 AI labels, practice): found / right / right with wording / can't tell | 166 / 109 / 156 / 6 | 166 / 109 / 156 / 6 (same) |
| guard: DEV wrong ok, DEV found, NY ok (same as picture) | 0, 90/108, 159 (158) | 0, 90/108, 159 (158) |
| sure readings on all 51 practice files | 15,196 | 15,188 (8 lost, 0 new) |
| worksheets4 (fh9's set, practice) unique sure readings | 999 | 1,231 (56 gone, 288 new) |
| tagged check: math written into the files / into existing tags | 13,743 / 2,278 | 13,737 / 2,278 |
| tests | 1,171 | 1,263 passed, 1 expected fail |

The 8 lost sure readings (7 different strings, one appears twice): three table cells with no space around them
read as one number (orcca-p1 p157 and p202, e.g. "(−29 103)" read as "minus twenty nine thousand one hundred three";
wrong), "Simon Stevin (1548-1620)" read as a subtraction (wrong), and three that could go either way: "(6, 12)" with
a spaced comma, "6¹" that may be a footnote mark, and "a = 6.16 (162,544.79)". That is 0.05% of the sure readings.
The 1e0ab0f column was measured on 4d91bfd, whose math-reading files are the same as 1e0ab0f's.

worksheets4: the 56 gone were wrong (48 of Word's doubled math letters read as "two a a" style text, 8 page codes
like "P-1" read as minus one). The 288 new are Word's Cambria Math signs now read (wmcs-integers 200, wmcs-algebra 88).
I looked at the page pictures of the strangest ones ("5 + (−9) = −45", "−2 − 4 = 2 + 4"): they are true-or-false
questions and the page prints exactly that.

## Random pages and outside checks on 256e51a

`fuzz-freeze.json` (engine/dev/fuzz.py, 2.0 processor seconds a page counts as slow):

| set | pages | crashes | slow | slowest page |
|---|---|---|---|---|
| made-up pages (synth, worksheet, random, mutated, 500 each) | 2,000 | 0 | 0 | 0.62 s |
| real state test files (34 files) | 967 | 0 | 0 | 1.06 s (ma2024g10 p48) |
| worksheets (17 files) | 211 | 0 | 0 | 1.33 s (sis-hm4 p11) |
| page pictures before vs after fixing (6 files, PDFium 150 dpi) | 199 | | | all the same |

On the same run one commit earlier (32bb132), sis-mm5 p6 took 2.10 s, just over the line; job 060 saw 2.59 s on the
same page. It is not new.

`tagged-check.json` (engine/dev/tagged_check.py, all 51 practice files, against the 1e0ab0f engine): 0 files with a
problem, 0 of 316 changed pages whose picture changed at 150 dpi, both untagged files byte-identical to next's fix.

## Reviewers

Three fresh Claude reviewer rounds hunted for wrong readings marked sure (5, then 5, then 7 kinds found). I fixed
all but the ones listed in the job handoff; every fix has a test that fails on the code before it. A fourth fresh
reviewer read the whole engine diff before the last push and found one: a font with only a (3,0) symbol table and an
empty Mac drawing was read as sure, though viewers show the empty drawing. Fixed in 256e51a with a test.
