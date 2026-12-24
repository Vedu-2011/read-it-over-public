# Real worksheets (DEV-3): how the engine reads classroom files

Rebuild: `~/Hackathons/ForgeHacks/.venv/bin/python -m bench.worksheets_report` (about two minutes). It writes this file, `worksheets.json` and the pictures in `worksheets/`.

**This is DEV-3, a practice set. It is not a test result.** I looked at these numbers and may tune against them.
FROZEN C, the other half of the same worksheet collection, is never run here (the script refuses its documents).

- 17 openly licensed worksheet and lesson PDFs, split by document from FROZEN C with a fixed seed (data/worksheets.csv has links, licenses, makers and sha256).
- 40 pages picked by seed; 17 of them have no math I would label (they test false alarms) and 4 have more than 15 expressions, so only the first 15 are labelled.
- 201 expressions, **AI labels, not human labels**: one Claude session labelled them from page pictures only, before the engine ran on them. Rules: data/LABELS.md. DEV-3 has one AI labeler; FROZEN C has two plus a settler.
- Engine: `engine.read(..., fraction_style="over")`, default finder, both modes. A reading counts as found when its box overlaps a label box by at least half (bench.score.match_readings).
- 95% intervals redraw whole documents (2000 draws, seed 20261222), so one long document cannot make them look tighter than they are.

## Result over all 201 labels

Each cell is a share of all labelled expressions, with the document-grouped 95% interval.

