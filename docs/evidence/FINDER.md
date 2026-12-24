# Finding the math (DEV)

Command: `.venv/bin/python -m engine.dev.finder_table`

DEV = ma2024g10, ny2023g3: 108 labelled expressions on 79 pages. Found = one region matches at least 80% of the label both ways. The interval resamples whole pages. These pages were used to find and fix mistakes, so this is a practice score. The frozen files decide.

| Finder | Found | 95% interval | Same marks exactly | Regions with no label |
|---|---|---|---|---|
| rules | 46/108 = 43% | 23% to 69% | 46 | 23 |
| trained | 90/108 = 83% | 56% to 100% | 90 | 60 |
| both | 90/108 = 83% | 56% to 100% | 90 | 60 |

| Kind | rules | trained | both |
|---|---|---|---|
| equation | 9/66 | 48/66 | 48/66 |
| exponent | 11/11 | 11/11 | 11/11 |
| fraction | 25/25 | 25/25 | 25/25 |
| mixed number | 1/1 | 1/1 | 1/1 |
| other | 0/5 | 5/5 | 5/5 |

Still missed by "both": {'equation': 18}.

"Regions with no label" are not all false alarms: the publisher left some real equations unlabelled. The list writes out math from Massachusetts test pages, so it is not in this repository; `python -m engine.dev.finder_table` makes it again.

The missed ones are on: ma2024g10 p48. That page is the reference sheet, whose letters are drawn as shapes with hidden machine-read text behind them. The engine does not read hidden text.

Shortcut check (`engine.dev.train_finder --hold-out 2023`, saved in `finder-holdout.json`): a finder that never saw any 2023 test marked 1,295 of the 1,322 math pieces in the seven 2023 tests (98.0%), and 99.0% of what it marked was math. What this does not show:

- It measures finding, not reading, and it counts pieces (numbers, letters, signs), not whole expressions.
- Pieces nobody labelled either way are left out. So are formula sheets whose text is hidden behind shapes.
- Massachusetts reuses its formula sheets, so part of 2023 looks like earlier years. A review counted 99 of 308 labels in 2023 with the same wording as a label from an earlier year.
- The shipped finder was trained on 2021 to 2023 together. This run is a separate one, made for the check.

## Which one reads: rules or the trained model? (job 050, numbers from job 060)

Finding and reading are two steps. The trained finder stays on (finder "both"). For reading, once the math is found:

| Reads with | DEV right | DEV wrong ok | DEV-3 right (95% interval, by document) | DEV-3 can't tell | DEV-3 wrong ok |
|---|---:|---:|---:|---:|---:|
| Rules | 90 of 108 | 0 | 156 of 201 (70% to 85%) | 6 | 4 |
| Trained model | 79 of 108 | 0 | 99 of 201 (29% to 67%) | 66 | 1 |

Both count wording differences as right (engine/dev/wording.py) and both use the checker. DEV is state tests, DEV-3 is real worksheets with AI labels. Both are practice files I tuned on.

**Decision: the rules stay the app's default.** They are ahead on both sets. The model was trained on made-up pages before this job, so it has never seen units, answer lines or working over several lines, and it answers "can't tell" there. The rules were extended for those by hand, on these same pages, so part of their lead comes from that. The wrong ok on DEV-3 are looked at one by one in `WORKSHEETS.md`.

What would change this: training the model on the new layouts, then a lead on both sets with no more wrong ok.
