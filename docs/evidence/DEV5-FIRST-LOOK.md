# DEV-5 first look: a first look on new practice files with AI labels

Run once on 2026-12-23 21:09:47 -0800 on engine commit `9f02f93` (the last commit that changed engine/; the branch was at `96b6fb4`; lane fh9, job 040). `python -m bench.dev5_report` refuses to run again.

- The 149 expressions are AI labels (two separate fresh Claude sessions from page pictures, a third settled the differences; data/LABELS.md, DEV-5). They are not human labels.
- Labels locked first: sha256 `4ece0facd61635fc…` committed in `c3c68dc` at 2026-12-23 21:09:31 -0800. This run started at 2026-12-23 21:09:47 -0800, after the lock. Nobody who labeled saw engine output.
- 50 pages from 16 documents by 6 makers, none of them in DEV-3, DEV-4 or FROZEN C. Seed 20261251, written down before the pages were picked (data/worksheets5.py).
- This number is honest only once. After lane fh4 fixes what this page shows, DEV-5 becomes practice like the rest.

## Default engine (mode `rules`)

Two ways to pair a label with a reading (docs/CONTRACTS.md, decided Dec 23, 2026, before this run): the same-height rule leads (label and reading boxes rebuilt with one letter height, bench/same_height.py, then the 0.50 cut); the old box rule (each box as it is, then the 0.50 cut) is printed beside it. What counts as right is the same in both.

| All DEV-5 | same-height rule, count of 149 | share (95% range) | old box rule, count | share (95% range) |
|---|---:|---|---:|---|
| found | 69 | 46% (22% to 68%) | 65 | 44% (20% to 66%) |
| right, wording allowed | 39 | 26% (5% to 45%) | 39 | 26% (5% to 45%) |
| right, word for word | 39 | 26% (5% to 45%) | 39 | 26% (5% to 45%) |
| can't tell | 30 | 20% (9% to 36%) | 26 | 17% (8% to 33%) |
| wrong but ok | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| missed | 80 | 54% | 84 | 56% |

95% ranges come from redrawing whole documents 2000 times (seed 20261222), so one hard document moves the range a lot.

- Engine readings with no label (same-height rule): 34 (6 on pages the labelers found no math on, 12 on pages with more than 15 expressions). Old rule: 38.

## Written into the file

The fixer (engine/fix.py) wrote 37 of 149 labeled expressions into the PDF as a Formula tag with the words (labels paired by the old box rule). Left out, by reason: not found 84, low_confidence 14, glyph_unused 9, unknown_symbol 3, words_inside_the_math 2.

## By maker program

### InDesign (8 documents: osbc-m8mod3, osbc-m8mod4, siy-gr7a, siy-gr8a, siy-gr9a, sta-2024mlp3, sta-2024p2, sta-2025p2)

| InDesign | same-height rule, count of 100 | share (95% range) | old box rule, count | share (95% range) |
|---|---:|---|---:|---|
| found | 61 | 61% (43% to 77%) | 57 | 57% (36% to 74%) |
| right, wording allowed | 37 | 37% (8% to 55%) | 37 | 37% (8% to 55%) |
| right, word for word | 37 | 37% (8% to 55%) | 37 | 37% (8% to 55%) |
| can't tell | 24 | 24% (11% to 45%) | 20 | 20% (10% to 40%) |
| wrong but ok | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| missed | 39 | 39% | 43 | 43% |

### Prince (3 documents: alfm3, alfm4, alfm5)

| Prince | same-height rule, count of 46 | share (95% range) | old box rule, count | share (95% range) |
|---|---:|---|---:|---|
| found | 6 | 13% (0% to 67%) | 6 | 13% (0% to 67%) |
| right, wording allowed | 1 | 2% (0% to 11%) | 1 | 2% (0% to 11%) |
| right, word for word | 1 | 2% (0% to 11%) | 1 | 2% (0% to 11%) |
| can't tell | 5 | 11% (0% to 56%) | 5 | 11% (0% to 56%) |
| wrong but ok | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| missed | 40 | 87% | 40 | 87% |

### Word (5 documents: im-firstrate, im-partwhole, im-pollygone, im-squirrel, ospi-choice24)

| Word | same-height rule, count of 3 | share (95% range) | old box rule, count | share (95% range) |
|---|---:|---|---:|---|
| found | 2 | 67% (67% to 67%) | 2 | 67% (67% to 67%) |
| right, wording allowed | 1 | 33% (33% to 33%) | 1 | 33% (33% to 33%) |
| right, word for word | 1 | 33% (33% to 33%) | 1 | 33% (33% to 33%) |
| can't tell | 1 | 33% (33% to 33%) | 1 | 33% (33% to 33%) |
| wrong but ok | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| missed | 1 | 33% | 1 | 33% |

## By document (same-height rule)

| document | program | labels | found | right, wording allowed | right | can't tell | missed | wrong but ok |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| alfm3 | Prince | 9 | 6 | 1 | 1 | 5 | 3 | 0 |
| alfm4 | Prince | 7 | 0 | 0 | 0 | 0 | 7 | 0 |
| alfm5 | Prince | 30 | 0 | 0 | 0 | 0 | 30 | 0 |
| im-firstrate | Word | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| im-partwhole | Word | 3 | 2 | 1 | 1 | 1 | 1 | 0 |
| im-pollygone | Word | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| im-squirrel | Word | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| osbc-m8mod3 | InDesign | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| osbc-m8mod4 | InDesign | 25 | 11 | 2 | 2 | 9 | 14 | 0 |
| ospi-choice24 | Word | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| siy-gr7a | InDesign | 10 | 3 | 2 | 2 | 1 | 7 | 0 |
| siy-gr8a | InDesign | 30 | 24 | 18 | 18 | 6 | 6 | 0 |
| siy-gr9a | InDesign | 29 | 17 | 15 | 15 | 2 | 12 | 0 |
| sta-2024mlp3 | InDesign | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| sta-2024p2 | InDesign | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| sta-2025p2 | InDesign | 6 | 6 | 0 | 0 | 6 | 0 | 0 |

## Other mode (`model`), same run

| model | same-height rule, count of 149 | share (95% range) | old box rule, count | share (95% range) |
|---|---:|---|---:|---|
| found | 69 | 46% (22% to 68%) | 65 | 44% (20% to 66%) |
| right, wording allowed | 35 | 23% (1% to 44%) | 35 | 23% (1% to 44%) |
| right, word for word | 35 | 23% (1% to 44%) | 35 | 23% (1% to 44%) |
| can't tell | 34 | 23% (10% to 42%) | 30 | 20% (9% to 37%) |
| wrong but ok | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| wrong but ok, not just wording | 0 | 0% (0% to 0%) | 0 | 0% (0% to 0%) |
| missed | 80 | 54% | 84 | 56% |

Every miss and every wrong but ok is sorted by cause, with a picture, in ~/Hackathons/_data/forge/worksheets5/causes.md (outside git) for lane fh4.

Note added after the run (the numbers above did not change): bench/dev5_report.py still had DEV-4's page name, so this one run wrote
the text above over docs/evidence/DEV4-FIRST-LOOK.md. I copied it here byte for byte, put DEV4-FIRST-LOOK.md back from git
unchanged, and fixed the name in the script. A copy of the page as the run wrote it is kept outside git at ~/Hackathons/private-notes and it matches the top of this page. At the run the working tree was clean (engine/ had no changes; the one commit between the lock and the run, 96b6fb4, changed only bench/dev5_causes.py). The engine was not run again. causes.md also covers every can't tell, not only
misses and wrong but ok.
