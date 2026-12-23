# Finding the math (DEV)

Command: `.venv/bin/python -m engine.dev.finder_table`

DEV = ma2024g10, ny2023g3: 108 labelled expressions on 79 pages. Found = one region matches at least 80% of the label both ways. The interval resamples whole pages. These pages were used to find and fix mistakes, so this is a practice score. The frozen files decide.

| Finder | Found | 95% interval | Same marks exactly | Regions with no label |
|---|---|---|---|---|
| rules | 46/108 = 43% | 23% to 69% | 46 | 23 |
| trained | 90/108 = 83% | 56% to 100% | 90 | 47 |
| both | 90/108 = 83% | 56% to 100% | 90 | 47 |

| Kind | rules | trained | both |
|---|---|---|---|
| equation | 9/66 | 48/66 | 48/66 |
| exponent | 11/11 | 11/11 | 11/11 |
| fraction | 25/25 | 25/25 | 25/25 |
| mixed number | 1/1 | 1/1 | 1/1 |
| other | 0/5 | 5/5 | 5/5 |

Still missed by "both": {'equation': 18}.

"Regions with no label" are not all false alarms: the publisher left some real equations unlabelled. They are listed in `finder-table.json`.

The missed ones are on: ma2024g10 p48. That page is the reference sheet, whose letters are drawn as shapes with hidden machine-read text behind them. The engine does not read hidden text.

Shortcut check (`engine.dev.train_finder --hold-out 2023`, saved in `finder-holdout.json`): a finder that never saw any 2023 test marked 1,295 of the 1,322 math pieces in the seven 2023 tests (98.0%), and 99.0% of what it marked was math. What this does not show:

- It measures finding, not reading, and it counts pieces (numbers, letters, signs), not whole expressions.
- Pieces nobody labelled either way are left out. So are formula sheets whose text is hidden behind shapes.
- Massachusetts reuses its formula sheets, so part of 2023 looks like earlier years. A review counted 99 of 308 labels in 2023 with the same wording as a label from an earlier year.
- The shipped finder was trained on 2021 to 2023 together. This run is a separate one, made for the check.
