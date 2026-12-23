# DEV table (fh1 job 020)

Command: `.venv/bin/python -m engine.dev.dev_table`. Model weights: `engine/model/relations.json` (seed 20261222). "Can't tell" cut: **0.9285** (picked on DEV only; see below).

DEV = ma2024g10, ny2023g3: 108 labelled expressions. Intervals are 95% bootstrap intervals that resample whole documents (seed 20261222, 2000 draws). With only two DEV documents these intervals are very rough: a resample can only be doc A, doc B, or both.

Read me first:
- "Answered" = the method gave words instead of "Can't tell". "Exact" = the words match the publisher's spoken label after normalising.
- The publisher labels contain known errors (data/LABELS.md). They are kept as they are, so every method is marked wrong on them.
- Rows 3 to 6 read the label's own region. The two engine rows also have to find the math, so they can miss a region entirely.

## Official scorer (bench.normalize)

### overall

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 108/108 = 100.0% [100%–100%] | 32/108 = 29.6% [0%–31%] | 32/108 | 76 |
| Layout text (pdfminer reading order) | 108/108 = 100.0% [100%–100%] | 32/108 = 29.6% [0%–31%] | 32/108 | 76 |
| Rules only (no checker, answers everything) | 100/108 = 92.6% [92%–100%] | 59/100 = 59.0% [57%–100%] | 59/108 | 41 |
| Rules + checker | 95/108 = 88.0% [87%–100%] | 59/95 = 62.1% [60%–100%] | 59/108 | 36 |
| Model only (no checker, answers everything) | 100/108 = 92.6% [92%–100%] | 59/100 = 59.0% [57%–100%] | 59/108 | 41 |
| Model + checker + confidence cut | 86/108 = 79.6% [79%–100%] | 58/86 = 67.4% [65%–100%] | 58/108 | 28 |
| Engine end to end, rules (finds the math itself) | 41/108 = 38.0% [35%–100%] | 27/41 = 65.9% [61%–100%] | 27/108 | 14 |
| Engine end to end, model (finds the math itself) | 40/108 = 37.0% [34%–100%] | 26/40 = 65.0% [60%–100%] | 26/108 | 14 |

### hard (fraction, mixed, exponent, root)

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 37/37 = 100.0% [100%–100%] | 0/37 = 0.0% [0%–0%] | 0/37 | 37 |
| Layout text (pdfminer reading order) | 37/37 = 100.0% [100%–100%] | 0/37 = 0.0% [0%–0%] | 0/37 | 37 |
| Rules only (no checker, answers everything) | 30/37 = 81.1% [78%–100%] | 25/30 = 83.3% [80%–100%] | 25/37 | 5 |
| Rules + checker | 30/37 = 81.1% [78%–100%] | 25/30 = 83.3% [80%–100%] | 25/37 | 5 |
| Model only (no checker, answers everything) | 30/37 = 81.1% [78%–100%] | 25/30 = 83.3% [80%–100%] | 25/37 | 5 |
| Model + checker + confidence cut | 29/37 = 78.4% [75%–100%] | 24/29 = 82.8% [79%–100%] | 24/37 | 5 |
| Engine end to end, rules (finds the math itself) | 30/37 = 81.1% [78%–100%] | 25/30 = 83.3% [80%–100%] | 25/37 | 5 |
| Engine end to end, model (finds the math itself) | 29/37 = 78.4% [75%–100%] | 24/29 = 82.8% [79%–100%] | 24/37 | 5 |

### fraction

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 25/25 = 100.0% [100%–100%] | 0/25 = 0.0% [0%–0%] | 0/25 | 25 |
| Layout text (pdfminer reading order) | 25/25 = 100.0% [100%–100%] | 0/25 = 0.0% [0%–0%] | 0/25 | 25 |
| Rules only (no checker, answers everything) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Rules + checker | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Model only (no checker, answers everything) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Model + checker + confidence cut | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Engine end to end, rules (finds the math itself) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Engine end to end, model (finds the math itself) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |

