# DEV-4 first look: a first look on new practice files with AI labels

Run once on 2026-12-23 14:22:16 -0800 on engine commit `b3c2baa` (lane fh9, job 030). `python -m bench.dev4_report` refuses to run again.

- The 293 expressions are AI labels (two separate fresh Claude sessions from page pictures, a third settled the differences; data/LABELS.md, DEV-4). They are not human labels.
- Labels locked first: sha256 `7507a397ea3aab99…` committed in `b3c2baa` at 2026-12-23 14:22:08 -0800. This run started at 2026-12-23 14:22:16 -0800, after the lock. Nobody who labeled saw engine output.
- 40 pages from 12 documents by 7 makers, none of them in DEV-3 or FROZEN C. Seed 20261241, written down before the pages were picked (data/worksheets4.py).
- This number is honest only once. After lane fh4 fixes what this page shows, DEV-4 becomes practice like the rest.

## Default engine (mode `rules`)

| All DEV-4 | count of 293 | share (95% range) |
|---|---:|---|
| found | 154 | 53% (26% to 80%) |
| right, wording allowed | 110 | 38% (16% to 60%) |
| right, word for word | 110 | 38% (16% to 60%) |
| can't tell | 43 | 15% (3% to 29%) |
| wrong but ok | 1 | 0% (0% to 1%) |
| wrong but ok, not just wording | 1 | 0% (0% to 1%) |
| missed | 139 | 47% |

95% ranges come from redrawing whole documents 2000 times (seed 20261222), so one hard document moves the range a lot.

- Engine readings with no label: 361 (11 on pages the labelers found no math on, 322 on pages with more than 15 expressions).

## Written into the file

The fixer (engine/fix.py) wrote 90 of 293 labeled expressions into the PDF as a Formula tag with the words. Left out, by reason: not found 139, glyph_unused 19, low_confidence 15, tag_kind_not_known 12, unknown_symbol 9, words_inside_the_math 9.

## By maker program

### InDesign (1 documents: tea-fluency6)

| InDesign | count of 45 | share (95% range) |
|---|---:|---|
| found | 36 | 80% (80% to 80%) |
| right, wording allowed | 36 | 80% (80% to 80%) |
| right, word for word | 36 | 80% (80% to 80%) |
| can't tell | 0 | 0% (0% to 0%) |
| wrong but ok | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) |
| missed | 9 | 20% |

### LaTeX (4 documents: otu-fractions, otu-ratios, yorgey-fibonacci, yorgey-figurate)

| LaTeX | count of 64 | share (95% range) |
|---|---:|---|
| found | 53 | 83% (67% to 100%) |
| right, wording allowed | 40 | 62% (44% to 69%) |
| right, word for word | 40 | 62% (44% to 69%) |
| can't tell | 12 | 19% (0% to 44%) |
| wrong but ok | 1 | 2% (0% to 11%) |
| wrong but ok, not just wording | 1 | 2% (0% to 11%) |
| missed | 11 | 17% |

### Prince (1 documents: im-summer6)

| Prince | count of 8 | share (95% range) |
|---|---:|---|
| found | 0 | 0% (0% to 0%) |
| right, wording allowed | 0 | 0% (0% to 0%) |
| right, word for word | 0 | 0% (0% to 0%) |
| can't tell | 0 | 0% (0% to 0%) |
| wrong but ok | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) |
| missed | 8 | 100% |

### Word (6 documents: kpu-decimals, kpu-fractions, map-percent, map-soup, wmcs-algebra, wmcs-integers)

| Word | count of 176 | share (95% range) |
|---|---:|---|
| found | 65 | 37% (6% to 82%) |
| right, wording allowed | 34 | 19% (0% to 44%) |
| right, word for word | 34 | 19% (0% to 44%) |
| can't tell | 31 | 18% (1% to 40%) |
| wrong but ok | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) |
| missed | 111 | 63% |

## By document

| document | program | labels | found | right, wording allowed | right | can't tell | missed | wrong but ok |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| im-summer6 | Prince | 8 | 0 | 0 | 0 | 0 | 8 | 0 |
| kpu-decimals | Word | 30 | 12 | 12 | 12 | 0 | 18 | 0 |
| kpu-fractions | Word | 45 | 45 | 22 | 22 | 23 | 0 | 0 |
| map-percent | Word | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| map-soup | Word | 8 | 0 | 0 | 0 | 0 | 8 | 0 |
| otu-fractions | LaTeX | 32 | 29 | 21 | 21 | 8 | 3 | 0 |
| otu-ratios | LaTeX | 23 | 15 | 15 | 15 | 0 | 8 | 0 |
| tea-fluency6 | InDesign | 45 | 36 | 36 | 36 | 0 | 9 | 0 |
| wmcs-algebra | Word | 45 | 1 | 0 | 0 | 1 | 44 | 0 |
| wmcs-integers | Word | 48 | 7 | 0 | 0 | 7 | 41 | 0 |
| yorgey-fibonacci | LaTeX | 8 | 8 | 3 | 3 | 4 | 0 | 1 |
| yorgey-figurate | LaTeX | 1 | 1 | 1 | 1 | 0 | 0 | 0 |

## Other mode (`model`), same run

| model | count of 293 | share (95% range) |
|---|---:|---|
| found | 154 | 53% (26% to 80%) |
| right, wording allowed | 104 | 35% (14% to 57%) |
| right, word for word | 104 | 35% (14% to 57%) |
| can't tell | 50 | 17% (5% to 32%) |
| wrong but ok | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) |
| missed | 139 | 47% |

Every miss and every wrong but ok is sorted by cause, with a picture, in ~/Hackathons/_data/forge/worksheets4/causes.md (outside git) for lane fh4.
