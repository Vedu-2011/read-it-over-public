# Release check (branch `rc`, December 24, 2026)

Engine `2b29e7a`, the locked one. No file in `engine/` differs from that commit, and the site, the extension zip and the New York sample
hold the same engine. One command runs all of it: `bash scripts/refresh-engine.sh check 2b29e7a`.

| Check | Result |
|---|---|
| Engine and scoring tests | 2,070 pass, 4 known edge cases are marked xfail |
| Types and lint | pass |
| Unit tests of the site | 162 pass |
| Website build | pass |
| Browser tests of the site | 243: 240 of 241 passed in the one full run, the other 1 passed when run again; 2 were added after it and pass |
| Browser tests of the extension | 27 pass |

- `bench/test_snap_boxes.py` was left out. It needs pymupdf, which is not installed here.
- The final test is not part of this check. It ran once on this engine and is never repeated (`bench/RUNS.md`, `docs/evidence/frozen/`).
- The site's numbers come from the reports by script (`node web/scripts/evidence-numbers.mjs --check`): no drift.
- The 1 is a scroll test (a test with a cover, on a phone): after a long scroll up the page was not at the top within 5 seconds. The computer was very
  busy then. I changed nothing for it. It passed 2 of 2 on a phone and 4 of 4 on a laptop when I ran it again.
- After the full run I changed what the finish says when the reader can't be downloaded, and one sentence of the page description. Then I ran types,
  lint, all unit tests and these browser tests again: the ready sample, a lost connection, the Fix page and added math. I did not run all of them again.
- The sample's fixed PDF ships ready made. A test in Python and one in the browser each write a fresh one: the same bytes.
- These runs were in Chromium. An earlier build the same day also passed the Fix page's main flow in the engines of Safari and Firefox.
