# DEV table (fh1 job 020)

Command: `.venv/bin/python -m engine.dev.dev_table`. Model weights: `engine/model/relations.json` (seed 20261222). "Can't tell" cut: **0.9285** (picked on DEV only; see below).

DEV = ma2024g10, ny2023g3: 108 labelled expressions. Intervals are 95% bootstrap intervals that resample whole documents (seed 20261222, 2000 draws). With only two DEV documents these intervals are very rough: a resample can only be doc A, doc B, or both.

Read me first:
- "Answered" = the method gave words instead of "Can't tell". "Exact" = the words match the publisher's spoken label after normalising.
- The publisher labels contain known errors (data/LABELS.md). They are kept as they are, so every method is marked wrong on them.
- Rows 3 to 6 read the label's own region. The two engine rows also have to find the math (docs/evidence/FINDER.md), so they can miss a region entirely.

## Official scorer (bench.normalize)

### overall

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 108/108 = 100.0% [100%–100%] | 32/108 = 29.6% [0%–31%] | 32/108 | 76 |
| Layout text (pdfminer reading order) | 108/108 = 100.0% [100%–100%] | 32/108 = 29.6% [0%–31%] | 32/108 | 76 |
| Rules only (no checker, answers everything) | 108/108 = 100.0% [100%–100%] | 60/108 = 55.6% [53%–100%] | 60/108 | 48 |
| Rules + checker | 90/108 = 83.3% [83%–100%] | 59/90 = 65.6% [64%–100%] | 59/108 | 31 |
| Model only (no checker, answers everything) | 104/108 = 96.3% [96%–100%] | 60/104 = 57.7% [56%–100%] | 60/108 | 44 |
| Model + checker + confidence cut | 79/108 = 73.1% [72%–100%] | 58/79 = 73.4% [72%–100%] | 58/108 | 21 |
| Engine end to end, rules (finds the math itself) | 90/108 = 83.3% [83%–100%] | 59/90 = 65.6% [64%–100%] | 59/108 | 31 |
| Engine end to end, model (finds the math itself) | 79/108 = 73.1% [72%–100%] | 58/79 = 73.4% [72%–100%] | 58/108 | 21 |

### hard (fraction, mixed, exponent, root)

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 37/37 = 100.0% [100%–100%] | 0/37 = 0.0% [0%–0%] | 0/37 | 37 |
| Layout text (pdfminer reading order) | 37/37 = 100.0% [100%–100%] | 0/37 = 0.0% [0%–0%] | 0/37 | 37 |
| Rules only (no checker, answers everything) | 37/37 = 100.0% [100%–100%] | 25/37 = 67.6% [62%–100%] | 25/37 | 12 |
| Rules + checker | 37/37 = 100.0% [100%–100%] | 25/37 = 67.6% [62%–100%] | 25/37 | 12 |
| Model only (no checker, answers everything) | 34/37 = 91.9% [91%–100%] | 25/34 = 73.5% [69%–100%] | 25/37 | 9 |
| Model + checker + confidence cut | 29/37 = 78.4% [75%–100%] | 24/29 = 82.8% [79%–100%] | 24/37 | 5 |
| Engine end to end, rules (finds the math itself) | 37/37 = 100.0% [100%–100%] | 25/37 = 67.6% [62%–100%] | 25/37 | 12 |
| Engine end to end, model (finds the math itself) | 29/37 = 78.4% [75%–100%] | 24/29 = 82.8% [79%–100%] | 24/37 | 5 |

### fraction

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 25/25 = 100.0% [100%–100%] | 0/25 = 0.0% [0%–0%] | 0/25 | 25 |
| Layout text (pdfminer reading order) | 25/25 = 100.0% [100%–100%] | 0/25 = 0.0% [0%–0%] | 0/25 | 25 |
| Rules only (no checker, answers everything) | 25/25 = 100.0% [100%–100%] | 21/25 = 84.0% [80%–100%] | 21/25 | 4 |
| Rules + checker | 25/25 = 100.0% [100%–100%] | 21/25 = 84.0% [80%–100%] | 21/25 | 4 |
| Model only (no checker, answers everything) | 25/25 = 100.0% [100%–100%] | 21/25 = 84.0% [80%–100%] | 21/25 | 4 |
| Model + checker + confidence cut | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Engine end to end, rules (finds the math itself) | 25/25 = 100.0% [100%–100%] | 21/25 = 84.0% [80%–100%] | 21/25 | 4 |
| Engine end to end, model (finds the math itself) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |

