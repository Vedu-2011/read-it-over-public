# Massachusetts math labels

Run `python -m data.labels_ma` from the repo with the packages in [requirements.txt](requirements.txt). Generated files are in `~/Hackathons/_data/forge/labels/`. Each JSONL row has `doc`, `split`, one-based `page`, `id`, PDF-point `bbox`, stored-order `glyphs`, publisher `speech` and `kind`. The local audit JSON contains each Alt decision and the per-file counts.

The extractor follows the PDF structure tree, resolves inherited page references and marked-content IDs, and collects the corresponding positioned glyphs. The expression box also includes vector drawing bounds when the same marks contain them. Some publisher tags cover only part of a visible expression. The extractor preserves that scope and the decoded publisher wording in the JSONL.

A tag can be labeled when the Alt text describes one expression. The rule accepts math-only tokens such as numbers, variable letters, operators, groups and roots. It requires a math operator or a numeric or symbolic `/Formula` tag. It drops charts, geometry descriptions, pictures, links, prose, lists of several expressions and math with no usable glyphs or an ambiguous page association. Each kept row gets one kind. An equality takes precedence, followed by a root, power, mixed number, fraction or other math. The file sample includes 2021–2023 TRAIN and Grade 10 MCAS 2024 DEV. Grade 3–8 MCAS 2024 contains release information only.

## TRAIN and DEV counts

| Document | Split | Alt tags | Kept | Dropped | Prose or picture | List or description | No math operator | No glyphs |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| ma2021g10 | TRAIN | 173 | 86 | 87 | 48 | 36 | 0 | 3 |
| ma2021g3 | TRAIN | 90 | 52 | 38 | 22 | 16 | 0 | 0 |
| ma2021g4 | TRAIN | 77 | 24 | 53 | 23 | 30 | 0 | 0 |
| ma2021g5 | TRAIN | 62 | 32 | 30 | 21 | 9 | 0 | 0 |
| ma2021g6 | TRAIN | 77 | 33 | 44 | 33 | 8 | 3 | 0 |
| ma2021g7 | TRAIN | 103 | 58 | 45 | 36 | 9 | 0 | 0 |
| ma2021g8 | TRAIN | 100 | 43 | 57 | 28 | 18 | 6 | 5 |
| ma2022g10 | TRAIN | 195 | 97 | 98 | 61 | 27 | 10 | 0 |
| ma2022g3 | TRAIN | 72 | 34 | 38 | 15 | 23 | 0 | 0 |
| ma2022g4 | TRAIN | 76 | 27 | 49 | 31 | 18 | 0 | 0 |
| ma2022g5 | TRAIN | 89 | 67 | 22 | 19 | 3 | 0 | 0 |
| ma2022g6 | TRAIN | 54 | 16 | 38 | 31 | 5 | 2 | 0 |
| ma2022g7 | TRAIN | 61 | 17 | 44 | 22 | 16 | 6 | 0 |
| ma2022g8 | TRAIN | 98 | 36 | 62 | 35 | 23 | 4 | 0 |
| ma2023g10 | TRAIN | 167 | 82 | 85 | 49 | 33 | 1 | 2 |
| ma2023g3 | TRAIN | 81 | 44 | 37 | 24 | 12 | 1 | 0 |
| ma2023g4 | TRAIN | 60 | 21 | 39 | 27 | 12 | 0 | 0 |
| ma2023g5 | TRAIN | 87 | 30 | 57 | 23 | 13 | 20 | 1 |
| ma2023g6 | TRAIN | 75 | 46 | 29 | 21 | 7 | 1 | 0 |
| ma2023g7 | TRAIN | 72 | 39 | 33 | 26 | 7 | 0 | 0 |
| ma2023g8 | TRAIN | 103 | 46 | 57 | 36 | 13 | 4 | 4 |
| ma2024g10 | DEV | 213 | 103 | 110 | 60 | 45 | 1 | 4 |

Total across 22 PDFs is **1033 kept** of **2185 Alt tags**. I dropped **1152**.

## 30 kept expressions