### exponent

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 11/11 = 100.0% [100%–100%] | 0/11 = 0.0% [0%–0%] | 0/11 | 11 |
| Layout text (pdfminer reading order) | 11/11 = 100.0% [100%–100%] | 0/11 = 0.0% [0%–0%] | 0/11 | 11 |
| Rules only (no checker, answers everything) | 8/11 = 72.7% [73%–73%] | 3/8 = 37.5% [38%–38%] | 3/11 | 5 |
| Rules + checker | 8/11 = 72.7% [73%–73%] | 3/8 = 37.5% [38%–38%] | 3/11 | 5 |
| Model only (no checker, answers everything) | 8/11 = 72.7% [73%–73%] | 3/8 = 37.5% [38%–38%] | 3/11 | 5 |
| Model + checker + confidence cut | 7/11 = 63.6% [64%–64%] | 2/7 = 28.6% [29%–29%] | 2/11 | 5 |
| Engine end to end, rules (finds the math itself) | 8/11 = 72.7% [73%–73%] | 3/8 = 37.5% [38%–38%] | 3/11 | 5 |
| Engine end to end, model (finds the math itself) | 7/11 = 63.6% [64%–64%] | 2/7 = 28.6% [29%–29%] | 2/11 | 5 |

### mixed number

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 1/1 = 100.0% [100%–100%] | 0/1 = 0.0% [0%–0%] | 0/1 | 1 |
| Layout text (pdfminer reading order) | 1/1 = 100.0% [100%–100%] | 0/1 = 0.0% [0%–0%] | 0/1 | 1 |
| Rules only (no checker, answers everything) | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Rules + checker | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Model only (no checker, answers everything) | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Model + checker + confidence cut | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Engine end to end, rules (finds the math itself) | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Engine end to end, model (finds the math itself) | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |

### equation

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 66/66 = 100.0% [100%–100%] | 27/66 = 40.9% [41%–41%] | 27/66 | 39 |
| Layout text (pdfminer reading order) | 66/66 = 100.0% [100%–100%] | 27/66 = 40.9% [41%–41%] | 27/66 | 39 |
| Rules only (no checker, answers everything) | 65/66 = 98.5% [98%–98%] | 33/65 = 50.8% [51%–51%] | 33/66 | 32 |
| Rules + checker | 60/66 = 90.9% [91%–91%] | 33/60 = 55.0% [55%–55%] | 33/66 | 27 |
| Model only (no checker, answers everything) | 65/66 = 98.5% [98%–98%] | 33/65 = 50.8% [51%–51%] | 33/66 | 32 |
| Model + checker + confidence cut | 52/66 = 78.8% [79%–79%] | 33/52 = 63.5% [63%–63%] | 33/66 | 19 |
| Engine end to end, rules (finds the math itself) | 11/66 = 16.7% [17%–17%] | 2/11 = 18.2% [18%–18%] | 2/66 | 9 |
| Engine end to end, model (finds the math itself) | 11/66 = 16.7% [17%–17%] | 2/11 = 18.2% [18%–18%] | 2/66 | 9 |

## Wording-tolerant scorer (engine/dev/wording.py; same labels, same methods)

### overall

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 108/108 = 100.0% [100%–100%] | 36/108 = 33.3% [0%–35%] | 36/108 | 72 |
| Layout text (pdfminer reading order) | 108/108 = 100.0% [100%–100%] | 36/108 = 33.3% [0%–35%] | 36/108 | 72 |
| Rules only (no checker, answers everything) | 100/108 = 92.6% [92%–100%] | 80/100 = 80.0% [79%–100%] | 80/108 | 20 |
| Rules + checker | 95/108 = 88.0% [87%–100%] | 80/95 = 84.2% [83%–100%] | 80/108 | 15 |
| Model only (no checker, answers everything) | 100/108 = 92.6% [92%–100%] | 80/100 = 80.0% [79%–100%] | 80/108 | 20 |
| Model + checker + confidence cut | 86/108 = 79.6% [79%–100%] | 79/86 = 91.9% [91%–100%] | 79/108 | 7 |
| Engine end to end, rules (finds the math itself) | 41/108 = 38.0% [35%–100%] | 39/41 = 95.1% [94%–100%] | 39/108 | 2 |
| Engine end to end, model (finds the math itself) | 40/108 = 37.0% [34%–100%] | 38/40 = 95.0% [94%–100%] | 38/108 | 2 |

