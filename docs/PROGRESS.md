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

### Data lane notes (fh4)
- (fh4, Dec 23) DEV-2 is ready for fh1: `~/Hackathons/_data/forge/labels/dev2.jsonl` (51 AI-labeled expressions on 12 of 30 seeded pages, New York 2023 grades 4-8, not frozen). Same fields as bench/ny2023g3-dev.jsonl plus `split:"dev2"`. Boxes are by eye on a 50-point grid. Rules in data/LABELS.md. Spoken-form scoring now treats "five twelfths" = "five over twelve" (bench/normalize.py).
