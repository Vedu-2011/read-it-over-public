# Release check (branch `joined`, December 24, 2026)

Engine `2b29e7a`, the locked one. No file in `engine/` differs from that commit, and the site, the extension zip and the New York sample
hold the same engine. One command runs all of it: `bash scripts/refresh-engine.sh check 2b29e7a`.

| Check | Result |
|---|---|
| Engine and scoring tests | 2,069 pass, 4 known edge cases are marked xfail |
| Types and lint | pass |
| Unit tests of the site | 156 pass |
| Website build | pass |
| Browser tests of the site | 237, all pass |
| Browser tests of the extension | 27 pass |

- `bench/test_snap_boxes.py` was left out. It needs pymupdf, which is not installed here.
- The final test is not part of this check. It ran once on this engine and is never repeated (`bench/RUNS.md`, `docs/evidence/frozen/`).
- The site's numbers come from the reports by script (`node web/scripts/evidence-numbers.mjs --check`): no drift.
- After the one command ran, a small change came in: when the math reader can't be downloaded, the page says so, never blames the teacher's file,
  and trying again works. All 237 browser tests then ran again on the final build in Chromium. The tests of the Fix page's main flow also ran in
  the engines of Safari and Firefox.
