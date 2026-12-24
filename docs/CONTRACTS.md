# CONTRACTS (planner, Dec 22 2026). fh1 may extend; tell the other lanes in docs/PROGRESS.md. Never rename a field.

## Reading (one per math expression; JSON lines)
{ "doc": "ny2023g3", "page": 9, "id": "p9-e1", "bbox": [x0,y0,x1,y1],   // PDF points, origin bottom-left
  "glyphs": [{"i":0,"ch":"4","bbox":[..],"size":11.0,"font":".."}],
  "tree": {...},                 // see below
  "speech": "four fourths",      // spoken style, see "Spoken style"; lowercase words
  "mathml": "<math>...</math>",
  "status": "ok" | "cant_tell",
  "why": null | "low_confidence" | "glyph_unused" | "layout_mismatch" | "unknown_symbol" | "picture_only",
  "confidence": 0.0-1.0 }
Tree nodes: {"t":"num"|"id"|"op"|"text","v":"4","g":[0]} · {"t":"row","c":[..]} · {"t":"frac","n":node,"d":node,"bar":[..]} · {"t":"sup","b":node,"e":node} ·
{"t":"sub","b":node,"s":node} · {"t":"root","c":node,"i":node|null} · {"t":"mixed","w":node,"f":node}
Extensions (fh1, Dec 22): `"problems": [..]` (what the checker saw) and `"mode": "rules" | "model"`. In model mode `confidence` is
calibrated on documents the model never trained on; rules mode keeps 0.9 (ok) / 0.2 (cant_tell).
Tree extras (fh1, job 040): a root whose top line is typed as a row of dashes has `"g": [radical, dash, dash, ..]` and `"bar"` = the dashes' box.
A power typed with a caret (`x^2`) is `{"t":"sup","b":..,"e":..,"g":[caret]}`. Absolute value bars are `{"t":"op","v":"|"}` leaves in a row.
New spoken words: "absolute value of .. end absolute value", "factorial", "1:2" = "one to two", "25%" = "twenty five percent",
units after a number ("twelve centimeters", "one centimeter"). After a plain power, root or small number below, the speech adds
"end power" / "end root" / "end sub" when the next part of the row would sound like it is still inside ("x to the power of twelve end power y").
A typed ">=" or "<=" whose two signs touch is one op leaf "≥"/"≤" with both glyph ids in "g". Typed points "(–4, 8)", "(0, 0)", "(3,4)"
are found by their own finder rule (engine/finder.py point_runs) and read "open parenthesis minus four comma eight close parenthesis".
`"finder": "both" | "trained" | "rules"` (Dec 22) says how the math was found. Run time needs `engine/model/finder.json`
and numpy in every mode except `finder="rules"`, so the browser bundle must ship both.
Job 040 checks (fh1, Dec 23). New `why` value `"page_commands_broken"`: the page has drawing commands with the wrong number or
type of operands, so viewers have to guess and no reading on that page is trusted. More `low_confidence` problems
(`engine/doubts.py`): a whole number left out in front of a fraction; turned, mirrored or squashed text; a shape or picture painted
over part of the math; a wide gap inside a number, or two numbers side by side with no sign; a number just above a fraction's top
(a column sum); a fraction bar that runs on into another bar (a table border drawn cell by cell). Text that cannot show is not read
at all: clipped away, render mode 3 or 7, white, or almost fully transparent. A font whose text map and its own glyph name disagree
on a digit or sign (the shape is an 8, the map says 3) gives that glyph no character, so the reading is `unknown_symbol`. The
Symbol font with no /Encoding now uses Symbol's own encoding (p is π, q is θ).
Job 050 (fh1, Dec 23). A fraction typed with a slash, "1/2" or "4x/3", is now `{"t":"frac","n":..,"d":..,"bar":[],"g":[slash]}`: `bar`
is empty and `g` holds the slash. It is spoken like any other fraction ("one half", "four x over three"). List labels are left
out of the math (`engine/labels.py`): "4)", "(2)", "19.", "Problem 1 -", and a number alone in front of a problem when the page has its neighbours
in the same column. When a number or dash could be a label or could be math, the reading is `low_confidence`. A mixed number set with a
small fraction ("45½") is `mixed`; if the fraction sits so low that it could be a power too, it is `low_confidence`. More `glyph_unused`
cases: the end of a cut expression ("4 cm x 60 = 240" is never "60 = 240") and a decimal that goes on ("0.333…").
A font that carries its own code table (every LaTeX file) is now read by that table (`engine/fontfile.py`, also needed in the browser). A
name the glyph list does not know, or a text map that disagrees on a digit or sign, still gives `unknown_symbol`. A mark lowered by a tenth of
the letter size or more is `sub` ("y sub two"), and a small number level with a full-size line is `layout`, never ok.
Job 050, steps 3 to 6 (fh1, Dec 23). No field was renamed; these are the same node types used in more places:
- **Blank to fill in.** An answer line in a sum is `{"t":"text","v":"blank"}`, spoken "blank" ("x equals blank"). Typed underscores have their glyph
  ids in `g`. A line that was drawn, not typed, has `"g": []` and `"line": k` (engine/answers.py).
