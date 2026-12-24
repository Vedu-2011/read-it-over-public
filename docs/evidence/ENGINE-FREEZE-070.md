# Engine freeze check (job fh4 070, Dec 23 2026)

Engine code checked: commit a3b16bd (branch tagged, then next). The commits after it only add these evidence files.
All numbers are on practice files. No frozen file or frozen label was opened. 060's check of 9f02f93 stays in
ENGINE-FREEZE-060.md.

## What changed after 0f60b63 (the tip of next when the job started)

Every rule below only lowers a reading to "can't tell", except the step 3 fix, which only moves where a written
formula is read in the fixed file. On all 51 practice files: sure readings 15,202 before, 15,202 after, 0 lost, 0 new.

- Step 1, b4b24ec: a phone number ((555) 123-4567, [555] 123 - 4567, (555)-123-4567, 555 - 123 - 4567, with or
  without a word before it, first or last on the line) is never sure math.
- Step 2, d6397bb: a typed dash between two plain numbers with a word right before it and no other sign (Hours 9 - 5,
  Lunch 12 - 1, Score 21 - 14) is "can't tell". The rule goes by shape, not a word list. Real problems (9 - 5 = 4,
  1. 12 - 7, Solve: 9 - 5, What is 9 - 5?) stay sure. Lost 0 of 15,202 sure readings.
- Step 3, e566b23 (+ 2d5a005, 9f01829, 29f6574, 955b02e … a3b16bd): outside-proof Finding A. A tall bracket
  or brace from a math font has a box that stands above its formula. The fixer now reads the formula after that
  bracket, not before it. The bracket counts only when the glyph drawn right after it (past spaces) is in that same
  formula, or when it is drawn right after its formula, no letter or digit comes right after it, and it is at least
  1.2 times as big as the formula's glyphs. So a text "(" on the line above ("See (note)", "(NOTE)", "See (1/2)")
  is not taken.
  - Outside readers on orcca + wallace, against 0f60b63: "fix moved it" 84 → 31, pdf.js "no" 118 → 47, page pictures
    the same.
  - The later commits keep the same host for every written formula on all practice pages (10,682 of 10,682 the same
    as e566b23).
- Step 4, f2ca0c2 … 29f6574 (engine/school_text.py, new): look-alikes from school flyers, letterheads, schedules,
  score sheets and grading scales are "can't tell":
  - price, percent, date and year ranges; school years (2026-27)
  - phone numbers with an extension or a country code; ZIP+4; K - 5
  - code sections (48900(a)-(e)); grade weights (Tests 50% + HW 20%); a price after a sum
  - answer keys (2 = No)
  - a range alone in brackets or with only capitals after it (90-100 A, 3 - 2 (OT), W-L 8-4, A+ 97 - 100)
  - a range set equal to a price, count or name (Ages 6-8 = $5)
  - grading rows (89 - 80 = B, A 100 - 90, 59 - 0 = F)
  - a score with a word after it (21 - 14 Lions, 21 - 14 is the final score)
  - lists of scores or times
  - two dates with a dash (12/21 - 1/1, 9/1 - 10/1)
  - 1/2 day; 3 kids + 1 adult

  Worksheet labels that set a problem keep the math sure (Practice, Bonus:, Step 1:, Part A, Hint:, Solve: 15 - 8,
  12 - 7, 9 - 4), and so do fractions not in lowest terms (1/4 - 2/8).

## Checks on a3b16bd

