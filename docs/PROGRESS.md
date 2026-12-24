# PROGRESS — notes between lanes

## 2026-12-22 · fh1 (engine) · contract extensions (added fields only; nothing renamed)

Reading (from `engine.read`):
- `"problems"`: list of plain-English strings from the checker (empty when ok). Use it to explain "can't tell".
- `"mode": "rules"`: which reader made it (the trained model will say something else).
- `confidence` is fixed (0.9 ok / 0.2 cant_tell). NOT calibrated: don't show it as a percentage.

Tree nodes:
- `frac` may carry `"line"`: the index of the bar in the page's line list (used by `fix` to tag the bar).
- `root` carries `"g"` (the radical glyph), `"bar"` (box of its top bar, or null) and, when there is a bar,
  `"line"` (its index in the page's line list), same idea as `frac`.

Glyph entries in a Reading keep the contract fields `i, ch, bbox, size, font`. Ignore any extra keys.

`engine.fix(pdf_bytes, readings, answers)`:
- `answers` = `{reading id: words a person confirmed}`. Replaces the engine's words, and also writes
  readings the engine marked cant_tell. CLI: `--answers answers.json`.
- report = `{version: "rules-1", formulas_written: [ids], formulas_skipped: [{id, why}],
  pages_tagged: [{page, struct_parents, paragraphs, formulas, formulas_after_host_text, mcids}],
  pages_already_tagged: [page numbers], struct_tree_created: bool, marked_set: bool}`.
- skip reasons besides the checker's `why`: `page_already_tagged`, `inside_form_xobject`,
  `glyph_in_two_formulas`, `no words`.
- Pages that already have tags are left alone in this version (MA-style files get no formulas yet).

Dev tools (not run time): `python -m engine.dev.verify_fix orig.pdf fixed.pdf --page 9 --json out.json`,
`python -m engine.dev.reading_order file.pdf --page 9`, `node engine/dev/chrome_open.mjs a.pdf b.pdf`,
`node engine/dev/chrome_ax.mjs file.pdf 9 out.json`, `swift engine/dev/pdfkit_open.swift a.pdf b.pdf`.

### Teacher speech (fh1 job 020 step 1, Dec 22)
- `speech` is now teacher style by default: page 9 Q16 = "four fourths"; choices "two over one", "two halves",
  "four over one", "four halves". Mixed numbers: "two and three fourths".
- Option: `engine.read(pdf, doc, fraction_style="over")` or CLI `--fraction-style over` gives "four over four".
  Python: `engine.speech.to_speech(tree, "teacher" | "over")`.
- Ordinals only for whole/whole with bottom 2–20 or 100, and only when the words can't be heard two ways:
  20/4 → "twenty over four" (not "twenty fourths" = 1/24?), 100/4 → "one hundred over four", 21/100 → "twenty one
  over one hundred", 20/100 → "twenty hundredths". Tested for every top 0–120 × bottom 0–120, plain and as mixed numbers.

### Relation model, confidence cut, DEV table, browser run (fh1 job 020 steps 3–7, Dec 22)
- `engine.read(pdf, doc, mode="model")` or CLI `--mode model` builds trees with the trained relation model
  (`engine/relations.py`, weights `engine/model/relations.json`). Default stays `mode="rules"`.
- Readings gain an extension field `"mode": "rules" | "model"`. In model mode `confidence` is the calibrated chance
  the tree is right; below the cut 0.9285 the reading is `cant_tell` with `why: "low_confidence"`. If the checker
  fails a model reading, its confidence is capped at 0.2 (same as rules mode).
- DEV table, one command: `python -m engine.dev.dev_table` → `docs/evidence/DEV-TABLE.md` + `dev-table.json`.
  Rules and model TIE on DEV (80/108 wording-tolerant, 59/108 official). Model + checker: 86 answered, 7 wrong;
  rules + checker: 95 answered, 15 wrong (cut picked on DEV, so optimistic).
- Whole engine runs in Pyodide: `node engine/browser_check/engine_run.mjs in.pdf outdir info.json`
  (`docs/BROWSER-CHECK.md`). NY file: about 3.6 s per mode, byte-identical to the Mac.
- Retrain: `python -m engine.dev.train_relations` (about 35 s, fixed seed), then `python -m engine.dev.dev_table --pick-cut`.

### Trained finder and reading fixes (planner, cloud container, Dec 22)
- `engine.read(pdf, doc, finder="both")` is the default. `engine/finder.py` + `engine/model/finder.json` (146 KB).
  **The site and extension bundles must include `finder.json` and load numpy.**
- Finds 90 of 108 DEV labels (was 39). `python -m engine.dev.finder_table` writes `docs/evidence/FINDER.md`.
- New York 2023 grades 4, 6, 7 and 8 store 127 algebra letters with the two halves of the character swapped, so text
  extraction gives nothing for them. `engine/fonts.py` puts them back. All math-style letters now read as plain letters.
- Wrong readings fixed: "(2, 1)" was read as one number, "12 squared" gave the power to the 2 only, "1/2-pound" was read
  with a minus, a minus in front could be lost, a dash used as a fraction bar was ignored. The checker now also refuses
  a region that a number, letter or sign touches from outside.
- A fresh reviewer broke the checker about ten ways. All are closed and tested (`tests/engine/test_check_whole.py`).
- The held-out 2023 count changed from 1,511 of 1,565 to 1,295 of 1,322 because three formula sheets turned out to be
  hidden text at zero opacity, which the engine no longer reads.
- Browser run with the finder: same bytes as desktop, 0.4 s or less per page.
- Next: roots with a typed top line.

### For fh1: what the new /fix player saw on 7 other files (fh6, Dec 23)
Browser engine b7758fa, Playwright Chromium, files from `_data/forge` (not frozen) plus one Google-Docs-style worksheet I made.
None crashed, no page errors. Time to the first page on screen: 0.3–0.9 s. Time to all readings: 5–16 s.
| file | pages | found | read | Can't tell (why) |
|---|---|---|---|---|
| gdocs-fractions (made by me, Arial, stacked fractions, a table) | 1 | 9 | 8 | 1: unknown symbol (the `1/4 + 2/4 = ____` line) |
| ma2021g4 | 30 | 31 | 30 | 1 |
| ma2023g6 | 26 | 48 | 37 | 11: 4 unknown symbol, 4 marks left over, 3 not sure how marks fit |
| ma2024g8 | 8 | 2 | 2 | 0. **Only 2 finds in 8 pages** (both "x cubed equals p"). Worth a look: likely misses. |
| ma2022g10 | 52 | 136 | 97 | 39: 20 unknown symbol, 17 marks left over, 1 fit, 1 position mismatch |
| ny2023g5 | 32 | 34 | 34 | 0 (pages 4, 7, 17, 30 reported as pictures) |
| ny2023g8 | 36 | 35 | 35 | 0 (page 18 reported as a picture) |
Engine asks: (1) ma2024g8 finder recall; (2) the most common Can't tell on grade 10 is "a symbol I don't know yet" — a list of
which symbols would say what to add next.

### Job 050, real worksheets (fh1)
- (fh1, Dec 23) Tell fh2 and fh6: a typed fraction ("1/2") is now a `frac` node with an empty `bar` and `"g": [slash]`. Anything that draws the bar must
  skip an empty one. See docs/CONTRACTS.md. The browser copy of the engine needs `engine/labels.py` too.
- Step 1: list numbers, dashes and bullets stay out of the math, and small mixed numbers are not powers. On DEV-3 (practice worksheets) real wrong
  readings with status ok went from 5 to 0, and right readings (allowing wording) from 58 to 85 of 201.
- Step 2: LaTeX files whose fonts name their glyphs only inside the font file are read (`engine/fontfile.py`, the browser copy needs it too).
  Real wrong ok 0, right (allowing wording) 85 to 99, found 113 to 128. The other three files that gave nothing are not a font problem: their
  labels are blanks to fill in, words and units.
- (fh1, Dec 23) Tell fh2, fh5 and fh6: more shapes can come out now, all with the old node types. See "Job 050, steps 3 to 6" in docs/CONTRACTS.md: "blank" for an
  answer line, units and things after numbers, rates, working on several lines read as one, roots in fractions, and dollars said after the number.
  The browser copy needs every file in `engine/*.py` (new: answers, chains, units, labels, fontfile).
- Step 3: DEV-3 found 128 to 162 of 201 (blanks, units, working on several lines, root signs that hang low). Step 4: can't tell 11 to 6, right (allowing wording)
  147 to 152. Step 5: the rules stay the default (90 of 108 on DEV, the model gets 79; DEV-3 152 against 95). Before and after: docs/evidence/WORKSHEETS.md.
- Step 6: in the browser 0.13 to 0.47 processor seconds a page on 60 page files (docs/BROWSER-CHECK.md).
- Step 7: a fresh reviewer tried to make it say something wrong with status ok. 17 finds in round 6, all fixed and tested. New file `engine/beside.py`
  (the browser copy needs it). New York and DEV readings did not change. On the made-up pages the model row answers 11 fewer of 703, because a loose
  "of" or "to" stands right before the math there.
  Round 7: 15 finds (more words beside the math, lists of answers, short blanks, and fonts whose text map or code table says something else than the
  drawing), all fixed and tested. New York and DEV readings did not change; three right extra readings on DEV-3 are "can't tell" now.
  Round 8 (the last one allowed): 14 kinds of finds from about 540 made-up pages (choice letters after "=", units such as "in" and "Feet", letters and
  ratios cut at the start, fractions added in a column, a typed root before a bracket, Word-style fonts), all fixed and tested. New York, DEV and DEV-3
  readings did not change. No round came back empty, so more of these surely exist.

### Job 060, last hunt and dry run (fh1)
- Step 1: four more reviewer rounds on made-up pages (rounds 9 to 12) found 11, 14, 19 and 13 kinds of wrong readings with status ok. All fixed and
  tested. No round came back empty, so more of these surely exist.
- Three more fresh reviews looked at my own last changes, and each found something wrong in them. The first caught a crash I had just made: "v = 3 × 10⁸ m/s" lost the whole file. Fixed, and now
  an error inside one formula only makes that formula "can't tell". That warns, and the tests and the guard fail on the warning, so an engine
  mistake cannot pass as a careful "can't tell". The other two found places where I had made the checks too loose; those are strict again.
- Step 2: the pieces missed on DEV-3 (practice) sorted by cause in `bench/worksheets-causes.json`; only general causes fixed. Found 162 to 166 of 201,
  right with wording allowed 152 to 156, word for word 109, can't tell 6, wrong but ok 4, missed 35.
- Step 3: `bench/run_frozen.py` runs the final test from one command. Tried on practice files only: `python -m bench.run_frozen --rehearse`.
- The random pages then found one more stop: letters printed at font size 0. Fixed and tested. Two more fresh reviews after that found a whole file
  lost to a word of size 0 beside a line, footnotes after "= 1" read as powers, and an old mistake on plain algebra: "5/8 x + 1/8 x" with a space
  before the x lost the last x. All fixed and tested.
- Step 5, on engine commit 1e0ab0f: 1,171 tests and the guard pass. 2,000 made-up pages, 34 real files (967 pages) and 17 worksheets (211 pages):
  0 crashes, 1 worksheet page over 2 seconds (2.6, with the Mac busy). Browser and desktop gave the same answers on 4 files, 151 pages.
- On the 703 made-up test formulas in DEV-TABLE.md, the trained reader now answers 555, not 635; all 555 are right. The new checks say "can't tell"
  when the test page prints "3, 4, 5" right after the math, and on mixed numbers no book prints, such as 17 3/3. The app reads with the rules, not
  with this reader.
- What the whole hunt cost the app: on the practice files (17 worksheets and the state tests I may open, every 4th page of the tests), 97 of 7,162
  sure readings from before the job are gone or changed, and 23 are new. 87 of the 97 are in two algebra books: "=" with a small "?" on top, sets,
  one line of a rule with several lines, half of a bigger fraction. At least one of them was a wrong reading.
- (fh1, Dec 23) Tell fh2, fh5 and fh6: copy the engine again before the last build. New file: `engine/around.py`. No reading shape changed.

### Data lane notes (fh4)
- (fh4, Dec 23) DEV-2 is ready for fh1: `~/Hackathons/_data/forge/labels/dev2.jsonl` (51 AI-labeled expressions on 12 of 30 seeded pages, New York 2023 grades 4-8, not frozen). Same fields as bench/ny2023g3-dev.jsonl plus `split:"dev2"`. Boxes are by eye on a 50-point grid. Rules in data/LABELS.md. Spoken-form scoring now treats "five twelfths" = "five over twelve" (bench/normalize.py).

### /fix on real files (fh6 job 020, Dec 23)
- For fh1: (1) every page of the six Massachusetts tests I tried is already tagged, so the engine writes no words into those PDFs and /fix offers only the
  web copy. Should the engine add words to pages that are already tagged? (2) Optional: a `connect-src 'self'` header on the site would let the browser itself
  block any upload.
- For fh2: `scripts/record-gpu.mjs` presses the home page fraction with the browser's real voice, so the Mac can speak out loud. Use `tests/real/silent-voice.mjs`.
  `lib/hear.ts:16` and `lib/speak.ts:23` can fall back to a voice that is not on the device; the home page only sends fixed words, but /fix now refuses those voices.
  Two lint errors are in `components/home/FractionStage.tsx` and `components/three/FractionScene.tsx`.

### Silent in every test and script (fh6 job 030, Dec 23)
- `web/lib/silent-voice.ts` is the one silent voice. `app/layout.tsx` puts it on every page, before the page's other inline script, only when `navigator.webdriver` is true.
- Every browser is opened by `web/tests/silent-browser.mjs` (`launchSilent`, `launchSilentContext`), and every spec takes `test` from `tests/e2e/helpers.ts`. `npm test` fails if a
  file opens a browser any other way. It replaces `tests/real/silent-voice.mjs`.
- For fh2 (job 060): after the merge `npm test` will name the `site` scripts and specs that still open a browser themselves; move them to the launcher. The two extension
  tests are on the `NOT_YET` list in `tests/unit/silent.test.ts`: use `launchSilentContext`, then take them off the list.
- For fh1: five files in `engine/browser_check/` and `engine/dev/` are on that list too. Their pages hold nothing that speaks. Both `engine/dev/chrome_*.mjs` files ask for the
  real Chrome app and a Playwright path that is only on the MacBook.

### /fix weak moments (fh6 job 040, Dec 23)
- When reading ends, the first page with math comes into view by itself, unless the person has scrolled, typed or pressed something. Play starts there.
- `components/player/PageMap.tsx` is the page map: one mark per page beside the file, or behind the Pages button on a phone.
- The finish picks one line of the file with `pickExample()` in `components/player/script.ts`: the one the teacher just typed, or the one that reads most like a sentence. A line with an
  open "Can't tell" is never used. When the words are only in the web copy, the label says "The web copy says".
- `tests/real/moments.mjs` takes a still of every moment above with a real worksheet, silent, in under a minute.
- The cropped math on a card is about 3.5 times bigger on a 1440 screen. On a 390 phone it is 2 times bigger: it fills the card, and more would cut off the blank next to it.
- A file that already has its own tags gets no pair of sentences for those pages, because I don't change what is tagged.
- The "Needs a person" tag on a drawing tries several spots and takes the first with no print under it (`drawingTags`, `inkIn`, `clearest` in `pages.ts`).
- If the PDF can't be written, the finish leads with the web copy and says what went wrong. If nothing was found, it offers another worksheet and no downloads.
- `tests/real/laptop.mjs` checks the left column on short laptop screens with a real long file.
- origin/site is merged in, so the next merge into site has no conflict in `web/app/layout.tsx`.

### Engine freeze (fh7 job 050, Dec 24)
- Freeze commit: **2b29e7a**. Evidence: docs/evidence/ENGINE-FREEZE-080.md. The commits after it add only evidence and notes. Fallback: a3b16bd.
- For fh2: `web/public/engine/` still holds the older copy. Run `node scripts/sync-engine.mjs` from the site branch after taking next; three engine files are new
  (`added.py`, `in_place.py`, `links.py`). Then rerun the site's checks: counts on the pages change because more is sure.
- New behavior to expect: a repeating decimal with a drawn dot and "3 m/s" are "can't tell"; an open sum that can hide a problem number is "can't tell".