| Document, PDF page | Kind | Alt text |
|---|---|---|
| ma2021g10, 9 | equation | y equals minus 1 over 2 x |
| ma2021g3, 6 | equation | 8 multiplied by question equals 48 |
| ma2021g4, 6 | fraction | 1 over 10 plus 7 over 10 |
| ma2021g5, 8 | fraction | 1 over 10 |
| ma2021g6, 6 | fraction | 45 over n plus 10 |
| ma2021g7, 6 | fraction | 2 over 5 |
| ma2021g8, 6 | equation | x to the power of 3 end power equals 27 |
| ma2022g10, 6 | equation | x equals minus 1 |
| ma2022g3, 7 | equation | 36 divided by 9 equals p |
| ma2022g4, 6 | equation | 3 over 5 plus 2 over 6 equals 5 over 11 |
| ma2022g5, 6 | other | 6 plus 4 plus 3 |
| ma2022g6, 21 | equation | 0.34 plus 5.2 equals 8.6 |
| ma2022g7, 6 | fraction | one over two |
| ma2022g8, 6 | root | square root of 20 |
| ma2023g10, 6 | exponent | 6x to the power of 2 end power plus 15 x |
| ma2023g3, 8 | equation | 13 multiplied by 8 equals c |
| ma2023g4, 9 | fraction | 5 over 6 |
| ma2023g5, 8 | fraction | 1 over 100 |
| ma2023g6, 6 | equation | 6 y minus 18 equals 42 |
| ma2023g7, 6 | equation | 1 over 5 equals 12 over w |
| ma2023g8, 10 | exponent | 9.938 multiplied by 10 to the power of 6 end power |
| ma2024g10, 6 | equation | f of n equals 3 n plus 1 |
| ma2021g10, 10 | equation | y equals 2 |
| ma2021g3, 6 | fraction | 7 over 8 |
| ma2021g4, 7 | equation | b equals 1 multiplied by 2 |
| ma2021g5, 18 | fraction | 3 over 4 |
| ma2021g6, 7 | other | 7110 divided by 90 |
| ma2021g7, 7 | fraction | minus 35 dot left parenthesis 5 over 7 right parenthesis |
| ma2021g8, 6 | fraction | 1 over 3 |
| ma2022g10, 8 | exponent | 8 x squared + 16 x + 24 |

## 30 dropped descriptions

The dropped column shows short opening fragments.

| Document, PDF page | Rule | Alt text fragment |
|---|---|---|
| ma2021g10, 1 | picture or prose | Logo for Massachusetts Department… |
| ma2021g3, 2 | picture or prose | Seal for Massachusetts. |
| ma2021g4, 4 | picture or prose | Crossed out calculator icon. |
| ma2021g5, 5 | picture or prose | Sample answer grids showing… |
| ma2021g6, 6 | picture or prose | vert 4 vert greater… |
| ma2021g7, 6 | picture or prose | Circle divided into 5… |
| ma2021g8, 7 | picture or prose | Empty answer grid. |
| ma2022g10, 1 | picture or prose | Logo of Massachusetts Department… |
| ma2022g3, 2 | picture or prose | Seal for Massachusetts |
| ma2022g4, 2 | picture or prose | Logo for the Commonwealth… |
| ma2022g5, 6 | list or description | Technical illustration of a… |
| ma2022g6, 1 | picture or prose | Massachusetts Department of Elementary… |
| ma2022g7, 2 | picture or prose | Massachusetts State Seal |
| ma2022g8, 6 | list or description | Matrix showing a horizontal… |
| ma2023g10, 2 | list or description | Logo for D E… |
| ma2023g3, 7 | picture or prose | Illustration of a bucket… |
| ma2023g4, 6 | picture or prose | Diagram showing cookies arranged… |
| ma2023g5, 6 | picture or prose | 11 multiplied by fraction… |
| ma2023g6, 6 | picture or prose | vert minus 24 vert |
| ma2023g7, 7 | list or description | Spinner diagram showing a… |
| ma2023g8, 6 | picture or prose | Diagram of a cylinder… |
| ma2024g10, 7 | list or description | Line diagram showing two… |
| ma2021g10, 6 | list or description | Coordinate plane diagram showing… |
| ma2021g3, 6 | list or description | Row 1 blank, rows… |
| ma2021g4, 6 | list or description | Diagram showing a circle… |
| ma2021g5, 7 | list or description | Illustration of a plate… |
| ma2021g6, 6 | picture or prose | vert minus 4 vert… |
| ma2021g7, 7 | list or description | -35, 5 over 7 |
| ma2021g8, 11 | picture or prose | overline 83 4.0 |
| ma2022g10, 2 | picture or prose | Seal of the Republic… |

## Publisher wording and tag scope checked against the page image

| Document, PDF page, label ID | Finding |
|---|---|
| ma2023g4, 25, `p25-ma1` | The printed fraction is 2/8. Its Alt says “2 over 3.” |
| ma2022g10, 20, `p20-ma1` through `p20-ma5` | The printed function notation uses `f(x)` or `g(x)`. The five Alt strings say “right parenthesis x left parenthesis.” |
| ma2021g8, 6, `p6-ma1` | The Alt correctly includes “equals 27.” Its marked glyphs cover only the printed `x³`. |
| ma2022g4, 25, `p25-ma2` and `p25-ma4` | The rendered fractions match their Alt. In each case the marked glyphs omit the numerator. |