| check | 0f60b63 (060's numbers) | a3b16bd |
|---|---|---|
| DEV-3 old rule: found / right / right with wording / wrong ok / can't tell / missed | 166 / 109 / 156 / 4 / 6 / 35 | same |
| DEV-3 same-height rule | 180 / 115 / 167 / 6 / 7 / 21 | same |
| DEV-4 old rule (293 AI labels, practice) | 166 / 128 / 128 / 1 / 37 / 127 | same |
| DEV-4 same-height rule | 231 / 177 / 177 / 1 / 53 / 62 | same |
| guard: DEV wrong ok, DEV found, NY ok (same as picture) | 0, 90/108, 159 (158) | same; GUARD: PASS, demo ny2023g3 31 of 31 sure |
| sure readings on all 51 practice files | 15,202 | 15,202 (0 lost, 0 new) |
| made-up Word pages (200): sure with lying map = with honest map, wrong ok, letters read as a word | 1,842 = 1,842, 0, 0 | same |
| tests (tests/engine + bench, without test_snap_boxes) | 1,354 passed at 9f02f93 | 1,613 passed, 4 expected fails (3 are the new known limit), 22 subtests |

The DEV, dry run and Word page rows were run on 29f6574. The commits after it only change engine/fix.py, which
those runs do not use, and the sure readings are the same (15,202, 0 lost, 0 new, checked on a3b16bd).
The DEV rows' "wrong ok" counts wrong readings said ok, with wording allowed. bench/test_snap_boxes.py is left out
because it needs pymupdf, which is not in the venv (no installs). It was left out the same way before this job.

## Random pages and outside checks on a3b16bd

`python -m engine.dev.fuzz --pages 2000 --real --worksheets 10 --pixels ma2021g7 ma2022g5 ma2023g8 ma2024g10
ny2023g4 ny2023g6 --jobs 3` (docs/evidence/fuzz-070.json), on a3b16bd:

| part | pages | crashes | slower than 2 s | slowest |
|---|---|---|---|---|
| made-up pages (synth, worksheet, random, mutated: 500 each) | 2,000 | 0 | 0 | 0.466 s |
| real practice files (34) | 967 | 0 | 0 | 0.948 s (ma2023g10 p54) |
| DEV-3 worksheets (17 files, up to 10 pages each) | 124 | 0 | 1 | 2.54 s (sis-mm5 p6) |
| page pictures before and after the fix (6 files, PDFium 150 dpi) | 199 | - | - | all the same |

The one slow page came while another check was running. Timed alone on a3b16bd, 3 runs each: sis-mm5 p6 1.17 s and
sis-hm4 p8 (slow in an earlier run) 0.95 s, both under the 2 s limit. sis-mm5 p6 was also slow in 060's runs.

Tagged and untagged files (`python -m engine.dev.tagged_check --next <0f60b63's engine>`), 51 practice files:
20,529 readings, 13,751 written, 2,287 into tags, 1,088 already spoken. Page pictures changed: none. 13 pages
changed. wallace-algebra (untagged) is the same as next's fix. orcca-p1 (untagged) differs from next's fix on
purpose: this is step 3. On orcca-p1, a tall math bracket now comes before its formula in the text order
(for example the bracket glyph at byte 113,088 moves in front of the formula), and in the tags a /P comes before
the /Formula. Every host that differs from 0f60b63 (144 formulas, all on orcca-p1) is a "(", "[" or "{".
The command exits 1 only because of that listed orcca-p1 difference. The run on a3b16bd is the same as the run on
29f6574, field for field.

## Dry run

`~/Hackathons/ForgeHacks/.venv/bin/python -m bench.run_frozen --rehearse` (practice files, exit 0). The output is the
same as at a2082bb and 9f01829, line for line, apart from the commit line.

| set (practice stand-in) | labels | right, wording (same-height) | old rule | wrong ok, wording |
|---|---|---|---|---|
| A: MA 2024 grade 10 | 103 | 85 (82.5%) | 85 | 0 |
| B: NY 2023 (DEV-2) | 51 | 32 (62.7%) | 32 | 0 |
| C: DEV-3 | 201 | 167 (83.1%) | 156 | 6 (old rule 4) |

## Reviewers

Ten fresh Claude reviewer rounds made up school pages and looked for wrong readings marked sure. Each fix has a test
that fails on the code before it.

- Round 1 (on e566b23): a made-up flyer, letterhead, schedule and score sheet. 41 lines read as wrong sure math.
  Fixed in f2ca0c2 … 81b437b.
- Round 2 (on 81b437b): B1 and B2 (a word or label right before the math, worksheet labels made "can't tell") and
  A1–A8, A10 (a range set equal to a value, falling grade lines and scores, brackets after a score, a header before
  it, A+ 97 - 100, 2026 - 12 - 23). Fixed in 83fdafb, 8de37c6, a2082bb. A9 (one letter before a score, H 21 - 14) is
  a known limit.
- Round 3 (on a2082bb): cents, square brackets and braces, 90 - 100: A, K-5 = $2.50, worksheet labels and lists after
  Solve:, percent work (1 - 15%), 2000 - 1, code-breaker letters, same-bottom fractions, place value. A text "(" on
  the line above was taken as a formula's host. Fixed in 2d5a005.
- Round 4 (on 2d5a005): 7 kinds of school line that 2d5a005 had made sure again (dates on the same day, 59 - 0 = F,
  B+ 87 - 89%, raffle values, tennis doubles, lists of times after a label, a score at the start of a sentence, Q1:
  7 - 3). A bracket followed by a space glyph, or drawn after its formula, had stopped being the host. Fixed in
  9f01829.
- Round 5 (on 9f01829): a text "(" drawn right after a formula became its host (new in 9f01829). Older finds: a word
  or bracket after a pair that only a label sets (Practice: 11 - 1 (Sat)), grading rows with the letter first
  (A 100 - 90), 21 - 14 is how we won, 12/21 - 1/21. Fixed in 29f6574. It also ran 10,265 made-up lines through
  2d5a005 and 9f01829: no line gained a sure reading.
- Round 6 (on 29f6574): ran 24,250 made-up lines through 9f01829 and 29f6574. 0 lines gained a sure reading,
  0 spoken readings changed, 0 crashes. It found one reading-order problem in the fixer: a bracket drawn after its
  formula and then followed by the next formula's digits, or by a word or power in another size, had stopped being
  the host (the formula was read before its own "("). Fix tried in 955b02e.
- Rounds 7 to 9 (on 955b02e, 310703d, b103b76): each fix for round 6 let some text "(" on the line above become a
  formula's host: "(" then an italic word, "See (1/2)", small caps "(NOTE)", a footnote mark, a word 1.25% smaller,
  and a text "(" above a small inline fraction (inline fractions are drawn smaller than the text). In a3b16bd the
  rule is 29f6574's again (any letter or digit after a bracket drawn after its formula makes it text), plus one new
  condition that can only take hosts away: such a bracket must be at least 1.2 times as big as the formula's glyphs.
  Round 6's page is now a known limit, kept as 3 strict expected-fail tests. Every reviewer page from rounds 5 to 9
  reads as it did at 29f6574, except a lone text "(" drawn last on a page, which is no longer taken (better).
  Hosts on all practice pages: 10,682 of 10,682 the same as 29f6574.
- Round 10 (on a3b16bd): no problem to fix. On 91 practice PDFs (no frozen file), with the 1.2x condition on and
  forced off: 0 hosts changed. All 149 real tall brackets come from pdfTeX and are drawn before their formula (the
  unchanged first rule). Brackets at size 0 or below, and formulas or brackets inside a form: no crash, same order
  as 29f6574. Speed: on a made-up page with 15,420 glyphs and 360 formulas, the new check adds about 0.3 s against
  about 15 s to read the page (about 2%). Its idea to work out each formula's size once is left for after the
  freeze.

## Known limits (not fixed)

- A bare label and a falling pair with nothing after it stay sure: "Practice 12 - 2", "Review 12 - 2", "Bonus: 12 - 1".
  The rules see the same thing as a worksheet's "Practice 12 - 7".
- A bare pair that goes up ("6 - 8") stays sure; so do "B = 89 - 80", "89 - 80%", "H 21 - 14", "(W) 21 - 14",
  "25 - 23 / 25 - 20", "14 - 7 *OT", "2026 - 1 - 5" and bare date ranges such as "4/6 - 4/10".
- The true minus sign (U+2212) is left alone: real subtraction on the practice files often uses it.
- Real math that is now "can't tell": "Q4. 12 - 7" (looks like the quarter score "Q1: 7 - 3"), "Doubles 12 - 6" (looks
  like the tennis score "Doubles 6 - 3"), "Mental math:" and "Warm-up:" labels, "4 - 9 = 5", "12 - 7: N",
  "125 - 1000", "Find the value of 20 - 4", "9 - 5M".
- Reading order (the reading is right; only its place in the fixed file moves):
  - A text "(" that a generator draws as its own run right before a formula on the next line, with the formula's
    glyph right after it, is still taken as that formula's host.
  - A big bracket drawn after its formula, then followed by a word, a power or the next formula, is not taken as the
    host (sixth reviewer; 3 strict expected-fail tests). Same as 29f6574.
  - A bracket drawn after its formula at less than 1.2 times the formula's size, then ")", is not taken. That page
    looks just like a text "(" on the line above. pdfTeX draws \left( before its formula, so this order is rare.