| | Engine, rules (the app's default) | Engine, trained model |
|---|---:|---:|
| Found (a reading sits on the label) | 55% (34% to 74%) | 55% (34% to 74%) |
| Right, exact words after the scorer's normaliser | 22% (10% to 37%) | 16% (7% to 30%) |
| Right, also allowing wording-only differences (see below) | 29% (16% to 44%) | 23% (12% to 38%) |
| Wrong but status ok, all | 9% (3% to 17%) | 7% (1% to 15%) |
| Wrong but status ok, real errors (not wording) | 2% (0% to 5%) | 0% (0% to 1%) |
| Can't tell | 24% (11% to 36%) | 32% (16% to 46%) |
| Right, share of the ones it answered | 71% (46% to 89%) | 70% (44% to 93%) |
| Counts: found / right / wrong ok / can't tell / missed | 111 / 45 / 18 / 48 / 90 | 111 / 33 / 14 / 64 / 90 |
| Readings that match no label: on pages with no math / on capped pages / elsewhere | 0 / 91 / 31 | 0 / 91 / 31 |

The official scorer (`bench.score.score`, same seed) on the same readings:

| | accuracy on answered | coverage | wrong with confidence at least 0.9 |
|---|---:|---:|---:|
| Engine, rules (the app's default) | 71% (46% to 89%) | 31% (18% to 46%) | 18 |
| Engine, trained model | 70% (44% to 93%) | 23% (12% to 38%) | 14 |

"Wording-only" uses engine/dev/wording.py plus two rules I added after seeing this output, applied to labels and engine alike: "times open parenthesis" = "open parenthesis", and "negative"/"positive" = "minus"/"plus". The DEV-3 labeler said "three times open parenthesis" and "negative two" where the page prints 3(...) and -2; the contract's spoken style says "minus" and adds no "times". So the strict row is harsher than the engine deserves, and the wording row is the fairer read. Both are shown.
"Elsewhere" readings can be real math the labeling rule leaves out (bare numbers in a table, figure labels) or real false alarms; I did not sort them by eye.

## By document, default engine (rules)

| Document | Publisher | Made with | Pages | Labels | Found | Right | Right, wording allowed | Wrong ok, real | Can't tell | Missed |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| amsi-decimals | AMSI TIMES project | InDesign | 2 | 10 | 9 | 7 | 7 | 0 | 2 | 1 |
| amsi-fractions | AMSI TIMES project | InDesign | 2 | 6 | 6 | 4 | 4 | 0 | 2 | 0 |
| amsi-lineq | AMSI TIMES project | InDesign | 3 | 13 | 10 | 7 | 8 | 0 | 2 | 3 |
| amsi-percent | AMSI TIMES project | InDesign | 3 | 24 | 18 | 11 | 11 | 1 | 6 | 6 |
| orcca-p1 | Portland Community College (ORCCA) | LaTeX (XeTeX) | 3 | 29 | 0 | 0 | 0 | 0 | 0 | 29 |
| sis-em1 | US Census Bureau Statistics in Schools | InDesign | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| sis-em7 | US Census Bureau Statistics in Schools | InDesign | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 3 |
| sis-hm4 | US Census Bureau Statistics in Schools | InDesign | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| sis-mm5 | US Census Bureau Statistics in Schools | InDesign | 2 | 10 | 0 | 0 | 0 | 0 | 0 | 10 |
| sm35-4p50 | NASA Space Math | Word | 2 | 3 | 0 | 0 | 0 | 0 | 0 | 3 |
| sm35-5p23 | NASA Space Math | Word | 2 | 7 | 2 | 0 | 0 | 2 | 0 | 5 |
| sm35-p9 | NASA Space Math | Word | 2 | 15 | 15 | 0 | 6 | 0 | 9 | 0 |
| sm67-7p76 | NASA Space Math | Word | 2 | 11 | 1 | 0 | 0 | 1 | 0 | 10 |
| umsmp-6ch6 | Utah Middle School Math Project (UEN) | Word | 2 | 15 | 11 | 8 | 9 | 0 | 2 | 4 |
| umsmp-8ch1 | Utah Middle School Math Project (UEN) | Word | 3 | 8 | 7 | 2 | 6 | 0 | 1 | 1 |
| umsmp-8ch7 | Utah Middle School Math Project (UEN) | Word | 2 | 19 | 16 | 4 | 4 | 0 | 12 | 3 |
| wallace-algebra | Tyler Wallace (Open Course Library) | TeXmacs | 2 | 28 | 16 | 2 | 3 | 1 | 12 | 12 |

## Where it finds nothing

With the default engine, 4 documents with labelled math get no reading on any label: orcca-p1, sis-em7, sis-mm5, sm35-4p50. I checked one possible cause (below) and did not look into the others; this is a lead for lane fh1.

Labels whose box holds a glyph that the engine's glyph reader (engine.glyphs) returns with no character. On orcca-p1 these are TeX Euler fonts (EURM10, EUFM10, EURM7) embedded as Type1 with no ToUnicode map and no /Encoding entry, so the characters live only in the embedded font's own encoding. pdfminer reads that encoding and returns characters for them, not always the right ones (it gives "(0;30" for the printed "(0, 30)"); the engine returns none. Falling back to the font's built-in encoding is the lead for lane fh1. I checked this on orcca-p1 page 219 only.

| Document | Labels with such a glyph | Labels |
|---|---:|---:|
| orcca-p1 | 27 | 29 |

## The 10 worst cases (default engine)

Ranked: real wrong-with-ok first (most confident first), then hard kinds (fraction, mixed number, power, root) it missed, then hard kinds it could not tell, then any kind; misses and can't tells show at most one per page. Green box = AI label, red box = the engine's reading.

1. amsi-percent page 5, equation. AI label: "forty five and one half percent equals forty five and one half over one hundred equals ninety one over two hundred". Engine said: "forty five and one over two percent equals begin fraction forty five to the power of one over two end power over one hundred end fraction equals ninety one over two hundred" (confidence 0.9).

   (The picture for case 1 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

2. sm35-5p23 page 2, equation. AI label: "six thousand three hundred seventy eight over one thousand seven hundred thirty seven equals three point seven". Engine said: "one minus six thousand three hundred seventy eight divided by one thousand seven hundred thirty seven equals three point seven" (confidence 0.9).

   (The picture for case 2 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

3. sm35-5p23 page 2, equation. AI label: "three hundred eighty four thousand over six thousand three hundred seventy eight equals sixty point two". Engine said: "four minus three hundred eighty four thousand divided by six thousand three hundred seventy eight equals sixty point two" (confidence 0.9).

   (The picture for case 3 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

4. sm67-7p76 page 2, equation. AI label: "eighty eight over zero point four equals two hundred twenty". Engine said: "eighty eight divided by zero point four equals two hundred twenty" (confidence 0.9).

   (The picture for case 4 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

5. wallace-algebra page 391, equation. AI label: "y open parenthesis x close parenthesis equals x over x squared minus twenty five". Engine said: "ten y open parenthesis x close parenthesis equals begin fraction x over x squared minus twenty five end fraction" (confidence 0.9).

   (The picture for case 5 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

6. amsi-percent page 6, mixed number. AI label: "five and one seventh percent". Engine said: nothing (not found).

   (The picture for case 6 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

7. sis-em7 page 3, fraction. AI label: "blank over fifty". Engine said: nothing (not found).

   (The picture for case 7 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

8. amsi-percent page 5, fraction. AI label: "one half". Engine said: nothing (not found).

   (The picture for case 8 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

9. umsmp-6ch6 page 124, fraction. AI label: "t over s". Engine said: can't tell (low_confidence).

   (The picture for case 9 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

10. sm35-4p50 page 2, equation. AI label: "six point zero meters over one hundred forty four millimeters equals six hundred centimeters over one hundred forty four millimeters equals four point two centimeters per millimeter". Engine said: nothing (not found).

   (The picture for case 10 came from this older run and was replaced by the newer run; see ../WORKSHEETS.md.)

## Wrong with status ok: the list for lane fh1

Every case where the engine said ok and the words differ from the AI label. "Wording only" = yes means the difference goes away under the wording rules above.

| Mode | Document | Page | Label id | Kind | AI label | Engine | Confidence | Wording only |
|---|---|---:|---|---|---|---|---:|---|
| rules | umsmp-8ch1 | 60 | p60-e3 | equation | three times open parenthesis four x minus one close parenthesis equals two times open parenthesis five x minus seven close parenthesis | three open parenthesis four x minus one close parenthesis equals two open parenthesis five x minus seven close parenthesis | 0.9 | yes |
| rules | umsmp-8ch1 | 60 | p60-e4 | equation | three x plus ten plus two x equals two times open parenthesis x plus eight close parenthesis | three x plus ten plus two x equals two open parenthesis x plus eight close parenthesis | 0.9 | yes |
| rules | umsmp-8ch1 | 60 | p60-e5 | equation | two times open parenthesis x plus eight close parenthesis equals two times open parenthesis two x plus one close parenthesis | two open parenthesis x plus eight close parenthesis equals two open parenthesis two x plus one close parenthesis | 0.9 | yes |
| rules | umsmp-8ch1 | 60 | p60-e6 | equation | four times open parenthesis x plus three close parenthesis equals x plus twenty six plus x | four open parenthesis x plus three close parenthesis equals x plus twenty six plus x | 0.9 | yes |
| rules | sm35-5p23 | 2 | p2-e1 | equation | six thousand three hundred seventy eight over one thousand seven hundred thirty seven equals three point seven | one minus six thousand three hundred seventy eight divided by one thousand seven hundred thirty seven equals three point seven | 0.9 | no |
| rules | sm35-5p23 | 2 | p2-e2 | equation | three hundred eighty four thousand over six thousand three hundred seventy eight equals sixty point two | four minus three hundred eighty four thousand divided by six thousand three hundred seventy eight equals sixty point two | 0.9 | no |
| rules | wallace-algebra | 391 | p391-e13 | equation | y open parenthesis x close parenthesis equals x over x squared minus twenty five | ten y open parenthesis x close parenthesis equals begin fraction x over x squared minus twenty five end fraction | 0.9 | no |
| rules | amsi-lineq | 12 | p12-e1 | equation | two times open parenthesis two x minus one close parenthesis equals open parenthesis x plus one close parenthesis plus three times open parenthesis x minus one close parenthesis | two open parenthesis two x minus one close parenthesis equals open parenthesis x plus one close parenthesis plus three open parenthesis x minus one close parenthesis | 0.9 | yes |
| rules | umsmp-6ch6 | 124 | p124-e9 | other | s times open parenthesis r minus t close parenthesis | s open parenthesis r minus t close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e1 | other | negative two times open parenthesis negative five plus three close parenthesis | minus two open parenthesis minus five plus three close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e2 | other | negative four times open parenthesis three minus one close parenthesis | minus four open parenthesis three minus one close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e4 | other | negative three times open parenthesis negative five plus two close parenthesis plus open parenthesis negative four plus three close parenthesis | minus three open parenthesis minus five plus two close parenthesis plus open parenthesis minus four plus three close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e6 | other | negative four times open parenthesis seven minus three close parenthesis plus open parenthesis eight minus three close parenthesis | minus four open parenthesis seven minus three close parenthesis plus open parenthesis eight minus three close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e8 | other | negative three times open parenthesis negative twelve plus nine close parenthesis | minus three open parenthesis minus twelve plus nine close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e14 | other | negative two times open parenthesis negative three plus two minus five minus six close parenthesis plus two minus two times open parenthesis positive twenty six close parenthesis | minus two open parenthesis minus three plus two minus five minus six close parenthesis plus two minus two open parenthesis plus twenty six close parenthesis | 0.9 | yes |
| rules | sm67-7p76 | 2 | p2-e10 | equation | eighty eight over zero point four equals two hundred twenty | eighty eight divided by zero point four equals two hundred twenty | 0.9 | no |
| rules | wallace-algebra | 450 | p450-e5 | equation | y plus five equals nine times open parenthesis x plus one close parenthesis | y plus five equals nine open parenthesis x plus one close parenthesis | 0.9 | yes |
| rules | amsi-percent | 5 | p5-e8 | equation | forty five and one half percent equals forty five and one half over one hundred equals ninety one over two hundred | forty five and one over two percent equals begin fraction forty five to the power of one over two end power over one hundred end fraction equals ninety one over two hundred | 0.9 | no |
| model | umsmp-8ch1 | 60 | p60-e3 | equation | three times open parenthesis four x minus one close parenthesis equals two times open parenthesis five x minus seven close parenthesis | three open parenthesis four x minus one close parenthesis equals two open parenthesis five x minus seven close parenthesis | 0.9907 | yes |
| model | umsmp-8ch1 | 60 | p60-e4 | equation | three x plus ten plus two x equals two times open parenthesis x plus eight close parenthesis | three x plus ten plus two x equals two open parenthesis x plus eight close parenthesis | 0.9907 | yes |
| model | umsmp-8ch1 | 60 | p60-e5 | equation | two times open parenthesis x plus eight close parenthesis equals two times open parenthesis two x plus one close parenthesis | two open parenthesis x plus eight close parenthesis equals two open parenthesis two x plus one close parenthesis | 0.9899 | yes |
| model | umsmp-8ch1 | 60 | p60-e6 | equation | four times open parenthesis x plus three close parenthesis equals x plus twenty six plus x | four open parenthesis x plus three close parenthesis equals x plus twenty six plus x | 0.9888 | yes |
| model | wallace-algebra | 391 | p391-e13 | equation | y open parenthesis x close parenthesis equals x over x squared minus twenty five | ten y open parenthesis x close parenthesis equals begin fraction x over x squared minus twenty five end fraction | 0.997 | no |
| model | amsi-lineq | 12 | p12-e1 | equation | two times open parenthesis two x minus one close parenthesis equals open parenthesis x plus one close parenthesis plus three times open parenthesis x minus one close parenthesis | two open parenthesis two x minus one close parenthesis equals open parenthesis x plus one close parenthesis plus three open parenthesis x minus one close parenthesis | 0.994 | yes |
| model | umsmp-6ch6 | 124 | p124-e9 | other | s times open parenthesis r minus t close parenthesis | s open parenthesis r minus t close parenthesis | 0.972 | yes |
| model | sm35-p9 | 2 | p2-e1 | other | negative two times open parenthesis negative five plus three close parenthesis | minus two open parenthesis minus five plus three close parenthesis | 0.9808 | yes |
| model | sm35-p9 | 2 | p2-e2 | other | negative four times open parenthesis three minus one close parenthesis | minus four open parenthesis three minus one close parenthesis | 0.9761 | yes |
| model | sm35-p9 | 2 | p2-e4 | other | negative three times open parenthesis negative five plus two close parenthesis plus open parenthesis negative four plus three close parenthesis | minus three open parenthesis minus five plus two close parenthesis plus open parenthesis minus four plus three close parenthesis | 0.9915 | yes |
| model | sm35-p9 | 2 | p2-e6 | other | negative four times open parenthesis seven minus three close parenthesis plus open parenthesis eight minus three close parenthesis | minus four open parenthesis seven minus three close parenthesis plus open parenthesis eight minus three close parenthesis | 0.9893 | yes |
| model | sm35-p9 | 2 | p2-e8 | other | negative three times open parenthesis negative twelve plus nine close parenthesis | minus three open parenthesis minus twelve plus nine close parenthesis | 0.9835 | yes |
| model | sm35-p9 | 2 | p2-e14 | other | negative two times open parenthesis negative three plus two minus five minus six close parenthesis plus two minus two times open parenthesis positive twenty six close parenthesis | minus two open parenthesis minus three plus two minus five minus six close parenthesis plus two minus two open parenthesis plus twenty six close parenthesis | 0.9943 | yes |
| model | wallace-algebra | 450 | p450-e5 | equation | y plus five equals nine times open parenthesis x plus one close parenthesis | y plus five equals nine open parenthesis x plus one close parenthesis | 0.9881 | yes |

## How common is the problem in these files

**Spoken words already in the PDF.** `data.spoken_tags` reads only the PDF structure tree (Alt and ActualText) and glyph positions, then asks for each labelled expression whether one tag covers it with spoken math words.

- 144 of 201 labelled expressions sit in a PDF that has a structure tree (13 of 15 documents with labels).
- 3 of 201 are covered by a tag with spoken words (all in sis-em7 (3)). 198 have no Alt or ActualText touching them at all; 0 are touched by a tag that covers only part; 0 are covered by a tag that only repeats the printed characters.
- So in these worksheets almost none of the labelled math has words a screen reader could say, even in tagged files. In the tags I looked at, most Alt and ActualText sits on single characters, words or line breaks, not on whole expressions.

**The stored-order detector** (`data.audit_order`, the one behind data/HOW-COMMON.md) on the same pages:

- It flagged 134 candidates (111 fraction, 20 exponent, 2 root, 1 equation); 0 had an Alt tag saying the right thing. 87 sit inside a labelled expression; the rest sit outside every label (math the labeling rule leaves out, such as table cells, or the unlabelled part of a capped page). I did not sort those by eye.

| Label kind | Labels with a flagged candidate inside | Labels |
|---|---:|---:|
| equation | 51 | 133 |
| fraction | 7 | 13 |
| mixed number | 4 | 4 |
| other | 0 | 47 |
| root | 0 | 4 |

What it can see: stacked numeric fractions drawn with a short rule, raised digits that the PDF stores without a power marker, radical signs drawn after or apart from what they cover, and inline equations whose characters are stored out of order. What it cannot see: math with nothing out of order (a plain "3(x + 2)" or "-4" reads fine in stored order, so it is not flagged, which is right), math drawn as a picture or as paths with no text, radicals drawn as vector paths it does not recognise, and whether a screen reader really says the words. In this set every one of the 201 labelled expressions has text characters inside its box, so none is a picture. A flagged candidate is a risk, not a measured failure; I did not open these files in a screen reader for this report.

## Limits

- 2 label boxes (orcca-p1 page 169 p169-e1, orcca-p1 page 169 p169-e3) were drawn beside the math, not on it. I found them after the engine run (one showed up as a worst case) with a check for boxes holding no digit or math sign, and moved them onto the math using the PDF's word positions. Their words did not change.
- One AI labeler on DEV-3, no second opinion. Its wording choices ("times", "negative") show up as engine errors in the strict row.
- 201 expressions in 17 documents is small; the intervals are wide, and 2 documents have no labelled math at all.
- A typed slash between numbers ("88/0.4") is "over" in the AI labels and "divided by" in the engine. The scorer counts that as wrong, so it sits in the real-error row; both mean the same thing to a listener. Worst cases 2, 3, 4 above have this difference (alone or next to a real error).
- Capped pages: only the first 15 expressions are labelled, so readings on the rest count as "no label", not as wrong.
- Pages are a seeded sample, not every page; a document with one odd layout can move the totals a lot.
