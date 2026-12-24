# Release check (branch `joined`, December 24, 2026)

Engine `2b29e7a`, the locked one. No file in `engine/` differs from that commit, and the site, the extension zip and the New York sample
hold the same engine. One command runs all of it: `bash scripts/refresh-engine.sh check 2b29e7a`.

| Check | Result |
|---|---|
| Engine and scoring tests | 2,069 pass, 4 known edge cases are marked xfail |
| Types and lint | pass |
| Unit tests of the site | 156 pass |
| Website build | pass |
| Browser tests of the site | 230, all pass (see the note on one of them) |
| Browser tests of the extension | 27 pass |

- `bench/test_snap_boxes.py` was left out. It needs pymupdf, which is not installed here.
- The final test is not part of this check. It ran once on this engine and is never repeated (`bench/RUNS.md`, `docs/evidence/frozen/`).
- The site's numbers come from the reports by script (`node web/scripts/evidence-numbers.mjs --check`): no drift.
- In the full run 229 of the 230 browser tests passed. The other one measured the page before a busy computer had scrolled it. I made the test
  wait for the scroll, and it passes. After that run one small change came in (a lost download is called a lost connection), and the tests that
  touch it ran again on the final build, in Chromium and in the engines of Safari and Firefox.
