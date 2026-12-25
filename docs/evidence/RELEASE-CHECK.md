# Release check (branch `look2`, December 24, 2026)

Engine `2b29e7a`, the locked one. No file in `engine/` differs from that commit, and the site, the extension zip and the New York sample
hold the same engine. One command runs all of it: `bash scripts/refresh-engine.sh check 2b29e7a`.

| Check | Result |
|---|---|
| Engine and scoring tests | 2,069 pass, 4 known edge cases are marked xfail |
| Types and lint | pass |
| Unit tests of the site | 157 pass |
| Website build | pass |
| Browser tests of the site | 238: 235 passed in the one full run, the other 3 passed after a fix (below) |
| Browser tests of the extension | 27 pass |

- `bench/test_snap_boxes.py` was left out. It needs pymupdf, which is not installed here.
- The final test is not part of this check. It ran once on this engine and is never repeated (`bench/RUNS.md`, `docs/evidence/frozen/`).
- The site's numbers come from the reports by script (`node web/scripts/evidence-numbers.mjs --check`): no drift.
- The 3 were one mistake: with text at 150% or 200% on a phone, the label "in the fixed PDF" ran past the edge. The labels wrap now. After that
  small style fix I ran those 3 again, the tests around the finish and the player on a phone, and all 27 extension tests. I did not run all 238 again.
- One scroll test failed once while four groups of tests ran at the same time. It had passed in the full run, and passed 9 of 9 when run by itself.
- These runs were in Chromium. An earlier build the same day also passed the Fix page's main flow in the engines of Safari and Firefox.
