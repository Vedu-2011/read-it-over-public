# The answer keys of the final test (sets A, B and C)

Set A uses the spoken text Massachusetts put in its own 2025 test files. AI wrote the keys for sets B and C from page pictures.
The two sections below are copied word for word from data/LABELS.md on the branch labels3 (commit 48d1e81), so that they ship with the
result. Both were finished on Dec 23, 2026, before the one scored run of Dec 24 (docs/evidence/frozen/REPORT.txt). "Frozen B" is set B
and "Frozen C" is set C.

### FROZEN B settled (Dec 23, 2026, lane fh10, job 010). Totals only; no frozen expression or reading is written in this repo.
THESE ARE AI LABELS, NOT HUMAN LABELS. The third pass worked from the page pictures only.
- Pass 1 (Claude) and pass 2 (Codex) each gave 74 expressions. Paired by page and box (overlap at least 0.3): 65 found by both,
  9 only by pass 1, 9 only by pass 2. 83 distinct pieces. Of the 65 pairs, 52 had the same words after the scorer's normaliser and
  59 had the same scorer kind (Cohen's kappa on kind 0.84). Pass 2 marked 2 rows unsure.
- 8 of the 9 pass-1-only pieces were pass 1 slips, not missed math: 5 rows were saved on the page before the one they belong to, and
  3 boxes sat on the words next to the math. Each was matched to pass 2's row for the same expression.
- 45 pieces agreed fully (same words, same kind, not unsure). 38 went to a blind third look: fresh AI sessions that saw only a crop
  with the box drawn on it, never either pass's answer, wrote their own reading first. 9 of the 45 agreed pieces (20%, seed 20261224)
  got the same blind check: 8 confirmed, 1 box tightened.
- Final `labels/frozen_b/final.jsonl` (outside git, where bench/run_frozen.py reads it): 72 expressions on 15 of the 40 pages, from
  12 documents. 44 agreed (8 of them spot checked), 28 settled by the third look, 2 left out (both out of scope by the rule
  above), and 9 pairs folded into their twin. Kinds follow the precedence
  rule (equation, root, power, mixed number, fraction, other). Every change is logged beside the file in `settle/settle-log.jsonl`;
  pass 1 and pass 2 are untouched. It passes `bench.score.read_jsonl(..., frozen=True)`.
- Not done: no fresh sweep of the 25 pages both passes left empty.

### FROZEN C slip check (Dec 23, 2026, lane fh10, job 010). Totals only; no frozen expression or reading is written in this repo.
THESE ARE AI LABELS, NOT HUMAN LABELS. A fourth AI look checked every one of the 208 settled rows against its page picture: fresh
AI sessions read a crop with the box drawn on it and wrote their own reading first, then I compared it with the key.
- Before: 143 of 208 read the same, 31 differed only loosely, 34 differed. Box flags: 168 fine, 18 a little loose, 16 cut part of the
  math, 6 off the math.
- Fixed in a new version, `frozen/C/labels/final.v2.jsonl` (now also `final.jsonl`). The old key is kept as `final.v1.jsonl`, and
  every change is logged with old value, new value and why in `frozen/C/labels/check3/corrections.jsonl` (all outside git).
  72 rows changed: 22 boxes moved (7 were off the math, one more than the blind look flagged, found while zooming in on
  the page; 14 cut part of it; 1 started on words and missed a unit) and 56 readings
  fixed. Reading fixes by cause: 22 left out printed parentheses or an ellipsis, 12 left out "times" where a number sits right next
  to a parenthesis group, 15 used a power wording the scorer does not treat as equal (now "to the power of", with "end power"
  where more follows; 4 of these also gained printed parentheses), 5 left out "end root", 1 left out a printed unit, 1 said
  "paren" for "parenthesis". No wrong digit or wrong
  sign was found in the settled key.
- Left as they were on purpose: loose boxes that still hold all of their math, four expressions that break across two lines (one
  box would swallow the words between), and a few readings where the style is a judgment call.
- It passes `bench.score.read_jsonl(..., frozen=True)`: 208 rows on 23 of the 40 pages, same kinds as before.

## Looked at after the run (set B)

After the run the planner looked at where set B's 72 pieces sit in the PDFs. At least 42 of the 72 have no letters or numbers stored at that
spot, so there is nothing for the app to read there. The other 30 do, and the app still missed most of them. This count comes from the
planner's note of Dec 24, 2026. The list behind it is not in this repo, and nothing was changed or run again because of it.