### hard (fraction, mixed, exponent, root)

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 37/37 = 100.0% [100%–100%] | 0/37 = 0.0% [0%–0%] | 0/37 | 37 |
| Layout text (pdfminer reading order) | 37/37 = 100.0% [100%–100%] | 0/37 = 0.0% [0%–0%] | 0/37 | 37 |
| Rules only (no checker, answers everything) | 30/37 = 81.1% [78%–100%] | 30/30 = 100.0% [100%–100%] | 30/37 | 0 |
| Rules + checker | 30/37 = 81.1% [78%–100%] | 30/30 = 100.0% [100%–100%] | 30/37 | 0 |
| Model only (no checker, answers everything) | 30/37 = 81.1% [78%–100%] | 30/30 = 100.0% [100%–100%] | 30/37 | 0 |
| Model + checker + confidence cut | 29/37 = 78.4% [75%–100%] | 29/29 = 100.0% [100%–100%] | 29/37 | 0 |
| Engine end to end, rules (finds the math itself) | 30/37 = 81.1% [78%–100%] | 30/30 = 100.0% [100%–100%] | 30/37 | 0 |
| Engine end to end, model (finds the math itself) | 29/37 = 78.4% [75%–100%] | 29/29 = 100.0% [100%–100%] | 29/37 | 0 |

### fraction

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 25/25 = 100.0% [100%–100%] | 0/25 = 0.0% [0%–0%] | 0/25 | 25 |
| Layout text (pdfminer reading order) | 25/25 = 100.0% [100%–100%] | 0/25 = 0.0% [0%–0%] | 0/25 | 25 |
| Rules only (no checker, answers everything) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Rules + checker | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Model only (no checker, answers everything) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Model + checker + confidence cut | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Engine end to end, rules (finds the math itself) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Engine end to end, model (finds the math itself) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |

### exponent

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 11/11 = 100.0% [100%–100%] | 0/11 = 0.0% [0%–0%] | 0/11 | 11 |
| Layout text (pdfminer reading order) | 11/11 = 100.0% [100%–100%] | 0/11 = 0.0% [0%–0%] | 0/11 | 11 |
| Rules only (no checker, answers everything) | 8/11 = 72.7% [73%–73%] | 8/8 = 100.0% [100%–100%] | 8/11 | 0 |
| Rules + checker | 8/11 = 72.7% [73%–73%] | 8/8 = 100.0% [100%–100%] | 8/11 | 0 |
| Model only (no checker, answers everything) | 8/11 = 72.7% [73%–73%] | 8/8 = 100.0% [100%–100%] | 8/11 | 0 |
| Model + checker + confidence cut | 7/11 = 63.6% [64%–64%] | 7/7 = 100.0% [100%–100%] | 7/11 | 0 |
| Engine end to end, rules (finds the math itself) | 8/11 = 72.7% [73%–73%] | 8/8 = 100.0% [100%–100%] | 8/11 | 0 |
| Engine end to end, model (finds the math itself) | 7/11 = 63.6% [64%–64%] | 7/7 = 100.0% [100%–100%] | 7/11 | 0 |

### mixed number

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 1/1 = 100.0% [100%–100%] | 0/1 = 0.0% [0%–0%] | 0/1 | 1 |
| Layout text (pdfminer reading order) | 1/1 = 100.0% [100%–100%] | 0/1 = 0.0% [0%–0%] | 0/1 | 1 |
| Rules only (no checker, answers everything) | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Rules + checker | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Model only (no checker, answers everything) | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Model + checker + confidence cut | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Engine end to end, rules (finds the math itself) | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |
| Engine end to end, model (finds the math itself) | 1/1 = 100.0% [100%–100%] | 1/1 = 100.0% [100%–100%] | 1/1 | 0 |

