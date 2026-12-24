# Real worksheets (DEV-3): how the engine reads classroom files

Rebuild: `~/Hackathons/ForgeHacks/.venv/bin/python -m bench.worksheets_report` (about a minute). It writes this file, `worksheets.json` and the pictures in `worksheets/`.

**This is DEV-3, a practice set. It is not a test result.** I looked at these numbers and may tune against them.
FROZEN C, the other half of the same worksheet collection, is never run here (the script refuses its documents).

- 17 openly licensed worksheet and lesson PDFs, split by document from FROZEN C with a fixed seed (data/worksheets.csv has links, licenses, makers and sha256).
- 40 pages picked by seed; 17 of them have no math I would label (they test false alarms) and 4 have more than 15 expressions, so only the first 15 are labelled.
- 201 expressions, **AI labels, not human labels**: one Claude session labelled them from page pictures only, before the engine ran on them. Rules: data/LABELS.md. DEV-3 has one AI labeler; FROZEN C has two plus a settler.
- Engine: `engine.read(..., fraction_style="over")`, default finder, both modes. A reading counts as found when its box overlaps a label box by at least half (bench.score.match_readings).
- 95% intervals redraw whole documents (2000 draws, seed 20261222), so one long document cannot make them look tighter than they are.

## Before and after (rules, 201 labels)

Before = the engine at the end of job 040 (saved in `before-050/`). After = this file. Same labels, same pages, same scorer. I looked at these pages while fixing, so this shows what the fixes did, not how a new worksheet will go.

| | Before | After |
|---|---:|---:|
| Found | 111: 55% (34% to 74%) | 166: 83% (74% to 90%) |
| Right, exact words | 45: 22% (10% to 37%) | 109: 54% (38% to 71%) |
| Right, wording allowed | 58: 29% (16% to 44%) | 156: 78% (70% to 85%) |
| Wrong but status ok, all | 18: 9% (3% to 17%) | 51: 25% (10% to 41%) |
| Wrong but status ok, not wording | 5: 2% (0% to 5%) | 4: 2% (0% to 5%) |
| Can't tell | 48: 24% (11% to 36%) | 6: 3% (1% to 6%) |
| Missed | 90 | 35 |

| After step | Right, wording allowed | Can't tell | Missed | Wrong ok, not wording |
|---|---:|---:|---:|---:|
| Before (engine of job 040) | 58 | 48 | 90 | 5 |
| 1. List labels, small mixed numbers, cut expressions | 85 | 28 | 88 | 0 |
| 2. LaTeX fonts that carry their own code table | 99 | 29 | 73 | 0 |
| 3a. Units, quantities, answers | 119 | 12 | 70 | 0 |
| 3b. Working shown over several lines | 127 | 12 | 62 | 0 |
| 3c. Drawn answer lines, roots over and inside fractions | 137 | 12 | 49 | 3 |
| 3d. Numbers with units read as one sum | 146 | 12 | 40 | 3 |
| 3e. Root signs that hang below the line | 147 | 11 | 39 | 4 |
| 4. Can't tells that can be proven | 152 | 6 | 39 | 4 |

## Result over all 201 labels

Each cell is a share of all labelled expressions, with the document-grouped 95% interval.