I kept the original labels, including the mismatches. The comparisons identify observed cases and give no estimate of the publisher error rate.

## Frozen A counting

The frozen run goes through `bench.score --frozen --ma-counts-only` using the committed TRAIN/DEV rule. It emits per-file counts only and records the run in [bench/RUNS.md](../bench/RUNS.md).

| Document | Alt tags | Kept | Dropped |
|---|---:|---:|---:|
| ma2025g3 | 72 | 36 | 36 |
| ma2025g4 | 80 | 36 | 44 |
| ma2025g5 | 78 | 41 | 37 |
| ma2025g6 | 71 | 31 | 40 |
| ma2025g7 | 99 | 63 | 36 |
| ma2025g8 | 89 | 39 | 50 |
| ma2025g10 | 181 | 82 | 99 |

## DEV-2 (Dec 23, written by lane fh4)
About 30 pages of New York 2023 grades 4-8 (not frozen), chosen by `bench/sample_pages.py dev2` (seed 20261222) before any page was looked at.
Labels are AI labels (Claude, read from page pictures with a point grid, never from PDF text or engine output). File:
`~/Hackathons/_data/forge/labels/dev2.jsonl` (outside git). Boxes are by eye on a 50-point grid, so they are good to a few points, not exact.
Rule: label every fraction, mixed number, equation, expression, inequality, root, percent and coordinate pair. Bare whole numbers and
single variables are not labeled, and neither are table cells or text-only answers. Of the 30 pages, 18 had no math to label
(cover, directions, tables, pictures, word-only questions): that is by the sampling rule, not a mistake.

## Frozen B sampling run (Dec 23, 2026)
Run with the rule in `bench/sample_pages.py`, committed before any Frozen B label existed. The 17 documents were ny2024g3–g8, ny2025g3–g8, ck7u6, ck7u7, ok2425g6, ok2425g7, ok2425g8. It gave 40 pages. The page list and all labels stay outside git. Labeling goes in sample order and stops at 200 expressions.

## Frozen B pass 1 (Dec 23, 2026)
Pass 1 was done by Claude (an AI), from rendered page images only, never from PDF text or engine output. All 40 sampled pages were labeled, in sample order, so the 200-expression stop rule never triggered. It gave 74 expressions, labeled with the same rule as DEV-2 (decimals alone, bare whole numbers, single variables, table cells and figure labels are not labeled). Boxes are by eye and good to a few points. The file is `labels/frozen_b/pass1.jsonl` outside git, labeler `claude-pass1-ai`. Pass 2 must be done by a different tool, not Claude, working from the same page images, then a third pass settles disagreements. These are AI labels, not human labels. Frozen content is not quoted anywhere in git.

## DEV-3 and FROZEN C: real worksheets (Dec 23, 2026, lane fh4, job 030). Written BEFORE any page was looked at.
Sources: 33 openly licensed worksheet and lesson PDFs from 6 publishers (data/worksheets.csv, data/worksheets-files.csv;
`python3 -m data.worksheets fetch|check|split|sample|render`). Split by document with seed 20261231: 17 DEV-3, 16 FROZEN C.
40 pages from each half with seed 20261232, pages with no math kept.

THESE ARE AI LABELS, NOT HUMAN LABELS. Labelers read rendered page pictures with a point grid only, never PDF text, PDF tags or
engine output.
- What to label: every fraction, mixed number, equation, inequality, expression with an operator, power, root, percent, ratio and
  coordinate pair. Not labeled: bare whole numbers, bare decimals, single letters, table cells, figure and axis labels, page numbers.
- At most 15 expressions per page, in reading order (top to bottom; left column before right). A page with more gets
  `"more": true` in the page list. This keeps dense textbook pages from swamping the sample; scores only count labeled expressions.
- Speech in the app's spoken style (docs/CONTRACTS.md), lowercase words. `kind` is one of the scorer's kinds (fraction, mixed number,
  exponent, root, equation, other); `detail` says more (inequality, expression, point, percent, ratio).
- Box: drawn by eye on the grid (PDF points, origin bottom left), then tightened by `bench/snap_boxes.py` to the union of the glyph
  boxes whose centres fall inside the drawn box (positions only; it never reads which characters they are). If no glyph is inside,
  the drawn box stays.
- FROZEN C: labeler 1 is this Claude session; labeler 2 is a fresh Claude session that has not seen labeler 1's file; a third fresh
  session looks only at the expressions where the two differ and settles them. Agreement between 1 and 2 is written down.
  Raw labels from all three are kept in ~/Hackathons/_data/forge/frozen/C/labels/.

