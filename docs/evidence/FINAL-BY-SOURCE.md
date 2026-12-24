# The final test by source

Counted from `by_doc` and `kinds` in `docs/evidence/frozen/rules-2b29e7a9d4/set-A.json`, `set-B.json` and `set-C.json`, after the one run on Dec 24, 2026.
Nothing was run again. "Right" allows other wording. No question or reading from the test files is written here.

| Set | Source | Files | Pieces | Found | Right | Wrong but sure |
|---|---|---:|---:|---:|---:|---:|
| A | Massachusetts 2025 | 7 | 328 | 255 | 223 | 8 |
| B | New York 2024 and 2025 | 9 | 21 | 2 | 2 | 0 |
| B | Oklahoma | 2 | 19 | 3 | 2 | 0 |
| B | Core Knowledge | 1 | 32 | 0 | 0 | 0 |
| C | AMSI teacher modules | 3 | 70 | 59 | 40 | 1 |
| C | ORCCA algebra book | 1 | 30 | 25 | 20 | 1 |
| C | NASA Space Math | 4 | 37 | 19 | 10 | 0 |
| C | Utah Middle School Math Project | 4 | 71 | 44 | 16 | 0 |

- Set C, teacher modules and algebra book together: 60 of 100 right. NASA and Utah worksheets together: 26 of 108 right.
- Powers in all three sets: 32 pieces, 12 right. The app gave a sure answer on 20 of them and 8 of those 20 were wrong.
- Other files from all four set C sources were in the practice set (`split` column of `data/worksheets-files.csv`). The set C files themselves were not.
- The finder was trained on Massachusetts tests from 2021 to 2023 (`docs/CONTRACTS.md`, Data split), so set A is the most familiar set.