| | Engine, rules (the app's default) | Engine, trained model |
|---|---:|---:|
| Found (a reading sits on the label) | 83% (74% to 90%) | 83% (74% to 90%) |
| Right, exact words after the scorer's normaliser | 54% (38% to 71%) | 27% (15% to 40%) |
| Right, also allowing wording-only differences (see below) | 78% (70% to 85%) | 49% (29% to 67%) |
| Wrong but status ok, all | 25% (10% to 41%) | 23% (6% to 39%) |
| Wrong but status ok, real errors (not wording) | 2% (0% to 5%) | 0% (0% to 1%) |
| Can't tell | 3% (1% to 6%) | 33% (14% to 56%) |
| Right, share of the ones it answered | 68% (49% to 87%) | 54% (33% to 83%) |
| Counts: found / right / wrong ok / can't tell / missed | 166 / 109 / 51 / 6 / 35 | 166 / 54 / 46 / 66 / 35 |
| Readings that match no label: on pages with no math / on capped pages / elsewhere | 0 / 95 / 18 | 0 / 95 / 18 |

The official scorer (`bench.score.score`, same seed) on the same readings:

| | accuracy on answered | coverage | wrong with confidence at least 0.9 |
|---|---:|---:|---:|
| Engine, rules (the app's default) | 68% (49% to 87%) | 80% (71% to 88%) | 51 |
| Engine, trained model | 54% (33% to 83%) | 50% (29% to 68%) | 46 |

"Wording-only" uses engine/dev/wording.py plus two rules I added after seeing this output, applied to labels and engine alike: "times open parenthesis" = "open parenthesis", and "negative"/"positive" = "minus"/"plus". The DEV-3 labeler said "three times open parenthesis" and "negative two" where the page prints 3(...) and -2; the contract's spoken style says "minus" and adds no "times". So the strict row is harsher than the engine deserves, and the wording row is the fairer read. Both are shown.
"Elsewhere" readings can be real math the labeling rule leaves out (bare numbers in a table, figure labels) or real false alarms; I did not sort all of them by eye.

The scorer counts 4 real errors with status ok. I looked at the page picture for 4 of them, and in each one the app's reading is what the page prints. I did not change the scorer or the labels, so the number above still counts them:

- umsmp-8ch7 p31-e9: the picture shows the root over the whole fraction and nothing else. The app says "end root", the label does not.
- umsmp-8ch7 p31-e10: same as p31-e9.
- umsmp-8ch7 p31-e11: same as p31-e9.
- wallace-algebra p391-e12: the picture shows the root over 3x − 12 only. The app says "end root" there, the label does not say where the root ends.

## What is left, by cause

Sorted by hand from the page pictures (`bench/worksheets-causes.json`); the counts are made by the script.

**Still missed: 35**

| Cause | Count | What I do about it |
|---|---:|---|
| The label's box sits above or beside the math, or is much wider than it. The app reads the same math on that page with status ok, but the boxes overlap by less than half | 14 | not an engine problem; labels left as they are |
| Short pieces inside a sentence, a table or a note ("st", "0.5r", "53m", "× 2") | 5 | whole expressions with a sign or a bracket are read since job 060; these are single terms or cut pieces, left out so plain words are not taken for math |
| A lone percent ("98%") | 6 | left as text on purpose; a screen reader already says it |
| Math that starts on one line of a sentence and ends on the next | 4 | can't be proven whole, so it is never said |
| A drawn line with 50 under it and nothing on top | 3 | can't be fixed: nothing in the file says the line is a fraction bar |
| One of a kind: a formula written only in words, a value inside an open bracket, a decimal that ends in dots | 3 | left |

**Still "can't tell": 6**

| Cause | Count | What I do about it |
|---|---:|---|
| Long division set out by hand, with small carried digits between the big ones | 1 | the app has no words for this layout yet |
| Drawn arrows touch the math, and a drawn shape could also be a missing sign | 1 | the app is right to doubt it |
| Tall brackets put together from drawn lines | 1 | could be read later |
| Printed in a place that could mean two things (a small 45½ on top of a fraction bar, a sum whose parts sit at two heights) | 2 | the app is right to doubt it |
| The next word is short enough to be algebra ("743 ÷ 8 as shown") | 1 | the app is right to doubt it |

## By document, default engine (rules)

| Document | Publisher | Made with | Pages | Labels | Found | Right | Right, wording allowed | Wrong ok, real | Can't tell | Missed |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| amsi-decimals | AMSI TIMES project | InDesign | 2 | 10 | 9 | 7 | 7 | 0 | 2 | 1 |
| amsi-fractions | AMSI TIMES project | InDesign | 2 | 6 | 6 | 6 | 6 | 0 | 0 | 0 |
| amsi-lineq | AMSI TIMES project | InDesign | 3 | 13 | 12 | 9 | 10 | 0 | 2 | 1 |
| amsi-percent | AMSI TIMES project | InDesign | 3 | 24 | 21 | 18 | 20 | 0 | 1 | 3 |
| orcca-p1 | Portland Community College (ORCCA) | LaTeX (XeTeX) | 3 | 29 | 24 | 10 | 24 | 0 | 0 | 5 |
| sis-em1 | US Census Bureau Statistics in Schools | InDesign | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| sis-em7 | US Census Bureau Statistics in Schools | InDesign | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 3 |
| sis-hm4 | US Census Bureau Statistics in Schools | InDesign | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| sis-mm5 | US Census Bureau Statistics in Schools | InDesign | 2 | 10 | 10 | 10 | 10 | 0 | 0 | 0 |
| sm35-4p50 | NASA Space Math | Word | 2 | 3 | 2 | 2 | 2 | 0 | 0 | 1 |
| sm35-5p23 | NASA Space Math | Word | 2 | 7 | 3 | 3 | 3 | 0 | 0 | 4 |
| sm35-p9 | NASA Space Math | Word | 2 | 15 | 15 | 0 | 15 | 0 | 0 | 0 |
| sm67-7p76 | NASA Space Math | Word | 2 | 11 | 7 | 7 | 7 | 0 | 0 | 4 |
| umsmp-6ch6 | Utah Middle School Math Project (UEN) | Word | 2 | 15 | 13 | 12 | 13 | 0 | 0 | 2 |
| umsmp-8ch1 | Utah Middle School Math Project (UEN) | Word | 3 | 8 | 7 | 2 | 6 | 0 | 1 | 1 |
| umsmp-8ch7 | Utah Middle School Math Project (UEN) | Word | 2 | 19 | 19 | 16 | 16 | 3 | 0 | 0 |
| wallace-algebra | Tyler Wallace (Open Course Library) | TeXmacs | 2 | 28 | 18 | 7 | 17 | 1 | 0 | 10 |

## Where it finds nothing

Documents with labelled math where the default engine gets no reading on any label: sis-em7. The causes are in the table above.

## The 10 worst cases (default engine)

Ranked: real wrong-with-ok first (most confident first), then hard kinds (fraction, mixed number, power, root) it missed, then hard kinds it could not tell, then any kind; misses and can't tells show at most one per page. Green box = AI label, red box = the engine's reading.

1. umsmp-8ch7 page 31, equation. AI label: "cube root of one over one thousand equals blank". Engine said: "cube root of one over one thousand end root equals blank" (confidence 0.9).

   ![case 1](worksheets/worst-01.png)

2. umsmp-8ch7 page 31, equation. AI label: "cube root of eight over one hundred twenty five equals blank". Engine said: "cube root of eight over one hundred twenty five end root equals blank" (confidence 0.9).

   ![case 2](worksheets/worst-02.png)

3. umsmp-8ch7 page 31, equation. AI label: "cube root of one over two hundred sixteen equals blank". Engine said: "cube root of one over two hundred sixteen end root equals blank" (confidence 0.9).

   ![case 3](worksheets/worst-03.png)

4. wallace-algebra page 391, equation. AI label: "h open parenthesis x close parenthesis equals square root of three x minus twelve over x squared minus twenty five". Engine said: "h open parenthesis x close parenthesis equals begin fraction square root of three x minus twelve end root over x squared minus twenty five end fraction" (confidence 0.9).

   ![case 4](worksheets/worst-04.png)

5. sis-em7 page 3, fraction. AI label: "blank over fifty". Engine said: nothing (not found).

   ![case 5](worksheets/worst-05.png)

6. amsi-percent page 5, fraction. AI label: "one half". Engine said: nothing (not found).

   (No picture: this worksheet's license does not allow changed copies, and a crop with boxes is one.)

7. sm35-4p50 page 2, equation. AI label: "height equals eighty millimeters equals three hundred thirty six centimeters". Engine said: nothing (not found).

   ![case 7](worksheets/worst-07.png)

8. orcca-p1 page 169, other. AI label: "one percent". Engine said: nothing (not found).

   ![case 8](worksheets/worst-08.png)

9. sm35-5p23 page 2, equation. AI label: "four centimeters times sixty equals two hundred forty centimeters". Engine said: nothing (not found).

   ![case 9](worksheets/worst-09.png)

10. amsi-percent page 6, other. AI label: "ninety eight percent". Engine said: nothing (not found).

   (No picture: this worksheet's license does not allow changed copies, and a crop with boxes is one.)

## Wrong with status ok: the list for lane fh1

Every case where the engine said ok and the words differ from the AI label. "Wording only" = yes means the difference goes away under the wording rules above.

| Mode | Document | Page | Label id | Kind | AI label | Engine | Confidence | Wording only |
|---|---|---:|---|---|---|---|---:|---|
| rules | umsmp-8ch1 | 60 | p60-e3 | equation | three times open parenthesis four x minus one close parenthesis equals two times open parenthesis five x minus seven close parenthesis | three open parenthesis four x minus one close parenthesis equals two open parenthesis five x minus seven close parenthesis | 0.9 | yes |
| rules | umsmp-8ch1 | 60 | p60-e4 | equation | three x plus ten plus two x equals two times open parenthesis x plus eight close parenthesis | three x plus ten plus two x equals two open parenthesis x plus eight close parenthesis | 0.9 | yes |
| rules | umsmp-8ch1 | 60 | p60-e5 | equation | two times open parenthesis x plus eight close parenthesis equals two times open parenthesis two x plus one close parenthesis | two open parenthesis x plus eight close parenthesis equals two open parenthesis two x plus one close parenthesis | 0.9 | yes |
| rules | umsmp-8ch1 | 60 | p60-e6 | equation | four times open parenthesis x plus three close parenthesis equals x plus twenty six plus x | four open parenthesis x plus three close parenthesis equals x plus twenty six plus x | 0.9 | yes |
| rules | amsi-percent | 6 | p6-e12 | equation | one hundred percent equals one hundred hundredths equals one | one hundred percent equals one hundred over one hundred equals one | 0.9 | yes |
| rules | amsi-percent | 6 | p6-e15 | equation | two sevenths times one hundred percent equals two hundred sevenths percent equals twenty eight and four sevenths percent | two over seven multiplied by one hundred percent equals two hundred over seven percent equals twenty eight and four over seven percent | 0.9 | yes |
| rules | umsmp-8ch7 | 31 | p31-e9 | equation | cube root of one over two hundred sixteen equals blank | cube root of one over two hundred sixteen end root equals blank | 0.9 | no |
| rules | umsmp-8ch7 | 31 | p31-e10 | equation | cube root of one over one thousand equals blank | cube root of one over one thousand end root equals blank | 0.9 | no |
| rules | umsmp-8ch7 | 31 | p31-e11 | equation | cube root of eight over one hundred twenty five equals blank | cube root of eight over one hundred twenty five end root equals blank | 0.9 | no |
| rules | wallace-algebra | 391 | p391-e11 | equation | f open parenthesis x close parenthesis equals negative two over x squared minus three x minus four | f open parenthesis x close parenthesis equals begin fraction minus two over x squared minus three x minus four end fraction | 0.9 | yes |
| rules | wallace-algebra | 391 | p391-e12 | equation | h open parenthesis x close parenthesis equals square root of three x minus twelve over x squared minus twenty five | h open parenthesis x close parenthesis equals begin fraction square root of three x minus twelve end root over x squared minus twenty five end fraction | 0.9 | no |
| rules | orcca-p1 | 219 | p219-e2 | equation | y equals negative twelve fifths times open parenthesis x minus zero close parenthesis plus thirty | y equals minus twelve over five open parenthesis x minus zero close parenthesis plus thirty | 0.9 | yes |
| rules | orcca-p1 | 219 | p219-e3 | equation | y equals negative twelve fifths x plus thirty | y equals minus twelve over five x plus thirty | 0.9 | yes |
| rules | orcca-p1 | 219 | p219-e4 | other | open parenthesis twenty comma negative eighteen close parenthesis | open parenthesis twenty comma minus eighteen close parenthesis | 0.9 | yes |
| rules | orcca-p1 | 219 | p219-e5 | equation | y equals negative twelve fifths times open parenthesis x minus twenty close parenthesis minus eighteen | y equals minus twelve over five open parenthesis x minus twenty close parenthesis minus eighteen | 0.9 | yes |
| rules | orcca-p1 | 219 | p219-e6 | other | open parenthesis negative five comma forty two close parenthesis | open parenthesis minus five comma forty two close parenthesis | 0.9 | yes |
| rules | orcca-p1 | 219 | p219-e7 | equation | y equals negative twelve fifths times open parenthesis x minus open parenthesis negative five close parenthesis close parenthesis plus forty two | y equals minus twelve over five open parenthesis x minus open parenthesis minus five close parenthesis close parenthesis plus forty two | 0.9 | yes |
| rules | orcca-p1 | 219 | p219-e8 | equation | y equals negative twelve fifths times open parenthesis x plus five close parenthesis plus forty two | y equals minus twelve over five open parenthesis x plus five close parenthesis plus forty two | 0.9 | yes |
| rules | orcca-p1 | 219 | p219-e10 | equation | y equals negative twelve fifths x plus thirty | y equals minus twelve over five x plus thirty | 0.9 | yes |
| rules | orcca-p1 | 219 | p219-e11 | equation | y equals two times open parenthesis x plus five close parenthesis plus six | y equals two open parenthesis x plus five close parenthesis plus six | 0.9 | yes |
| rules | amsi-lineq | 12 | p12-e1 | equation | two times open parenthesis two x minus one close parenthesis equals open parenthesis x plus one close parenthesis plus three times open parenthesis x minus one close parenthesis | two open parenthesis two x minus one close parenthesis equals open parenthesis x plus one close parenthesis plus three open parenthesis x minus one close parenthesis | 0.9 | yes |
| rules | umsmp-6ch6 | 124 | p124-e9 | other | s times open parenthesis r minus t close parenthesis | s open parenthesis r minus t close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e1 | other | negative two times open parenthesis negative five plus three close parenthesis | minus two open parenthesis minus five plus three close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e2 | other | negative four times open parenthesis three minus one close parenthesis | minus four open parenthesis three minus one close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e3 | other | positive two times open parenthesis negative six plus three close parenthesis plus four | plus two open parenthesis minus six plus three close parenthesis plus four | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e4 | other | negative three times open parenthesis negative five plus two close parenthesis plus open parenthesis negative four plus three close parenthesis | minus three open parenthesis minus five plus two close parenthesis plus open parenthesis minus four plus three close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e5 | other | positive five minus open parenthesis negative eight plus two close parenthesis | plus five minus open parenthesis minus eight plus two close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e6 | other | negative four times open parenthesis seven minus three close parenthesis plus open parenthesis eight minus three close parenthesis | minus four open parenthesis seven minus three close parenthesis plus open parenthesis eight minus three close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e7 | other | positive one minus one plus three plus four minus five minus eight | plus one minus one plus three plus four minus five minus eight | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e8 | other | negative three times open parenthesis negative twelve plus nine close parenthesis | minus three open parenthesis minus twelve plus nine close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e9 | other | positive two minus three plus five minus ten plus two | plus two minus three plus five minus ten plus two | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e10 | other | positive four times open parenthesis negative five plus three close parenthesis minus open parenthesis negative seven plus six close parenthesis | plus four open parenthesis minus five plus three close parenthesis minus open parenthesis minus seven plus six close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e11 | other | positive three times open parenthesis negative eight plus six close parenthesis minus three | plus three open parenthesis minus eight plus six close parenthesis minus three | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e12 | other | positive four times open parenthesis eight minus three close parenthesis minus three times open parenthesis positive six minus eight plus twelve close parenthesis | plus four open parenthesis eight minus three close parenthesis minus three open parenthesis plus six minus eight plus twelve close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e13 | other | positive two times open parenthesis positive eight minus five plus ten close parenthesis minus open parenthesis positive ten plus five minus two close parenthesis | plus two open parenthesis plus eight minus five plus ten close parenthesis minus open parenthesis plus ten plus five minus two close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e14 | other | negative two times open parenthesis negative three plus two minus five minus six close parenthesis plus two minus two times open parenthesis positive twenty six close parenthesis | minus two open parenthesis minus three plus two minus five minus six close parenthesis plus two minus two open parenthesis plus twenty six close parenthesis | 0.9 | yes |
| rules | sm35-p9 | 2 | p2-e15 | other | positive two times open parenthesis negative three plus eight close parenthesis minus five | plus two open parenthesis minus three plus eight close parenthesis minus five | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e3 | equation | y minus two equals one half times open parenthesis x minus two close parenthesis | y minus two equals one over two open parenthesis x minus two close parenthesis | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e4 | equation | y minus one equals negative one half times open parenthesis x minus two close parenthesis | y minus one equals minus one over two open parenthesis x minus two close parenthesis | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e5 | equation | y plus five equals nine times open parenthesis x plus one close parenthesis | y plus five equals nine open parenthesis x plus one close parenthesis | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e7 | equation | y minus one equals three fourths times open parenthesis x plus four close parenthesis | y minus one equals three over four open parenthesis x plus four close parenthesis | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e11 | equation | y plus five equals negative one fourth x | y plus five equals minus one over four x | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e12 | equation | y minus two equals negative five fourths x | y minus two equals minus five over four x | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e13 | equation | y plus three equals one fifth times open parenthesis x plus five close parenthesis | y plus three equals one over five open parenthesis x plus five close parenthesis | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e14 | equation | y plus four equals negative two thirds times open parenthesis x plus one close parenthesis | y plus four equals minus two over three open parenthesis x plus one close parenthesis | 0.9 | yes |
| rules | wallace-algebra | 450 | p450-e15 | equation | y minus four equals negative five fourths times open parenthesis x plus one close parenthesis | y minus four equals minus five over four open parenthesis x plus one close parenthesis | 0.9 | yes |
| rules | orcca-p1 | 74 | p74-e2 | other | three times open parenthesis five n close parenthesis | three open parenthesis five n close parenthesis | 0.9 | yes |
| rules | orcca-p1 | 74 | p74-e5 | other | three times open parenthesis r plus seven close parenthesis | three open parenthesis r plus seven close parenthesis | 0.9 | yes |
| rules | orcca-p1 | 74 | p74-e7 | equation | three times open parenthesis five n close parenthesis equals open parenthesis three times five close parenthesis n | three open parenthesis five n close parenthesis equals open parenthesis three multiplied by five close parenthesis n | 0.9 | yes |
| rules | orcca-p1 | 74 | p74-e8 | equation | three times open parenthesis five n close parenthesis equals open parenthesis three times five close parenthesis n equals fifteen n | three open parenthesis five n close parenthesis equals open parenthesis three multiplied by five close parenthesis n equals fifteen n | 0.9 | yes |
| rules | orcca-p1 | 74 | p74-e11 | equation | three times open parenthesis r plus seven close parenthesis equals three times r plus three times seven equals three r plus twenty one | three open parenthesis r plus seven close parenthesis equals three multiplied by r plus three multiplied by seven equals three r plus twenty one | 0.9 | yes |
| model | umsmp-8ch1 | 60 | p60-e3 | equation | three times open parenthesis four x minus one close parenthesis equals two times open parenthesis five x minus seven close parenthesis | three open parenthesis four x minus one close parenthesis equals two open parenthesis five x minus seven close parenthesis | 0.9907 | yes |
| model | umsmp-8ch1 | 60 | p60-e4 | equation | three x plus ten plus two x equals two times open parenthesis x plus eight close parenthesis | three x plus ten plus two x equals two open parenthesis x plus eight close parenthesis | 0.9907 | yes |
| model | umsmp-8ch1 | 60 | p60-e5 | equation | two times open parenthesis x plus eight close parenthesis equals two times open parenthesis two x plus one close parenthesis | two open parenthesis x plus eight close parenthesis equals two open parenthesis two x plus one close parenthesis | 0.9899 | yes |
| model | umsmp-8ch1 | 60 | p60-e6 | equation | four times open parenthesis x plus three close parenthesis equals x plus twenty six plus x | four open parenthesis x plus three close parenthesis equals x plus twenty six plus x | 0.9888 | yes |
| model | wallace-algebra | 391 | p391-e11 | equation | f open parenthesis x close parenthesis equals negative two over x squared minus three x minus four | f open parenthesis x close parenthesis equals begin fraction minus two over x squared minus three x minus four end fraction | 0.9965 | yes |
| model | wallace-algebra | 391 | p391-e12 | equation | h open parenthesis x close parenthesis equals square root of three x minus twelve over x squared minus twenty five | h open parenthesis x close parenthesis equals begin fraction square root of three x minus twelve end root over x squared minus twenty five end fraction | 0.997 | no |
| model | orcca-p1 | 219 | p219-e2 | equation | y equals negative twelve fifths times open parenthesis x minus zero close parenthesis plus thirty | y equals minus twelve over five open parenthesis x minus zero close parenthesis plus thirty | 0.9937 | yes |
| model | orcca-p1 | 219 | p219-e3 | equation | y equals negative twelve fifths x plus thirty | y equals minus twelve over five x plus thirty | 0.9837 | yes |
| model | orcca-p1 | 219 | p219-e4 | other | open parenthesis twenty comma negative eighteen close parenthesis | open parenthesis twenty comma minus eighteen close parenthesis | 0.9971 | yes |
| model | orcca-p1 | 219 | p219-e5 | equation | y equals negative twelve fifths times open parenthesis x minus twenty close parenthesis minus eighteen | y equals minus twelve over five open parenthesis x minus twenty close parenthesis minus eighteen | 0.9942 | yes |
| model | orcca-p1 | 219 | p219-e6 | other | open parenthesis negative five comma forty two close parenthesis | open parenthesis minus five comma forty two close parenthesis | 0.9986 | yes |
| model | orcca-p1 | 219 | p219-e7 | equation | y equals negative twelve fifths times open parenthesis x minus open parenthesis negative five close parenthesis close parenthesis plus forty two | y equals minus twelve over five open parenthesis x minus open parenthesis minus five close parenthesis close parenthesis plus forty two | 0.995 | yes |
| model | orcca-p1 | 219 | p219-e8 | equation | y equals negative twelve fifths times open parenthesis x plus five close parenthesis plus forty two | y equals minus twelve over five open parenthesis x plus five close parenthesis plus forty two | 0.9937 | yes |
| model | orcca-p1 | 219 | p219-e10 | equation | y equals negative twelve fifths x plus thirty | y equals minus twelve over five x plus thirty | 0.959 | yes |
| model | orcca-p1 | 219 | p219-e11 | equation | y equals two times open parenthesis x plus five close parenthesis plus six | y equals two open parenthesis x plus five close parenthesis plus six | 0.9883 | yes |
| model | amsi-lineq | 12 | p12-e1 | equation | two times open parenthesis two x minus one close parenthesis equals open parenthesis x plus one close parenthesis plus three times open parenthesis x minus one close parenthesis | two open parenthesis two x minus one close parenthesis equals open parenthesis x plus one close parenthesis plus three open parenthesis x minus one close parenthesis | 0.994 | yes |
| model | umsmp-6ch6 | 124 | p124-e9 | other | s times open parenthesis r minus t close parenthesis | s open parenthesis r minus t close parenthesis | 0.972 | yes |
| model | sm35-p9 | 2 | p2-e1 | other | negative two times open parenthesis negative five plus three close parenthesis | minus two open parenthesis minus five plus three close parenthesis | 0.9808 | yes |
| model | sm35-p9 | 2 | p2-e2 | other | negative four times open parenthesis three minus one close parenthesis | minus four open parenthesis three minus one close parenthesis | 0.9761 | yes |
| model | sm35-p9 | 2 | p2-e3 | other | positive two times open parenthesis negative six plus three close parenthesis plus four | plus two open parenthesis minus six plus three close parenthesis plus four | 0.9856 | yes |
| model | sm35-p9 | 2 | p2-e4 | other | negative three times open parenthesis negative five plus two close parenthesis plus open parenthesis negative four plus three close parenthesis | minus three open parenthesis minus five plus two close parenthesis plus open parenthesis minus four plus three close parenthesis | 0.9915 | yes |
| model | sm35-p9 | 2 | p2-e5 | other | positive five minus open parenthesis negative eight plus two close parenthesis | plus five minus open parenthesis minus eight plus two close parenthesis | 0.9827 | yes |
| model | sm35-p9 | 2 | p2-e6 | other | negative four times open parenthesis seven minus three close parenthesis plus open parenthesis eight minus three close parenthesis | minus four open parenthesis seven minus three close parenthesis plus open parenthesis eight minus three close parenthesis | 0.9893 | yes |
| model | sm35-p9 | 2 | p2-e7 | other | positive one minus one plus three plus four minus five minus eight | plus one minus one plus three plus four minus five minus eight | 0.9881 | yes |
| model | sm35-p9 | 2 | p2-e8 | other | negative three times open parenthesis negative twelve plus nine close parenthesis | minus three open parenthesis minus twelve plus nine close parenthesis | 0.9835 | yes |
| model | sm35-p9 | 2 | p2-e9 | other | positive two minus three plus five minus ten plus two | plus two minus three plus five minus ten plus two | 0.9867 | yes |
| model | sm35-p9 | 2 | p2-e10 | other | positive four times open parenthesis negative five plus three close parenthesis minus open parenthesis negative seven plus six close parenthesis | plus four open parenthesis minus five plus three close parenthesis minus open parenthesis minus seven plus six close parenthesis | 0.9915 | yes |
| model | sm35-p9 | 2 | p2-e11 | other | positive three times open parenthesis negative eight plus six close parenthesis minus three | plus three open parenthesis minus eight plus six close parenthesis minus three | 0.9856 | yes |
| model | sm35-p9 | 2 | p2-e12 | other | positive four times open parenthesis eight minus three close parenthesis minus three times open parenthesis positive six minus eight plus twelve close parenthesis | plus four open parenthesis eight minus three close parenthesis minus three open parenthesis plus six minus eight plus twelve close parenthesis | 0.993 | yes |
| model | sm35-p9 | 2 | p2-e13 | other | positive two times open parenthesis positive eight minus five plus ten close parenthesis minus open parenthesis positive ten plus five minus two close parenthesis | plus two open parenthesis plus eight minus five plus ten close parenthesis minus open parenthesis plus ten plus five minus two close parenthesis | 0.9943 | yes |
| model | sm35-p9 | 2 | p2-e14 | other | negative two times open parenthesis negative three plus two minus five minus six close parenthesis plus two minus two times open parenthesis positive twenty six close parenthesis | minus two open parenthesis minus three plus two minus five minus six close parenthesis plus two minus two open parenthesis plus twenty six close parenthesis | 0.9943 | yes |
| model | sm35-p9 | 2 | p2-e15 | other | positive two times open parenthesis negative three plus eight close parenthesis minus five | plus two open parenthesis minus three plus eight close parenthesis minus five | 0.9856 | yes |
| model | wallace-algebra | 450 | p450-e3 | equation | y minus two equals one half times open parenthesis x minus two close parenthesis | y minus two equals one over two open parenthesis x minus two close parenthesis | 0.9906 | yes |
| model | wallace-algebra | 450 | p450-e4 | equation | y minus one equals negative one half times open parenthesis x minus two close parenthesis | y minus one equals minus one over two open parenthesis x minus two close parenthesis | 0.9915 | yes |
| model | wallace-algebra | 450 | p450-e5 | equation | y plus five equals nine times open parenthesis x plus one close parenthesis | y plus five equals nine open parenthesis x plus one close parenthesis | 0.9881 | yes |
| model | wallace-algebra | 450 | p450-e7 | equation | y minus one equals three fourths times open parenthesis x plus four close parenthesis | y minus one equals three over four open parenthesis x plus four close parenthesis | 0.9906 | yes |
| model | wallace-algebra | 450 | p450-e11 | equation | y plus five equals negative one fourth x | y plus five equals minus one over four x | 0.9648 | yes |
| model | wallace-algebra | 450 | p450-e12 | equation | y minus two equals negative five fourths x | y minus two equals minus five over four x | 0.9646 | yes |
| model | wallace-algebra | 450 | p450-e13 | equation | y plus three equals one fifth times open parenthesis x plus five close parenthesis | y plus three equals one over five open parenthesis x plus five close parenthesis | 0.9906 | yes |
| model | wallace-algebra | 450 | p450-e14 | equation | y plus four equals negative two thirds times open parenthesis x plus one close parenthesis | y plus four equals minus two over three open parenthesis x plus one close parenthesis | 0.9916 | yes |
| model | wallace-algebra | 450 | p450-e15 | equation | y minus four equals negative five fourths times open parenthesis x plus one close parenthesis | y minus four equals minus five over four open parenthesis x plus one close parenthesis | 0.9915 | yes |
| model | orcca-p1 | 74 | p74-e2 | other | three times open parenthesis five n close parenthesis | three open parenthesis five n close parenthesis | 0.9978 | yes |
| model | orcca-p1 | 74 | p74-e5 | other | three times open parenthesis r plus seven close parenthesis | three open parenthesis r plus seven close parenthesis | 0.9748 | yes |
| model | orcca-p1 | 74 | p74-e7 | equation | three times open parenthesis five n close parenthesis equals open parenthesis three times five close parenthesis n | three open parenthesis five n close parenthesis equals open parenthesis three multiplied by five close parenthesis n | 0.9849 | yes |
| model | orcca-p1 | 74 | p74-e8 | equation | three times open parenthesis five n close parenthesis equals open parenthesis three times five close parenthesis n equals fifteen n | three open parenthesis five n close parenthesis equals open parenthesis three multiplied by five close parenthesis n equals fifteen n | 0.9849 | yes |
| model | orcca-p1 | 74 | p74-e11 | equation | three times open parenthesis r plus seven close parenthesis equals three times r plus three times seven equals three r plus twenty one | three open parenthesis r plus seven close parenthesis equals three multiplied by r plus three multiplied by seven equals three r plus twenty one | 0.9748 | yes |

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
- Capped pages: only the first 15 expressions are labelled, so readings on the rest count as "no label", not as wrong.
- Pages are a seeded sample, not every page; a document with one odd layout can move the totals a lot.
