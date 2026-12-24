# Engine freeze check (job fh4 060, Dec 23 2026)

Engine code checked: commit 9f02f93 (branch tagged, then next). The commit after it only adds these evidence files.
All numbers are on practice files. No frozen file or frozen label was opened. The DEV-4 first-look number
(found 53%, right 38%, docs/evidence) is left as it was; DEV-4 is practice data from job 060 on.
050's check of 256e51a stays in ENGINE-FREEZE.md.

## What changed after 31ce5ac (the tip of next when the job started)

- 381d247: working over several lines called a helper by its old name, so the engine stopped on that math. 9 sure
  readings on umsmp-8ch7 p37, p38, p42 come back (checked right by eye on the page pictures).
- e8eae93, 3b8c482, 9f02f93: Word's equation font (Cambria Math). Word's character map can name the wrong
  character. A glyph is now read only when its drawing is in the KNOWN table (engine/wordmath.py, 148 glyphs, each
  drawn and checked by eye), or when the font file's own Unicode table or its own glyph name agrees with the map.
  Otherwise it is "can't tell". A Cambria Math font that is not in the file as TrueType agrees with nothing. Letters
  the map or the font file names as math letters are variables, never a unit.
- dea7faa, 9e2d301, 3b8c482: a unit with any math letter or a slash ("5𝑘𝑚 + 3𝑘𝑚", "5𝑘m", "5𝑚𝑖/ℎ𝑟") is never sure:
  in an equation the letters may be variables multiplied together.
- a7559cd: the finder's position input is a share of the page's own width (A4 595, wide 792), not always of 612.
  On the wide DEV-4 pages (tea-fluency6) the score goes from 0.07–0.12 to 0.51–0.58, still under the 0.7 cut, so
  those 6 misses stay. I did not move the cut. 5 new sure readings on A4 wallace-algebra p140, 154, 156, 360, 461,
  all checked right by eye.
- 67e6247: the second box rule (bench/same_height.py). Both rules are printed; the same-height rule leads
  (docs/CONTRACTS.md, decided Dec 23, 2026, before any scored run). What counts as right did not change.
- 214d184: engine/dev/word_pages.py makes Word equation pages with Word's lying map and with an honest map.

Not done (job step 3, skipped as not safe): ratios with a colon clash with clock times (9:30) and labels; a
square unit needs new words in speech, tree and units; long division needs a new layout. Each risks a wrong ok.

| check | 31ce5ac | 9f02f93 |
|---|---|---|
| DEV-3 old rule: found / right / right with wording / wrong ok / can't tell / missed | 166 / 109 / 156 / 4 / 6 / 35 | same |
| DEV-3 same-height rule | 180 / 115 / 167 / 6 / 7 / 21 | same |
| DEV-4 old rule (293 AI labels, practice) | 166 / 117 / 117 / 1 / 48 / 127 | 166 / 128 / 128 / 1 / 37 / 127 |
| DEV-4 same-height rule | 231 / 147 / 147 / 1 / 83 / 62 | 231 / 177 / 177 / 1 / 53 / 62 |
| guard: DEV wrong ok, DEV found, NY ok (same as picture) | 0, 90/108, 159 (158) | 0, 90/108, 159 (158) |
| sure readings on all 51 practice files | 15,188 | 15,202 (0 lost, 14 new) |
| made-up Word pages (200): sure with lying map = with honest map, wrong ok, letters read as a word | not measured | 1,842 = 1,842, 0, 0 |
| tests (tests/engine + bench, without test_snap_boxes) | | 1,354 passed, 1 expected fail, 22 subtests |

"wrong ok" in the DEV rows is "wrong but said ok, wording allowed". The 14 new sure readings: 9 from the 381d247
crash fix and 5 from the A4 width fix, all checked right by eye. The DEV-4 gains are Word glyphs now read by their
drawing.

bench/test_snap_boxes.py is left out because bench/snap_boxes.py imports pymupdf, which is not in the venv (job
rule: no installs). That was so before this job.

## Random pages and outside checks on 9f02f93

`fuzz-060.json` (engine/dev/fuzz.py, 2.0 processor seconds a page counts as slow):

| set | pages | crashes | slow | slowest page |
|---|---|---|---|---|
| made-up pages (synth, worksheet, random, mutated, 500 each) | 2,000 | 0 | 0 | 0.55 s |
| real state test files (34 files) | 967 | 0 | 0 | 1.21 s (ma2023g10 p54) |
| worksheets (17 files) | 171 | 0 | 1 | 2.48 s (sis-mm5 p6) |
| page pictures before vs after fixing (6 files, PDFium 150 dpi) | 199 | | | all the same |

sis-mm5 p6 was slow before too (050 saw 2.10 s and 2.59 s on the same page). It is not new.

`tagged-check-060.json` (engine/dev/tagged_check.py, all 51 practice files, against origin/next's fixer at 31ce5ac):
0 files with a problem, 13,751 written, 2,287 into existing tags, 0 pages whose content differs from next's fix on
the same readings (the fixer did not change), both untagged files byte-identical to next's fix.

## Dry run

`~/Hackathons/ForgeHacks/.venv/bin/python -m bench.run_frozen --rehearse` (practice files, 10 s, exit 0):

| set (practice stand-in) | labels | right, wording (same-height) | old rule | wrong ok, wording |
|---|---|---|---|---|
| A: MA 2024 grade 10 | 103 | 85 (82.5%) | 85 | 0 |
| B: NY 2023 (DEV-2) | 51 | 32 (62.7%) | 32 | 0 |
| C: DEV-3 | 201 | 167 (83.1%) | 156 | 6 (old rule 4) |

## Reviewers

Three fresh Claude reviewer rounds read the engine diff and hunted for a wrong reading marked sure. Round 1 (on
a7559cd): units in math letters were read as sure; Word's map was trusted for glyphs not in KNOWN. Fixed in 9e2d301.
Round 2: a unit with mixed or slashed math letters got past; the glyph check ran only when the font had no Unicode
table. Fixed in 3b8c482 (7 glyphs added to KNOWN after drawing them, so 13 roots on umsmp-8ch7 stay read). Round 3:
the map says plain letters but the font file names math letters; an unembedded Cambria Math; the name in other
letter case. Fixed in 9f02f93. Every fix has a test that fails on the code before it.

Known limits, not fixed (only seen in made-up files): a font file that itself lies (two characters on one glyph,
a wrong glyph name); the name check reads only the Type0 /BaseFont; other math fonts with no Unicode table (e.g.
STIX Two Math) still trust the map. The one glyph in all practice files that no source confirms is ′ in oh2023g8.