### FROZEN C results (Dec 23, 2026). Counts only; no frozen expression or reading is written in this repo.
- Box snapping also keeps thin drawn rules (fraction bars) that sit inside the drawn box, so a stacked fraction's box covers its bar.
- AI labeler 1: 208 expressions. AI labeler 2: 208 expressions. Both found 17 of the 40 pages had no math they would label.
- Paired by box (`python3 -m bench.label_agree`, same pairing as the scorer, overlap at least 0.5): 183 pairs, so 25 expressions only
  labeler 1 marked and 25 only labeler 2 marked. Of the 183 pairs, 182 had the same kind, 142 had the same speech after the
  scorer's normaliser, and 155 had the same speech once grouping words (open, close, parenthesis, quantity, of, and) were ignored.
  Full agreement (same box, kind and loose speech): 155 of 233 distinct expressions, 67%. 78 cases went to the third session.
- Third AI session (settler, page pictures and the two rows only): kept labeler 1's row 22 times, labeler 2's row 17 times, kept a
  box and rewrote the speech 14 times, dropped 25 (mostly the worse of two boxes on one expression, where the box cut off part of it or took in words, and the other row was kept).
- Final file `frozen/C/labels/final.jsonl`: 208 expressions on 23 pages (17 pages with no math), none over the 15-per-page cap.
  It passes `bench.score.read_jsonl(..., frozen=True)`.
- From the PDF tags alone (`python3 -m data.spoken_tags`, no engine, no finder, no model): 122 of the 208 expressions sit in PDFs
  with a structure tree, and 0 of 208 are covered by a tag whose Alt or ActualText holds spoken math words. Rows stay outside git
  in `frozen/C/labels/spoken-tags.jsonl`.
- Nothing ran the engine, the finder or plain_ai on FROZEN C. The planner orders one scored run after the engine freezes.
- Box check after settling (glyph positions only, no engine): 4 of the 208 final boxes hold no digit or math sign, so they may sit
  beside their math (the same slip moved 2 DEV-3 boxes about 30 points). I left them as they are for the planner to decide; ids
  are in `frozen/C/labels/box-check.jsonl`, outside git.

## DEV-4: fresh worksheets, first look (Dec 23, 2026, lane fh9, job 030). Written BEFORE any page was looked at.
Sources: 12 openly licensed worksheet and lesson PDFs from 7 makers that are not in DEV-3, FROZEN C or the state-test sets
(data/worksheets4.csv, data/worksheets4-files.csv; `python3 -m data.worksheets4 fetch|check|sample|render`). Maker programs from the
PDF producer field: Word 6, LaTeX 4, InDesign 1, Prince 1. I found no openly licensed Google Docs file I was allowed to fetch (see the
job handoff). 40 pages with seed 20261241 (rule in data/worksheets4.py, committed before sampling), pages with no math kept. The
sample is bench/dev4-sample.json.

THESE ARE AI LABELS, NOT HUMAN LABELS. Same rules as DEV-3 above (what to label, the 15 per page cap, spoken style, kinds, boxes
drawn on the grid then snapped by `bench/snap_boxes.py`). Labeler 1 and labeler 2 are two separate fresh Claude sessions that see
only the page pictures and these rules, never PDF text, tags or engine output, and never each other's file. A third fresh session
sees only the expressions where the two differ (`bench.label_agree`) and settles them. The settled file is bench/dev4.jsonl; its
sha256 goes in bench/dev4-labels.sha256 and is committed BEFORE the engine runs on any DEV-4 page. Raw passes stay in
~/Hackathons/_data/forge/worksheets4/labels/.

