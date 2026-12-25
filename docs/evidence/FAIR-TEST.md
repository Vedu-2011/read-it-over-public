# Fair test: the app, two simple baselines, and plain Claude on the locked final test

**Plain Claude reads more of the math than my app does, on every set.** It was asked once, on December 25, 2026, with the
same request as in the practice comparison. All 208 answers came back, for $2.28.

## What it shows

- **Claude wins.** From a picture of the page, with the final test's own wording list, Claude gets 305 of 328 in set A,
  61 of 72 in set B and 155 of 208 in set C. The app gets 228, 4 and 88. Claude reads pages where the PDF stores no text at the spot, and the app can't.
- **What Claude doesn't do here** is put the words into the PDF. That is the app's job, on the reader's own computer, with nothing uploaded.

- **Set A is the fair comparison**, because its answer key is the publisher's own. The app gets 228 of 328 right (69.5%).
  With its trained finder off it gets 127 (38.7%). Reading the stored text in order gets 71 (21.6%), even though that
  baseline was given the box around each piece of math.
- **The trained finder does most of its work on equations.** In set A it takes them from 29 to 97 of 168. For fractions,
  mixed numbers and powers the count is the same with it on or off. Pieces of kind "other" go from 0 to 33 of 37.
- **Where the app wins:** fractions and mixed numbers. In set A it gets 73 of 82 fractions and all 19 mixed numbers. Stored
  text order gets none of either: a stacked fraction has no stored letter for its bar, so nothing in that text says "over".
- **Where it loses:** in set A, powers (6 of 19; 7 of the 13 misses are the wording gap below), roots (0 of 3) and equations (97 of 168). In set B it gets almost
  nothing (4 of 72).
- **In sets B and C the app is not shown to beat stored text order.** In set B the baseline is one ahead (5 against 4). In
  set C the app is ahead by 2.9 to 3.8 points, but the range runs from well below zero to well above it. The baseline had
  the boxes and the app had to find the math itself.
- **Why the app misses:** 100 of its misses, sorted by cause, are in [WHY-IT-MISSES.md](WHY-IT-MISSES.md).
- **A gap in the rule, found after the run.** The rule does not count the sign π as "pi", or a power that the key spells
  "begin ... end". The rule and the scores stay as they were. The last table on this page shows what the gap changes: in
  set A the app would have 236, not 228. In set B it helps the baseline and not the app (14 against 4). All
  nine extra pieces are on one page, where the app read nothing.

## How it was scored

- One run. The scorer was on GitHub and logged in [bench/RUNS.md](../../bench/RUNS.md) before any score existed.
- "Right" means that the words of a label are found among the words given for the same page, by the matching rule from the
  practice comparison ([PLAIN-AI.md](PLAIN-AI.md)), unchanged. The app rows and the Claude rows use the same rule.
- There are two tables per set. The second first applies the final test's own wording list to the labels and to every row:
  "negative" counts as "minus", and "three times open parenthesis" as "three open parenthesis". A reviewer pointed out
  before scoring that some answer keys use words the request tells Claude not to use. Both tables were fixed before the run.
- The app rows use the answers saved on Dec 24. The row "trained finder off" is the same locked engine with one setting
  changed. It was run once for this page, and nothing was chosen from it.
- "Stored text order" takes the characters under each label's own box in the order the PDF stores them. It was **given the
  box**, which helps it: it never has to find the math. Each label is matched only against the text in its own box.
- The answer key was taken out of every PDF (Alt and ActualText) before the stored text row was made. The same is done
  before Claude is shown anything.
- The 95% ranges come from redrawing whole documents 2,000 times, seed 20261222. Sets are never added together.

## Limits

- **The keys of sets B and C were written by AI** (Claude and Codex), so they may favour Claude.
- **The app's number here can differ from the 68.0% on set A in the [final report](frozen/REPORT.txt).** That report matches
  boxes; this page matches words on a page. 68.0% stays the headline.
- The rule is generous to everybody. A label counts as right when its words sit inside a longer answer, and one long answer
  can satisfy several labels.
- The rule shows which labels were hit, not which answers were wrong. So this page gives no "wrong" rate for any row,
  Claude included.
- The "can't tell" column counts different things. For the app and Claude it is how many answers on these pages say so. For
  stored text order it is how many pieces have no stored text under their box.
- These tests are public, so Claude may have seen them before. It is one run, one request, one model.

## How the Claude rows were filled

This needs the `anthropic` package and an `ANTHROPIC_API_KEY`. The cap counts per FOLDER, so keep using the same one.

    python -m bench.fair_test ask --dry                        # counts pages and calls, costs nothing
    python -m bench.fair_test ask --out FOLDER --cap 5         # FOLDER outside git
    python -m bench.fair_test score --claude FOLDER --write    # writes the rows below

## The numbers

<!-- numbers from bench/fair_test.py: start -->

### Set A: Massachusetts 2025 state tests, publisher's own spoken text