- **Words in the math.** A `text` leaf after a number can be a unit or a thing ("5 meters", "3 boys"), and a `text` leaf before "=" can name the value
  ("Minimum = 4"). A rate is ONE text leaf with its slash, "km/mm", spoken "kilometers per millimeter" (engine/units.py). "6 meters / 144 mm" is a
  `frac` whose `n` and `d` are rows of number and text, with `"g": [slash]` and `"bar": []`.
- **Several lines, one reading.** Working that goes on under itself ("= 12", "= 3 x 4") is one row, and that row carries `"lines"`
  (engine/chains.py). Anything that draws a box should use `bbox`, which covers all the lines.
- **Roots.** A root can sit in the top or bottom of a fraction, and a fraction can sit under a root. `"i"` holds the small index of a root ("cube root of").
- **Dollars.** The tree keeps the printed order ("$" then the number). The speech puts the word after the amount: "$339" is "three hundred
  thirty nine dollars", "$1" is "one dollar". "$5x" stays "dollars five x".
- Files the browser copy needs besides the old ones: `engine/answers.py`, `chains.py`, `units.py`, `labels.py`, `fontfile.py`, `glyphnames.py`,
  `beside.py`. Copying all of
  `engine/*.py` and `engine/model/*.json` is safest.

Job 050, reviewer rounds (fh1, Dec 23). No new field and no new `why`. More `low_confidence` problems come from what stands beside the math on its
printed line (`engine/beside.py`): a word next to it that can belong to the sum ("half of 3 + 4", "7 R 2"), parts that stand far apart, a sign with
a line under it ("<" underlined is how some people type "less than or equal to"), a letter x that may be a times sign, "3rd" or a typed degree
sign, a word cut in two, a word the engine does not know straight after or before a sum with "=" ("60 = 6 tens"), a list of answers ("x = 3 or -3"),
a remainder, a very short drawn line inside a sum, and a sentence that goes on from the line above. In fonts, a character whose glyph name, text map
and TrueType tables do not agree is now `unknown_symbol`, letters and signs included (it was digits and common signs only). Labels that run along one line ("1. ... 2. ... 3. ...") are left out of the math like the ones in a column.
Round 8 adds, also as `low_confidence`: the letter of the first choice after "=", "in" and capital units after a number, a lone letter or a letter ratio
cut off before the math, a word and a dash before a number, "or less", "add 3", "half of" before a sum, a name typed against a bracket (GCF(12, 18)),
fractions added in a column, a tall brace, and the letter O between numbers. Fonts of the kind Word and Chrome write are checked against their own file
now (`unknown_symbol`).

Job 060, last hunt (fh1, Dec 23). No new field and no new `why`. New file `engine/around.py`: the browser copy needs it.
- More `low_confidence` problems: signs drawn as lines or shapes between numbers, raised footnote numbers and money cents, choice letters, half of a
  bigger fraction, long division, column sums, limits of a sum sign, one line of a piecewise rule, "12 ÷ 6/2", and a sum that goes on after a unit.
- An error inside one formula no longer stops the file. That formula comes back as `cant_tell`, `why: "low_confidence"`, `speech: null`, and its
  `problems` say "the engine stopped on this math". The random page run (`engine/dev/fuzz.py`) still counts it as a crash. An error while looking
  for the math on a page still stops the file.

**Job fh7 050 (Dec 24).** No field was renamed and there is no new `why` in a Reading. New engine files: `added.py`, `in_place.py`,
`links.py`. The browser copy needs all three.
- `engine.fix(..., added=[{"id", "page", "box": [x0, y0, x1, y1], "words", "holds"}])`: math a person pointed at because the app missed it
  (`engine/added.py`). Boxes are in PDF points. Reported apart: `report["added_written"]`
  (ids) and `report["added_skipped"]` (`[{"id", "why"}]`); the app's own counts never change.