Result (written after labeling, before any engine run): both labelers gave 293 expressions on 25 of the 40 pages (15 pages have
no math that the rules count). Tightening the boxes needed two fixes, both found by comparing tightened boxes with the drawn
ones, before any engine run: glyph heights come from the font size (`pymupdf.TOOLS.set_small_glyph_heights`), because Word's math
fonts report boxes about 4 times taller than the ink; and a single glyph more than twice the size of the drawn box is ignored (one
131-point glyph on im-summer6 p12). After both, every one of the 586 tightened boxes overlaps
its drawn box at least 0.47. Paired by box (`python3 -m bench.dev4_labels agree`, the scorer's pairing, overlap at least 0.5): 282 pairs, all with
the same kind; 279 also had the same words. 25 cases went to the third session: 3 wording differences ("square feet" or "feet
squared" on kpu-decimals p2) and 11 + 11 one-sided items. The one-sided items look like the same 11 expressions labeled by both, with
boxes that overlap less than half: 6 fractions inside a picture on map-soup p20 (no text there, so the boxes could not be tightened),
one fraction on otu-fractions p1 and 4 expressions on wmcs-algebra p38. So the passes agreed on 279 of about 293 expressions (95%).
This agreement is much higher than DEV-3's 67% because both labelers are the same model reading the same detailed rules, not two
different people or tools. So it shows the labels are consistent, not that they are right. Both labelers' tool calls were checked
afterwards: neither opened the other's file, a PDF, engine output or a frozen path. The third session settled twice: first a list
of 19 differences (kept in labels/settled-round1.jsonl), then, after the glyph-height fix changed the boxes, the new list of 25 that
the locked file uses. Both rounds were before any engine run. (Note added after the run; the labels did not change.)

## DEV-5: 16 more fresh worksheets, first look (Dec 23, 2026, lane fh9, job 040). Written BEFORE any page was looked at.
Sources: 16 openly licensed worksheet and textbook PDFs from 6 makers that are not in DEV-3, DEV-4, FROZEN C or the state-test
sets (data/worksheets5.csv, data/worksheets5-files.csv; `python3 -m data.worksheets5 fetch|check|overlap|sample|render`). Licenses:
Creative Commons (13), UK Open Government Licence v3.0 (3); the license sentence is inside every PDF. Maker programs from the PDF
producer field: InDesign 8, Word 5, Prince 3. Sources looked at and left out, with the reason, are in data/worksheets5-rejected.csv;
again I found no openly licensed Google Docs file I was allowed to fetch. 50 pages with seed 20261251 (rule in data/worksheets5.py,
committed before sampling in 2c02f03), pages with no math kept. The sample is bench/dev5-sample.json.

THESE ARE AI LABELS, NOT HUMAN LABELS. Same rules and the same method as DEV-4 above: two separate fresh Claude sessions see only
the page pictures and these rules (never PDF text, tags, engine output, a frozen path, or each other's file); boxes drawn on the
grid, then tightened by `bench/snap_boxes.py` (`python3 -m bench.dev5_labels snap`); a third fresh session sees only the differences
(`python3 -m bench.dev5_labels agree`) and settles them. The settled file is bench/dev5.jsonl; its sha256 goes in
bench/dev5-labels.sha256 and is committed BEFORE the engine runs on any DEV-5 page. Raw passes stay in
~/Hackathons/_data/forge/worksheets5/labels/.

Result (written after labeling, before any engine run): pass 1 gave 151 expressions and pass 2 gave 153. Tightened to the glyphs:
121 and 116 boxes (the rest sit on pictures or text with no usable glyph and keep the drawn box); 0 were moved by a CropBox
corner, because no sampled page has one. Every tightened box overlaps its drawn box by at least half, except one small fraction on
alfm5 p120, which moved about 10 pt onto its glyphs. Paired by box (`python3 -m bench.dev5_labels agree`, overlap at least 0.5):
134 pairs; 131 have the same kind, and all 134 have the same words. 39 cases went to the third session: 3 kind differences, plus
17 items only in pass 1 and 19 only in pass 2. It kept pass 1 for 10 and pass 2 for 8, and dropped 21. Of the drops, 15 were the
same expression labeled by both with boxes overlapping less than half (mostly the long-division layouts on alfm3 p110 and alfm5
p56, where pass 1's box took in the working rows), and 6 should not be labeled under the rules: 4 percents printed inside pictures
on alfm4 p35 (pass 2), and the bare signed numbers −15 (siy-gr8a p137) and −40 °C (sta-2024mlp3 p6) (pass 1). The page notes in
bench/dev5-pages.json are pass 1's, so two of them still say a negative number was labeled; the label counts beside them are the
settled ones. Locked file: 149 expressions on 16 of the 50 pages (equation 76, other 37, fraction 25, mixed number 8, exponent 3),
from 9 of the 16 documents. The other 34 pages have only bare numbers, numbers inside table cells, figures, word problems written
in words, or blank space, so the rules give them no labels. Readings on those pages still count when looking for wrong but ok.
4 pages hit the 15-label cap (alfm5 p56 and p120, siy-gr9a p42, osbc-m8mod4 p225). Of the 5 Word files, only im-partwhole has
labeled math (3 expressions), so DEV-5 says little about Word's math font. As in DEV-4, the high agreement shows the labels are
consistent, not that they are right: both labelers are the same model reading the same rules. All three sessions' tool calls
were checked afterwards. None opened the other pass's file, a PDF, engine or bench code, or a frozen path. The labelers wrote
crops only to their own /tmp folders.