### exponent

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 11/11 = 100.0% [100%–100%] | 0/11 = 0.0% [0%–0%] | 0/11 | 11 |
| Layout text (pdfminer reading order) | 11/11 = 100.0% [100%–100%] | 0/11 = 0.0% [0%–0%] | 0/11 | 11 |
| Rules only (no checker, answers everything) | 11/11 = 100.0% [100%–100%] | 3/11 = 27.3% [27%–27%] | 3/11 | 8 |
| Rules + checker | 11/11 = 100.0% [100%–100%] | 3/11 = 27.3% [27%–27%] | 3/11 | 8 |
| Model only (no checker, answers everything) | 8/11 = 72.7% [73%–73%] | 3/8 = 37.5% [38%–38%] | 3/11 | 5 |
| Model + checker + confidence cut | 7/11 = 63.6% [64%–64%] | 2/7 = 28.6% [29%–29%] | 2/11 | 5 |
| Engine end to end, rules (finds the math itself) | 11/11 = 100.0% [100%–100%] | 3/11 = 27.3% [27%–27%] | 3/11 | 8 |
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
| Rules only (no checker, answers everything) | 66/66 = 100.0% [100%–100%] | 34/66 = 51.5% [52%–52%] | 34/66 | 32 |
| Rules + checker | 48/66 = 72.7% [73%–73%] | 33/48 = 68.8% [69%–69%] | 33/66 | 15 |
| Model only (no checker, answers everything) | 65/66 = 98.5% [98%–98%] | 34/65 = 52.3% [52%–52%] | 34/66 | 31 |
| Model + checker + confidence cut | 45/66 = 68.2% [68%–68%] | 33/45 = 73.3% [73%–73%] | 33/66 | 12 |
| Engine end to end, rules (finds the math itself) | 48/66 = 72.7% [73%–73%] | 33/48 = 68.8% [69%–69%] | 33/66 | 15 |
| Engine end to end, model (finds the math itself) | 45/66 = 68.2% [68%–68%] | 33/45 = 73.3% [73%–73%] | 33/66 | 12 |

## Wording-tolerant scorer (engine/dev/wording.py; same labels, same methods)

### overall

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 108/108 = 100.0% [100%–100%] | 36/108 = 33.3% [0%–35%] | 36/108 | 72 |
| Layout text (pdfminer reading order) | 108/108 = 100.0% [100%–100%] | 36/108 = 33.3% [0%–35%] | 36/108 | 72 |
| Rules only (no checker, answers everything) | 108/108 = 100.0% [100%–100%] | 91/108 = 84.3% [83%–100%] | 91/108 | 17 |
| Rules + checker | 90/108 = 83.3% [83%–100%] | 90/90 = 100.0% [100%–100%] | 90/108 | 0 |
| Model only (no checker, answers everything) | 104/108 = 96.3% [96%–100%] | 81/104 = 77.9% [77%–100%] | 81/108 | 23 |
| Model + checker + confidence cut | 79/108 = 73.1% [72%–100%] | 79/79 = 100.0% [100%–100%] | 79/108 | 0 |
| Engine end to end, rules (finds the math itself) | 90/108 = 83.3% [83%–100%] | 90/90 = 100.0% [100%–100%] | 90/108 | 0 |
| Engine end to end, model (finds the math itself) | 79/108 = 73.1% [72%–100%] | 79/79 = 100.0% [100%–100%] | 79/108 | 0 |

### hard (fraction, mixed, exponent, root)

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 37/37 = 100.0% [100%–100%] | 0/37 = 0.0% [0%–0%] | 0/37 | 37 |
| Layout text (pdfminer reading order) | 37/37 = 100.0% [100%–100%] | 0/37 = 0.0% [0%–0%] | 0/37 | 37 |
| Rules only (no checker, answers everything) | 37/37 = 100.0% [100%–100%] | 37/37 = 100.0% [100%–100%] | 37/37 | 0 |
| Rules + checker | 37/37 = 100.0% [100%–100%] | 37/37 = 100.0% [100%–100%] | 37/37 | 0 |
| Model only (no checker, answers everything) | 34/37 = 91.9% [91%–100%] | 30/34 = 88.2% [86%–100%] | 30/37 | 4 |
| Model + checker + confidence cut | 29/37 = 78.4% [75%–100%] | 29/29 = 100.0% [100%–100%] | 29/37 | 0 |
| Engine end to end, rules (finds the math itself) | 37/37 = 100.0% [100%–100%] | 37/37 = 100.0% [100%–100%] | 37/37 | 0 |
| Engine end to end, model (finds the math itself) | 29/37 = 78.4% [75%–100%] | 29/29 = 100.0% [100%–100%] | 29/37 | 0 |

### fraction

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 25/25 = 100.0% [100%–100%] | 0/25 = 0.0% [0%–0%] | 0/25 | 25 |
| Layout text (pdfminer reading order) | 25/25 = 100.0% [100%–100%] | 0/25 = 0.0% [0%–0%] | 0/25 | 25 |
| Rules only (no checker, answers everything) | 25/25 = 100.0% [100%–100%] | 25/25 = 100.0% [100%–100%] | 25/25 | 0 |
| Rules + checker | 25/25 = 100.0% [100%–100%] | 25/25 = 100.0% [100%–100%] | 25/25 | 0 |
| Model only (no checker, answers everything) | 25/25 = 100.0% [100%–100%] | 21/25 = 84.0% [80%–100%] | 21/25 | 4 |
| Model + checker + confidence cut | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |
| Engine end to end, rules (finds the math itself) | 25/25 = 100.0% [100%–100%] | 25/25 = 100.0% [100%–100%] | 25/25 | 0 |
| Engine end to end, model (finds the math itself) | 21/25 = 84.0% [80%–100%] | 21/21 = 100.0% [100%–100%] | 21/25 | 0 |