- NEW `tag_why` on tagged pages: `would_push_out_another_piece`. A person's answer to a "can't tell" is left out when writing it would cost
  a sure piece its place. The sure piece always stays.
- Reading ids may have gaps ("p1-e1", "p1-e3"): marks inside a web or email address (`engine/links.py`) are dropped after numbering. Match
  readings by id, never by counting.
- More `low_confidence` / `glyph_unused`: a dot drawn over a digit, unit rates ("3 m/s"), a section name ("2-A") on its own.
- Pages without tags: a question number the file draws after its question is now its own `P` right before its question (`engine/in_place.py`), when it stands in a small painted box of its own, as on the New York tests. Only
  the tags move. When the place is not plain, the order of the file stays.
- Black ink is trusted under a page's own ICC profile for a device colour space when the number of parts is the same.

## Speech normal form (used by the scorer for every system)
Lowercase; numbers to words; "over" for a fraction; "multiplied by"/"times" equal; "to the power of"/"squared"/"cubed" equal; strip "the", "begin/end fraction", commas.
Massachusetts writes "seven over four" and "48 divided by 6 equals n". That is only the scoring form; it is not what the app says. "seven fourths" and "seven over four" score as equal. Normalizer: bench/normalize.py, with its own unit tests, written BEFORE any scoring.

## Spoken style (changed Dec 22, 4 PM: a researcher who studies STEM education for blind students told us to read fractions the way a teacher does)
What the app SAYS, everywhere (Alt text, web copy, site, extension, video):
- Whole number over whole number, bottom 2 to 20 or 100: ordinal words. 4/4 "four fourths", 1/2 "one half", 2/2 "two halves", 3/4 "three fourths" (never "quarters"), 5/12 "five twelfths", 1/8 "one eighth".
- Mixed numbers: "two and three fourths".
- Bottom of 1 or 0, any other bottom, decimals, letters or longer parts: keep "over". 2/1 "two over one", x/4 "x over four". Our own call, not the researcher's.
- The checker must read the words back to the SAME tree. If the ordinal reading could mean two things, say "over" instead.
- Option `fraction_style`: "teacher" (default) or "over", for teachers who want the Massachusetts wording.
MathML and page pixels don't change.

