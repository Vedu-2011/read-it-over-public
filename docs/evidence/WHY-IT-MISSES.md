# Why the app misses

**Sorted by AI after the test.** Claude looked at a picture of each piece, the app's saved answer and the letters stored in
the file, and gave each piece one main cause. No person has checked the sorting yet.

**What I changed: nothing. The engine was locked, and it stays locked for this test.**

## What was sorted

In sets A and C, 227 pieces of math were missed, held back as "can't tell", or answered wrong by the
[final report's](frozen/REPORT.txt) box rule. I drew 100 of them with a fixed seed (20261222): 44 from set A (Massachusetts
state tests) and 56 from set C (real worksheets). These counts describe those 100, not every page a teacher may have.

## The causes

| Cause | Set A | Set C | Together |
|---|---|---|---|
| Read right, but held back by its own check | 5 | 16 | 21 |
| Drawn as shapes, so the file has no visible letters | 22 | 0 | 22 |
| A sign the app's font reader could not name | 0 | 16 | 16 |
| Cut in the wrong place | 3 | 13 | 16 |
| The finder skipped it | 3 | 9 | 12 |
| Read right, but the key words it another way | 7 | 0 | 7 |
| Read right, but the key's box does not fit the math | 3 | 1 | 4 |
| A layout the app has no words for | 1 | 1 | 2 |
| **All** | **44** | **56** | **100** |

**Second opinion:** a fresh Claude sorted 30 of the 100 again without seeing the first answers. The two agreed on 29 of 30.
Both are Claude, so they can share a blind spot. A later reviewer found one more mistake in my sorting (a dropped unit,
not among those 30), and I moved that piece from "held back" to "cut".

## What the causes mean

- **Read right, but held back (21).** The app had the right words and still said "can't tell". A blind student would not hear
  a wrong answer, but would not hear this one either. The saved answers do not say which check failed. Example: `y = 3x + 2`
  on a practice page. [1]
- **Drawn as shapes (22, all equations on Massachusetts formula sheets).** The formulas are outlines, like a picture. A typed
  copy sits behind them, but it is invisible and has mistakes in it. The app does not trust invisible text.
- **A sign it could not name (16, all in the Utah Grade 7 workbooks).** The app saw a sign on the page but its font reader found
  no character for it. In all 16 pieces it is a minus or a division sign. Example: `12 ÷ (−4)`. [2] Another free PDF reader
  (pdfminer) does get these signs from the same files, so this looks fixable.
- **Cut in the wrong place (16).** The app read only a part, or split one piece into two. The cuts fell at things like
  a word, an "x" or a dot used as a times sign, or a power after a bracket. Example: `S = 500 billion` was read as "s equals five hundred". It
  was held back, not said as an answer. [3]
- **The finder skipped it (12).** The letters are there, and nothing was read. Most have no equals sign. Example:
  `135x95 - 10x25 - 25x25`. [4]
- **Read right, but the key words it another way (7, Massachusetts: 6 powers, 1 other).** The app gives the sign π where the
  key says "pi", or the key spells a power in an unusual way. These were counted as wrong. They are not reading mistakes.
- **Read right, but the key's box does not fit (4).** The key's box covers only part of the math, or reaches into the next
  line, so the two were not paired. Example: `5 + √q = 3`. [5]
- **No words for the layout (2).** The set C one is a long sum with three dots in the middle.

So in 32 of the 100 the app had the right words: 21 it kept to itself, and 11 it said but got no credit for in the final
report. The only pieces in this sample marked "wrong" are the 7 with the wording gap. The rest were missed or held back.

## The wording gap also touches the fair test

[FAIR-TEST.md](FAIR-TEST.md) uses a matching rule that was fixed before the run, and it stays fixed. Its last table shows what
these two wording gaps would change, for every row. In set A the app goes from 228 to 236 of 328, and its powers from 6 to
13 of 19. In set B it helps the simple baseline and not the app: stored text order goes from 5 to 14 of 72, and the app
stays at 4. All nine of those extra pieces are on one page, where the app read nothing.

## Set B: how much has no letters at all

By script: **48 of the 72 pieces in set B have no stored character under the key's box.** There the math is drawn or is a
picture, so a reader that needs stored letters cannot read it. Set B was not sorted by cause.
([FAIR-TEST.md](FAIR-TEST.md) says 49, because it uses the baseline's stricter edge rule: one more piece has a single
character sitting on the edge of the box.)

## Sources of the examples

1. Utah Middle School Math Project, [Grade 8 chapter 3 student workbook](https://www.uen.org/emedia/resources/MSM/8Ch3Student_Workbook.pdf), page 78, CC BY.
2. Utah Middle School Math Project, [Grade 7 chapter 2 student workbook](https://www.uen.org/emedia/resources/MSM/7Ch2Student_Workbook.pdf), page 65, CC BY.
3. NASA Space Math, [grades 6-7, 2page18](https://science.gsfc.nasa.gov/attic/spacemath.gsfc.nasa.gov/Grade67/2page18.pdf), page 1, public domain.
4. NASA Space Math, [grades 3-5, Page7](https://science.gsfc.nasa.gov/attic/spacemath.gsfc.nasa.gov/Grade35/Page7.pdf), page 2, public domain.
5. [ORCCA, edition 2, part 2](https://spot.pcc.edu/math/orcca/ed2/pdf/orcca-edition2-part2.pdf), page 113, CC BY 4.0.

Massachusetts test pages are not quoted here, only counted.

## Run it again

    python -m bench.fair_test misses --out FOLDER    # the same 100 pieces, with pictures; FOLDER outside git
    python -m bench.fair_test causes --out FOLDER    # counts the causes and the second opinion