### equation

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 66/66 = 100.0% [100%–100%] | 31/66 = 47.0% [47%–47%] | 31/66 | 35 |
| Layout text (pdfminer reading order) | 66/66 = 100.0% [100%–100%] | 31/66 = 47.0% [47%–47%] | 31/66 | 35 |
| Rules only (no checker, answers everything) | 65/66 = 98.5% [98%–98%] | 45/65 = 69.2% [69%–69%] | 45/66 | 20 |
| Rules + checker | 60/66 = 90.9% [91%–91%] | 45/60 = 75.0% [75%–75%] | 45/66 | 15 |
| Model only (no checker, answers everything) | 65/66 = 98.5% [98%–98%] | 45/65 = 69.2% [69%–69%] | 45/66 | 20 |
| Model + checker + confidence cut | 52/66 = 78.8% [79%–79%] | 45/52 = 86.5% [87%–87%] | 45/66 | 7 |
| Engine end to end, rules (finds the math itself) | 11/66 = 16.7% [17%–17%] | 9/11 = 81.8% [82%–82%] | 9/66 | 2 |
| Engine end to end, model (finds the math itself) | 11/66 = 16.7% [17%–17%] | 9/11 = 81.8% [82%–82%] | 9/66 | 2 |

## Rules vs model, plainly

- Official scorer, answering everything: rules and model TIE (59 exact each of 108). With the checker: rules 59 exact of 95 answered (36 wrong), model 58 exact of 86 answered (28 wrong).
- Wording-tolerant, answering everything: rules and model TIE (80 exact each of 108). With the checker: rules 80 exact of 95 answered (15 wrong), model 79 exact of 86 answered (7 wrong).

- On these real DEV pages the model does NOT read more expressions right than the rules. Its Massachusetts training labels came from rules parses that matched the publisher, so on real pages it mostly learned the rules. Where it wins clearly is the made-up pages (exponents on numbers with two or more digits, nested fractions, roots), which are rare in DEV.
- What the model adds on DEV is a confidence number. With the cut, model + checker gives fewer wrong answers for about the same number of right ones. But the cut was PICKED on DEV, so that row flatters the model. It needs the frozen run to confirm it.
- The two engine rows answer far fewer labels. The engine only marks 2-D math (fractions, powers, roots) as a region, so most plain one-line equations in the labels have no matching region and count as not answered. That is a coverage gap, not wrong words.
- Most misses that are left are layouts neither method reads yet (a fraction as an exponent, like 64 to the 1/3; dot products between fractions) and label wording that no scorer maps ("xy" vs "x y").
- So the engine keeps "rules" as the default. The model is available with `--mode model`.

## The "Can't tell" cut: coverage vs mistakes (DEV, model + checker, wording-tolerant)

Picked by: most exact answers minus 3× wrong answers (a wrong reading misleads a student; "Can't tell" sends them to a person). Ties go to the lower cut.

| Cut | Answered | Exact | Wrong |
|---|---|---|---|
| 0.0 | 90/108 | 80 | 10 |
| 0.5 | 89/108 | 80 | 9 |
| 0.7 | 89/108 | 80 | 9 |
| 0.8 | 89/108 | 80 | 9 |
| 0.9 | 89/108 | 80 | 9 |
| 0.9285 | 86/108 | 79 | 7 |
| 0.95 | 86/108 | 79 | 7 |

## Made-up TEST pages (NOT a real-world result)

80 made-up pages (seeds 20001–20080, never trained or calibrated on), 1223 expressions. Exact = the whole tree matches the one that was drawn.

| Method | Exact trees | 95% interval (by page) |
|---|---|---|
| Rules | 1063/1223 = 86.9% | 85.0%–88.8% |
| Model | 1193/1223 = 97.5% | 96.5%–98.4% |
| Model + checker: answered | 1147/1223 = 93.8% | 92.4%–95.1% |
| Model + checker: exact of answered | 1147/1147 = 100.0% | 100.0%–100.0% |