328 pieces of math on 66 pages of 7 documents.

With the practice rule:

| Who | Right | Share | 95% range | App minus this row, points (95% range) | Says "can't tell" |
|---|---|---|---|---|---|
| Read It Over | 228 of 328 | 69.5% | 61.4% to 79.6% |  | 37 |
| Plain Claude, page picture | 305 of 328 | 93.0% | 91.1% to 94.8% | -23.5 (-30.7 to -14.0) | 0 |
| Plain Claude, page text | 292 of 328 | 89.0% | 82.0% to 94.1% | -19.5 (-24.3 to -12.1) | 21 |
| Read It Over, trained finder off | 127 of 328 | 38.7% | 27.4% to 52.1% | +30.8 (+22.4 to +38.8) | 23 |
| Stored text order, given the box | 71 of 328 | 21.6% | 14.7% to 31.3% | +47.9 (+38.1 to +57.7) | 0 |

Right, by kind:

| Who | fraction (82) | mixed number (19) | exponent (19) | root (3) | equation (168) | other (37) |
|---|---|---|---|---|---|---|
| Read It Over | 73 | 19 | 6 | 0 | 97 | 33 |
| Plain Claude, page picture | 81 | 19 | 17 | 1 | 150 | 37 |
| Plain Claude, page text | 80 | 19 | 17 | 0 | 139 | 37 |
| Read It Over, trained finder off | 73 | 19 | 6 | 0 | 29 | 0 |
| Stored text order, given the box | 0 | 0 | 0 | 0 | 49 | 22 |

With the final test's own wording list:

| Who | Right | Share | 95% range | App minus this row, points (95% range) | Says "can't tell" |
|---|---|---|---|---|---|
| Read It Over | 228 of 328 | 69.5% | 61.4% to 79.6% |  | 37 |
| Plain Claude, page picture | 305 of 328 | 93.0% | 91.1% to 94.8% | -23.5 (-30.7 to -14.0) | 0 |
| Plain Claude, page text | 292 of 328 | 89.0% | 82.0% to 94.1% | -19.5 (-24.3 to -12.1) | 21 |
| Read It Over, trained finder off | 127 of 328 | 38.7% | 27.4% to 52.1% | +30.8 (+22.4 to +38.8) | 23 |
| Stored text order, given the box | 71 of 328 | 21.6% | 14.7% to 31.3% | +47.9 (+38.1 to +57.7) | 0 |

Right, by kind:

| Who | fraction (82) | mixed number (19) | exponent (19) | root (3) | equation (168) | other (37) |
|---|---|---|---|---|---|---|
| Read It Over | 73 | 19 | 6 | 0 | 97 | 33 |
| Plain Claude, page picture | 81 | 19 | 17 | 1 | 150 | 37 |
| Plain Claude, page text | 80 | 19 | 17 | 0 | 139 | 37 |
| Read It Over, trained finder off | 73 | 19 | 6 | 0 | 29 | 0 |
| Stored text order, given the box | 0 | 0 | 0 | 0 | 49 | 22 |

### Set B: New York 2024-25, Oklahoma and Core Knowledge, AI labels

72 pieces of math on 15 pages of 12 documents.

With the practice rule:

| Who | Right | Share | 95% range | App minus this row, points (95% range) | Says "can't tell" |
|---|---|---|---|---|---|
| Read It Over | 4 of 72 | 5.6% | 0.0% to 18.2% |  | 2 |
| Plain Claude, page picture | 48 of 72 | 66.7% | 53.5% to 90.9% | -61.1 (-88.6 to -46.9) | 0 |
| Plain Claude, page text | 14 of 72 | 19.4% | 0.0% to 59.2% | -13.9 (-48.0 to +11.4) | 42 |
| Read It Over, trained finder off | 2 of 72 | 2.8% | 0.0% to 8.5% | +2.8 (+0.0 to +14.3) | 1 |
| Stored text order, given the box | 5 of 72 | 6.9% | 0.0% to 15.8% | -1.4 (-7.5 to +8.5) | 49 |

Right, by kind:

| Who | fraction (15) | mixed number (4) | exponent (2) | equation (10) | other (41) |
|---|---|---|---|---|---|
| Read It Over | 0 | 0 | 0 | 2 | 2 |
| Plain Claude, page picture | 13 | 4 | 1 | 9 | 21 |
| Plain Claude, page text | 0 | 0 | 1 | 4 | 9 |
| Read It Over, trained finder off | 0 | 0 | 0 | 2 | 0 |
| Stored text order, given the box | 0 | 0 | 0 | 0 | 5 |

With the final test's own wording list:

| Who | Right | Share | 95% range | App minus this row, points (95% range) | Says "can't tell" |
|---|---|---|---|---|---|
| Read It Over | 4 of 72 | 5.6% | 0.0% to 18.2% |  | 2 |
| Plain Claude, page picture | 61 of 72 | 84.7% | 75.5% to 100.0% | -79.2 (-100.0 to -58.5) | 0 |
| Plain Claude, page text | 14 of 72 | 19.4% | 0.0% to 59.2% | -13.9 (-48.0 to +11.4) | 42 |
| Read It Over, trained finder off | 2 of 72 | 2.8% | 0.0% to 8.5% | +2.8 (+0.0 to +14.3) | 1 |
| Stored text order, given the box | 5 of 72 | 6.9% | 0.0% to 15.8% | -1.4 (-7.5 to +8.5) | 49 |

Right, by kind:

| Who | fraction (15) | mixed number (4) | exponent (2) | equation (10) | other (41) |
|---|---|---|---|---|---|
| Read It Over | 0 | 0 | 0 | 2 | 2 |
| Plain Claude, page picture | 15 | 4 | 2 | 10 | 30 |
| Plain Claude, page text | 0 | 0 | 1 | 4 | 9 |
| Read It Over, trained finder off | 0 | 0 | 0 | 2 | 0 |
| Stored text order, given the box | 0 | 0 | 0 | 0 | 5 |

### Set C: real worksheets, AI labels

208 pieces of math on 23 pages of 12 documents.

With the practice rule:

| Who | Right | Share | 95% range | App minus this row, points (95% range) | Says "can't tell" |
|---|---|---|---|---|---|
| Read It Over | 65 of 208 | 31.2% | 18.2% to 41.8% |  | 139 |
| Plain Claude, page picture | 102 of 208 | 49.0% | 31.8% to 66.2% | -17.8 (-34.7 to -4.6) | 0 |
| Plain Claude, page text | 102 of 208 | 49.0% | 31.3% to 66.8% | -17.8 (-34.8 to -4.2) | 5 |
| Read It Over, trained finder off | 20 of 208 | 9.6% | 1.2% to 19.7% | +21.6 (+11.3 to +32.1) | 45 |
| Stored text order, given the box | 57 of 208 | 27.4% | 16.5% to 42.0% | +3.8 (-16.0 to +20.0) | 0 |

Right, by kind:

| Who | fraction (2) | mixed number (6) | exponent (11) | equation (118) | other (71) |
|---|---|---|---|---|---|
| Read It Over | 1 | 3 | 3 | 40 | 18 |
| Plain Claude, page picture | 0 | 6 | 6 | 74 | 16 |
| Plain Claude, page text | 0 | 6 | 6 | 74 | 16 |
| Read It Over, trained finder off | 1 | 3 | 3 | 13 | 0 |
| Stored text order, given the box | 0 | 0 | 0 | 36 | 21 |

With the final test's own wording list:

| Who | Right | Share | 95% range | App minus this row, points (95% range) | Says "can't tell" |
|---|---|---|---|---|---|
| Read It Over | 88 of 208 | 42.3% | 26.2% to 55.6% |  | 139 |
| Plain Claude, page picture | 155 of 208 | 74.5% | 63.8% to 85.0% | -32.2 (-54.7 to -16.5) | 0 |
| Plain Claude, page text | 152 of 208 | 73.1% | 60.1% to 85.6% | -30.8 (-53.8 to -12.7) | 5 |
| Read It Over, trained finder off | 26 of 208 | 12.5% | 1.2% to 27.5% | +29.8 (+17.7 to +41.2) | 45 |
| Stored text order, given the box | 82 of 208 | 39.4% | 23.6% to 58.4% | +2.9 (-29.8 to +30.5) | 0 |

Right, by kind:

| Who | fraction (2) | mixed number (6) | exponent (11) | equation (118) | other (71) |
|---|---|---|---|---|---|
| Read It Over | 1 | 3 | 7 | 49 | 28 |
| Plain Claude, page picture | 0 | 6 | 10 | 100 | 39 |
| Plain Claude, page text | 0 | 6 | 10 | 97 | 39 |
| Read It Over, trained finder off | 1 | 3 | 7 | 15 | 0 |
| Stored text order, given the box | 0 | 0 | 0 | 48 | 34 |

### Found after the run (not the score)

The same answers with two more wordings counted as equal: the sign π as "pi", and a power that the key spells "begin ... end". I saw both only when I read the misses. In brackets: the score with the final test's own wording list.

| Who | Set A (328) | Set B (72) | Set C (208) |
|---|---|---|---|
| Read It Over | 236 (228) | 4 (4) | 88 (88) |
| Plain Claude, page picture | 307 (305) | 61 (61) | 155 (155) |
| Plain Claude, page text | 294 (292) | 14 (14) | 152 (152) |
| Read It Over, trained finder off | 134 (127) | 2 (2) | 26 (26) |
| Stored text order, given the box | 72 (71) | 14 (5) | 82 (82) |

Claude: claude-opus-5-6, effort medium. Counted as nothing found: 0 answers that were unusable three times, 0 that never came. Spent: $2.28.

<!-- numbers from bench/fair_test.py: end -->
