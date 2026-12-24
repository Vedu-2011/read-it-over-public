# Release check (branch `release`, December 23, 2026)

Engine `0f60b63` from `next`. One command runs all of it: `bash scripts/refresh-engine.sh check`.

- Engine and scoring tests: 1,359 pass, 1 known edge case is marked xfail. `bench/test_snap_boxes.py` was left out (it needs pymupdf, which is not installed here).
- `ENGINE-FREEZE-060.md` counts 1,354 on the `next` branch. This branch also has tests merged from other branches.