## Engine API (Python 3.12+, only numpy + pypdf at run time, so the same code runs in the browser through Pyodide)
Why pypdf: checked Dec 22, pikepdf has no browser build (not in Pyodide's package list, no wasm wheel on PyPI). pypdf 7.4.2 is pure Python, BSD license. pikepdf/qpdf are fine for tests on the Mac.
engine.read(pdf_bytes) -> list[Reading]      engine.fix(pdf_bytes, readings, answers={}) -> (pdf_bytes, report)
CLI: `python -m engine fix in.pdf -o out.pdf --report r.json`
report["pages_picture_only"]: page numbers that are one picture with no text. The app MUST tell the teacher these pages were not read.
report["pages_not_fixed"] (fh1, job 040): `[{"page": n, "formulas": [ids], "why": "<plain words>"}]` for pages whose math was read but
could not be tagged (today: math drawn inside a Form XObject, which the page may reuse). The app should tell the teacher these pages still
have untagged math.
It also lists pages whose drawing commands are broken (`why`: "some drawing commands on this page are malformed; rewriting them
could change how the page looks, so nothing on it was tagged"); each formula there is in `formulas_skipped` with why
`page_commands_broken`.

report["pages_with_unread_drawings"] (fh1, job 040): `[{"page": n, "drawings": [{"bbox": [x0, y0, x1, y1], "kind": "table" | "diagram" |
"picture", "marks": k}]}]` for pages that hold a drawing no reading covers: a coordinate plane, a shape, a number line, a table of
values, a fraction model, a labelled picture (`engine/drawings.py`). bbox is in PDF points, origin bottom left. "table" means drawn with
only straight rules (a table or a grid), "diagram" means it has bends or slants, "picture" means an embedded image with text on it. The
app should tell the teacher a person needs to describe these. Left out to keep false alarms few: page rules, frames, one box around
words, tables of plain words, answer-bubble grids, logos and pictures with no text, cover pictures that fill half the page. Checked by
eye on 80 TRAIN/DEV pages (numbers in docs/PROGRESS.md). Known gap: a second drawing beside a flagged one on the same page can be
missed, so read it as "this page has at least these".

**Pages that already have tags (fh4, job 040; `FIX_VERSION` "rules-2").** The fixer now also writes the math words into pages that
already have accessibility tags. It keeps every tag, Alt and ActualText the file has. It cuts the marked piece that holds the math
(words before, math, words after), gives the math its own MCID, and adds a `Formula` element with `Alt` inside the same parent tag,
with the ParentTree updated. Anything it cannot prove safe is left as it was. Existing fields keep their meaning, with one change:
- `report["pages_already_tagged"]`: tagged pages with math where **nothing** was written (before this job: every tagged page with math).
  A page where only some of the math was written is no longer listed here.
- NEW `report["pages_written_into_tags"]`: `[{"page": n, "written": k, "already_spoken": s, "left": l}]`, one entry per tagged page with
  math. `written` = Formula tags added, `already_spoken` = math the file already says in words (its own Alt/ActualText), left alone on
  purpose, `left` = math that was read but not written (sure or not). `written + already_spoken + left` = all math read on that page.
- `report["formulas_written"]` now also holds the ids written into tagged pages.
- `report["formulas_skipped"]` entries on tagged pages keep `"why": "page_already_tagged"` (so the extension's COVERED list still
  works) and add `"tag_why"`, the plain reason:
  `already_spoken` (the file already says it in words) · `tag_has_its_own_words` (its tag has an Alt/ActualText that is not this math) ·
  `already_in_a_formula_tag` · `math_marked_as_decoration` (inside an Artifact) · `math_outside_every_tag` · `inside_form_xobject` ·
  `page_has_no_tag_list` · `two_pages_share_a_tag_list` · `tags_do_not_match` (content and tag list disagree) · `tags_not_nested_properly` ·
  `tag_details_kept_elsewhere` (a named property list) · `text_block_crosses_the_tag` · `text_block_inside_text_block` ·
  `text_outside_a_text_block` · `drawing_state_crosses_the_cut` (a q/Q or colour change would be split) · `drawing_cut_in_half` ·
  `words_inside_the_math` · `math_crosses_two_tags` · `inside_a_figure` (a Figure that also holds words) · `marked_piece_inside_is_cut` ·
  `nothing_drawn_in_the_tag` · `glyph_in_two_formulas` · `cut_on_a_pixel_edge` (cutting one text command could move a glyph that sits
  exactly on a whole or third of a pixel at 150 dpi by one step) · `drawing_next_to_the_math` (a picture, shading or drawn group would
  land behind the math's Alt) · `tag_number_used_twice` (two marked pieces on the page share one MCID) · `command_split_across_streams`
  (a string or word starts in one content stream and ends in the next) · `would_change_a_table_or_list` (the math spans
  table cells, list items or other fixed parts, or would land straight in a row or list) · `tag_kind_not_known` (a PDF 2.0
  tag in its own namespace, whose kind this version does not read) · or the reading's own reason when the reading was not sure.
- For fh2: the site message for `pages_already_tagged` ("already had accessibility tags, so this version left it alone") is still true
  for the pages listed there. `pages_written_into_tags` can show "added k math descriptions to this page's existing tags".
- Checked by `engine/dev/tag_walk.py` (pikepdf, written apart from the fixer) and `engine/dev/tagged_check.py` on every practice file:
  text and order reached through the tag tree are the same, every old tag kept, each piece reached once, pictures the same at 150 dpi,
  fixing twice changes nothing, untagged files byte-identical to before. Numbers: docs/evidence/TAGGED-PAGES.md.

## Data split (decided before any model exists)
- TRAIN: made-up expressions rendered to PDF with several fonts/layouts (answer known by construction) + Massachusetts MCAS math released items 2021–2023 (2019's release page is empty and gone, so it is left out; never say 2019) (their own Alt text = label).
- DEV: MCAS 2024 Grade 10 (the grades 3–8 files that year are information sheets) + the five Q16 fractions in NY 2023 Grade 3. Tune only here.
- FROZEN A: MCAS 2025, grades 3–8 and 10, English (doe.mass.edu/mcas/2025/release/gN-math.pdf). Same publisher, unseen year.
- FROZEN B: other publishers with no labels: New York 2024 + 2025 grades 3–8 released math, plus at least 2 other sources (another state, or openly licensed worksheets made in Word / Google Docs).
  Labels: two separate AI labelers read page IMAGES without seeing our output; disagreements go to a third pass; keep the raw labels. Call it what it is: AI-labeled, not human-labeled.
- FROZEN C (fh4 job 030, Dec 23): 16 openly licensed worksheet and lesson PDFs (not state tests), split BY DOCUMENT from 33 with seed 20261231
  (`python3 -m data.worksheets split`); the other 17 are DEV-3 (practice). Which document is on which side: `split` column of data/worksheets-files.csv.
  Files and labels: ~/Hackathons/_data/forge/frozen/C. 40 pages by seed 20261232. Two separate AI labelers from page images, a third settles. Never run
  the engine, the finder or plain_ai on FROZEN C, and never hand its cases to fh1; the planner orders one scored run after the engine freezes.
  It is an unseen test set. bench/score.py treats every FROZEN C document name as frozen.
- NY 2023 grade 3 (the demo page) is DEV, never reported as a test result.
- Alt text is only used as a label when it describes math (numbers, operators, "over"), not pictures or charts. Log how many were kept and dropped, and why.

## Baselines (scored the same way)
1. What the file gives today: its own Alt/ActualText if present, else its text in stored order. 2. Layout text (pdfminer/pdftotext -layout). 3. OpenDataLoader (free auto-tagger), if it installs within the disk rule.
4. Rules only: our pipeline with simple position rules instead of the trained model. If the model doesn't beat this, say so.
For FROZEN A, baseline 1 must have the Alt text removed (it IS the answer key); say this in every table.

## How the final test is reported (decided Dec 23, 2026, before any engine run on a frozen file)
- For every set (A, B, C) the report prints: labels, found, right with wording allowed, right word for word, can't tell, missed, wrong but said ok, and a
  95% range beside each share. The ranges come from redrawing whole documents 2,000 times (seed 20261222), because pages of one document are alike.
- **"Right with wording allowed" leads. "Right word for word" is always printed beside it, never left out.** Why: the labels say "three times open
  parenthesis" or "negative two" where the app says "three open parenthesis" and "minus two". A listener hears the same math. The list of allowed
  differences is fixed: `engine/dev/wording.py` plus `loose` in `bench/worksheets_report.py`. It may not change after the first frozen run.
- "Right word for word" means what it always meant in `bench/score.py`. Four DEV-3 practice labels leave out "end root"; they stay as they are and count as wrong.
- Shares are of all labels, so what the app misses or can't tell counts against it. Right out of the answers it gave is printed as an extra line.
- Labels on a page that is only a picture (no text in the file) count as missed. The report says how many there are.
- One run per set and engine commit, logged in `bench/RUNS.md`. Command: `bench/run_frozen.py`. Try it on practice files: `python -m bench.run_frozen --rehearse`.
- **Box rule (decided by the planner on Dec 23, 2026, before any scored run on a frozen file; fh4 job 060).** A label is paired with a reading
  in two ways, and both are printed. **The same-height rule leads; the old rule is printed beside it, and the write-up says so.**
  - Old rule: each box as it was drawn, overlap (IoU) of at least 0.50 (`bench/score.match_readings`, unchanged).
  - Same-height rule (`bench/same_height.py`): the label box and the reading box are both rebuilt from the printed letters whose middle lies inside
    them, every letter given the same height (0.2 em under its baseline to 0.7 em over it), then the same 0.50 cut. The two boxes must also share
    letters (at least half of the smaller box's letters), so a label is never paired with a neighbour's math.
  - Why: label boxes and the engine's boxes measure letter height in different ways (PyMuPDF glyph boxes, by-eye boxes, or the publisher's marks,
    against the engine's baseline-to-cap-height boxes). The DEV-4 first look found 16 readings with the right words that overlapped their label
    by 0.48 to 0.49 only because of that. Practice numbers for the engine of job 060: on DEV-4 the same-height rule pairs 65 more labels
    (49 right, 16 can't tell) and loses none; on DEV-3 it pairs 14 more (6 right, 7 wrong but said ok, 1 can't tell) and loses none. The code that made the frozen label boxes measures height in those other ways too (A: publisher marks with glyph and drawing
    bounds; B: drawn by eye; C: snapped to PyMuPDF glyph boxes), so the same thing can happen there.
  - What counts as a right reading does not change. Only which reading is compared with which label. The older two-file form of
    `bench/run_frozen.py` has no PDFs to rebuild boxes from, so it prints the old rule only.

## Fixed PDF: done means
Pixels identical before/after at 150 dpi · opens in Chrome, Preview, Acrobat Reader if present · every "ok" expression is a Formula element with Alt = speech, in reading order ·
no text lost or added · veraPDF PDF/UA shows no NEW failure types (never use the number of failures as a score; a PDF expert warned against that).
