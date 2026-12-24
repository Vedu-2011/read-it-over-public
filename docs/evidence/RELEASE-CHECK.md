# Release check (branch `final`, December 24, 2026)

Engine `2b29e7a`, the locked one. No file in `engine/` differs from that commit, and the site, the extension zip and the New York sample
hold the same engine. One command runs all of it: `bash scripts/refresh-engine.sh check 2b29e7a`.

| Check | Result |
|---|---|
| Engine and scoring tests | 2,021 pass, 4 known edge cases are marked xfail |
| Types and lint | pass |
| Unit tests of the site | 143 pass |
| Website build | pass |
| Browser tests of the site | 185 pass, run on the published preview of this branch |
| Browser tests of the extension | 27 pass |

- `bench/test_snap_boxes.py` was left out. It needs pymupdf, which is not installed here.
- The final test is not part of this check. It ran once on this engine and is never repeated (`bench/RUNS.md`, `docs/evidence/frozen/`).
- The site's numbers come from the reports by script (`node web/scripts/evidence-numbers.mjs --check`): no drift.
- An earlier run of the browser tests, before the last fixes, had 1 failure in 185: the final test table was a little too wide on a phone. It is fixed.