### exponent

| Method | Answered / eligible | Exact / answered (accuracy) | Exact / eligible | Wrong (answered, not exact) |
|---|---|---|---|---|
| Stored text (the PDF's own text order) | 11/11 = 100.0% [100%–100%] | 0/11 = 0.0% [0%–0%] | 0/11 | 11 |
| Layout text (pdfminer reading order) | 11/11 = 100.0% [100%–100%] | 0/11 = 0.0% [0%–0%] | 0/11 | 11 |
| Rules only (no checker, answers everything) | 11/11 = 100.0% [100%–100%] | 11/11 = 100.0% [100%–100%] | 11/11 | 0 |
| Rules + checker | 11/11 = 100.0% [100%–100%] | 11/11 = 100.0% [100%–100%] | 11/11 | 0 |
| Model only (no checker, answers everything) | 8/11 = 72.7% [73%–73%] | 8/8 = 100.0% [100%–100%] | 8/11 | 0 |
| Model + checker + confidence cut | 7/11 = 63.6% [64%–64%] | 7/7 = 100.0% [100%–100%] | 7/11 | 0 |
| Engine end to end, rules (finds the math itself) | 11/11 = 100.0% [100%–100%] | 11/11 = 100.0% [100%–100%] | 11/11 | 0 |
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
| Rules only (no checker, answers everything) | 66/66 = 100.0% [100%–100%] | 49/66 = 74.2% [74%–74%] | 49/66 | 17 |
| Rules + checker | 48/66 = 72.7% [73%–73%] | 48/48 = 100.0% [100%–100%] | 48/66 | 0 |
| Model only (no checker, answers everything) | 65/66 = 98.5% [98%–98%] | 46/65 = 70.8% [71%–71%] | 46/66 | 19 |
| Model + checker + confidence cut | 45/66 = 68.2% [68%–68%] | 45/45 = 100.0% [100%–100%] | 45/66 | 0 |
| Engine end to end, rules (finds the math itself) | 48/66 = 72.7% [73%–73%] | 48/48 = 100.0% [100%–100%] | 48/66 | 0 |
| Engine end to end, model (finds the math itself) | 45/66 = 68.2% [68%–68%] | 45/45 = 100.0% [100%–100%] | 45/66 | 0 |

## Rules vs model, plainly

- Official scorer, answering everything: rules and model TIE (60 exact each of 108). With the checker: rules 59 exact of 90 answered (31 wrong), model 58 exact of 79 answered (21 wrong).
- Wording-tolerant, answering everything: the rules WIN (91 vs 81 exact of 108). With the checker: rules 90 exact of 90 answered (0 wrong), model 79 exact of 79 answered (0 wrong).

- These pages were used to find and fix mistakes, so the engine rows are a practice score, not a test score. Only the single frozen run is a test.
- The labels nobody answers sit on one page (48), the reference sheet: its letters are drawn as shapes with hidden, machine-read text behind them. The engine does not read hidden text.
- The tree model was trained before the finder existed. It does not know a dash used as a fraction bar, and its confidence cut turns more readings into "Can't tell".
- So the engine keeps "rules" as the default. The model is available with `--mode model`.

## The "Can't tell" cut: coverage vs mistakes (DEV, model + checker, wording-tolerant)

Picked by: most exact answers minus 3× wrong answers (a wrong reading misleads a student; "Can't tell" sends them to a person). Ties go to the lower cut.

| Cut | Answered | Exact | Wrong |
|---|---|---|---|
| 0.0 | 84/108 | 80 | 4 |
| 0.5 | 80/108 | 80 | 0 |
| 0.7 | 80/108 | 80 | 0 |
| 0.8 | 80/108 | 80 | 0 |
| 0.9 | 80/108 | 80 | 0 |
| 0.9285 | 79/108 | 79 | 0 |
| 0.95 | 79/108 | 79 | 0 |

## Made-up TEST pages (NOT a real-world result)

80 made-up pages (seeds 20001–20080, never trained or calibrated on), 1223 expressions. Exact = the whole tree matches the one that was drawn.

| Method | Exact trees | 95% interval (by page) |
|---|---|---|
| Rules | 1157/1223 = 94.6% | 93.2%–95.9% |
| Model | 1193/1223 = 97.5% | 96.5%–98.4% |
| Model + checker: answered | 1145/1223 = 93.6% | 92.2%–94.9% |
| Model + checker: exact of answered | 1145/1145 = 100.0% | 100.0%–100.0% |
