# Outside readers: are the formula words really in the fixed PDF?

Programs that are not ours opened every fixed practice file and the original next to it. This is programs reading
the file: pdf.js, PDFium, macOS PDFKit + CoreGraphics, Chromium's accessibility tree, qpdf and veraPDF.
**No screen reader was tried and no screen reader user took part.**

**Result (engine/ exactly as in `next` at e54176a, tree 2003ebb; this branch adds only the readers):** of the 11,466 sure
readings written into the fixed files, pdf.js finds 11,347 as the Alt of exactly one Formula tag with the right
words on each side (10,727 by page position, 620 matching the original file's own order), PDFium and Apple's
tag tree find 11,289. The other 180 readings are each explained below: 84 are our fix reading a bracket or a
neighbouring line in the wrong place (findings for the engine); the rest come from the original file's own drawing
order, from the check itself, or (3) from a PDFium box too thin to place. Chromium's accessibility tree and PDFKit's
text never give a formula's Alt, only its drawn letters, so they say no to every reading on both the original and
the fixed file; that is those readers, not the file. Page text kept every letter, page pictures in PDFium are
identical, links, bookmarks, labels, language and title are the same; outside the formulas, the one change a reader
shows is that Chromium now reads 21 picture labels the publisher had already written (two umsmp files, explained
below). qpdf warnings went down from 4,076 to 0. veraPDF finds fewer failed checks in total in every file, but
in orcca-p1 and wallace-algebra our new Alt text has no language (a real gap, for the engine), and two other
veraPDF rules count a little higher in three files (see Warnings).

Check it yourself (about two hours, most of it Chromium; `--no-chrome` takes about 30 minutes):

```
cd ~/Hackathons/work/forgehacks--proof
~/Hackathons/ForgeHacks/.venv/bin/python -m outside_readers.run                      # this branch's engine
~/Hackathons/ForgeHacks/.venv/bin/python -m outside_readers.run --engine origin/tagged # any engine commit
```

It writes `results.json`, `summary.json` and `tables.md` to `/tmp/fh12-outside/<engine>/`. Saved fixes and reader
output there are reused only when the engine/ folder (its git tree) and the file list are the same; `--fresh` redoes all. This run's copy:
[`outside-readers/tables-e54176a.md`](outside-readers/tables-e54176a.md) (every no listed with its reason) and
[`outside-readers/summary-e54176a.json`](outside-readers/summary-e54176a.json).

## Files

51 practice files, the practice side only: NY 2023 grades 3 to 8 (6), MA 2021 to 2024 grades 3 to 8 and 10 (28),
and the 17 DEV-3 practice worksheets from `data/worksheets-files.csv`. No frozen file or frozen label was opened:
`outside_readers/files.py` refuses any path with "frozen" in it, and any worksheet that is not in the
`worksheets/dev3/` folder or not on the practice list.

The fix wrote formulas into 8 of them (NY grades 3 to 8, orcca-p1, wallace-algebra). In the other 43 every sure
reading is on a page the publisher already tagged, and this engine does not write into tagged pages (3,731 sure
readings "not written on purpose: page_already_tagged"; ma2024 grades 3 to 7 have no sure reading at all). For those
43 files only the "nothing else changed" checks apply. Two of them, umsmp-8ch1 and umsmp-8ch7, are not fully tagged:
the publisher tagged 78 of 80 pages and set `/Marked false`; the fix tags pages 1 and 2 (text paragraphs, no
formula) and sets `/Marked true`.
The `tagged` branch writes into tagged pages too; see "Second engine" below.

## Readers

| Reader | On this Mac | Used for |
|---|---|---|
| pdf.js 6.5.438 (pdfjs-dist, Node 26.3.0) | yes | tag tree with Alt, text, boxes, links, form fields, bookmarks, page labels, language, title |
| PDFium 161.0.8216.0 (pypdfium2 5.16.0) | yes | tag tree with Alt, text by mark id, boxes, links, bookmarks, labels; page pictures at 150 dpi |
| macOS PDFKit + CoreGraphics (macOS 26.6) | yes | tag tree order and Alt (CoreGraphics), page text, links, fields, bookmarks, labels, title (PDFKit); page pictures at 150 dpi |
| Chromium accessibility tree (Playwright's Chromium 161.0.8219.4, chrome://accessibility) | yes | what Chrome's PDF viewer hands to assistive tech: page text, page count |
| qpdf 12.4.4 | yes | structure check (`qpdf --check`) |
| veraPDF 1.30.0 | yes | PDF/UA-1 rules (`-f ua1`) |
| poppler (pdfinfo, pdftotext, pdftoppm) | **no** | not installed; not installed by me |
| MuPDF (mutool), Ghostscript (gs) | **no** | not installed; not installed by me |

## Table 1: is each sure reading there, once, in the right place?

For each sure reading the fix wrote: the reader must give the reading's words as the Alt of a Formula tag on that
page, exactly as many times as the engine wrote them on that page, and the words the reader gives just before and
just after the tag must sit on that side of the formula on the page (same line: left to right; otherwise top to
bottom; from that reader's own boxes). **kept order** = found and once, but one side is only confirmed by the
original file: the same words come right there in the same reader's text of the ORIGINAL page, and the boxes do not
show page order. In the samples I looked at these are two-column pages: the next words are the next column
("LCM for x's is 12" beside a system in wallace p149; exercise "7." in the right column of orcca p149).

| Reader | yes | kept order | no | cannot tell |
|---|---:|---:|---:|---:|
| pdf.js tag tree | 10,727 | 620 | 119 | 0 |
| PDFium tag tree | 10,698 | 591 | 177 | 0 |
| Apple CoreGraphics tag tree | 10,698 | 591 | 177 | 0 |
| Chromium accessibility tree | 0 | 0 | 11,466 | 0 |
| macOS PDFKit text | 0 | 0 | 11,466 | 0 |

Per file (yes / kept order / no / cannot tell), files where the fix wrote formulas:

| File | written | pdf.js | PDFium | Apple tag tree | Chromium | PDFKit text |
|---|---:|---|---|---|---|---|
| ny2023g3 | 31 | 27 / 4 / 0 / 0 | 27 / 3 / 1 / 0 | 27 / 3 / 1 / 0 | 0 / 0 / 31 / 0 | 0 / 0 / 31 / 0 |
| ny2023g4 | 20 | 17 / 3 / 0 / 0 | 17 / 2 / 1 / 0 | 17 / 2 / 1 / 0 | 0 / 0 / 20 / 0 | 0 / 0 / 20 / 0 |
| ny2023g5 | 34 | 27 / 6 / 1 / 0 | 27 / 6 / 1 / 0 | 27 / 6 / 1 / 0 | 0 / 0 / 34 / 0 | 0 / 0 / 34 / 0 |
| ny2023g6 | 36 | 32 / 4 / 0 / 0 | 32 / 0 / 4 / 0 | 32 / 0 / 4 / 0 | 0 / 0 / 36 / 0 | 0 / 0 / 36 / 0 |
| ny2023g7 | 32 | 27 / 5 / 0 / 0 | 27 / 2 / 3 / 0 | 27 / 2 / 3 / 0 | 0 / 0 / 32 / 0 | 0 / 0 / 32 / 0 |
| ny2023g8 | 37 | 31 / 6 / 0 / 0 | 29 / 0 / 8 / 0 | 29 / 0 / 8 / 0 | 0 / 0 / 37 / 0 | 0 / 0 / 37 / 0 |
| orcca-p1 | 4,514 | 4141 / 285 / 88 / 0 | 4116 / 270 / 128 / 0 | 4116 / 270 / 128 / 0 | 0 / 0 / 4514 / 0 | 0 / 0 / 4514 / 0 |
| wallace-algebra | 6,762 | 6425 / 307 / 30 / 0 | 6423 / 308 / 31 / 0 | 6423 / 308 / 31 / 0 | 0 / 0 / 6762 / 0 | 0 / 0 / 6762 / 0 |

How to read the rows:

- **Apple's tag tree** gives the tag order and each Formula's Alt (read by CoreGraphics' own parser,
  `CGPDFDocument`). It has no text or box API under a tag, so the words and boxes around each tag come from PDFium
  by mark id. Its counts match PDFium's exactly, which says Apple's parser sees the same tags, the same order and
  the same Alt words. Its place check is not independent of PDFium.
- **macOS PDFKit text** is `PDFPage.string`: the drawn letters only. It never reads Alt, so every reading is a no
  there. That is the reader, not the file: it reads "4 5" for a fraction before and after the fix.
- **Chromium accessibility tree** gives the drawn text (PDFium's text, put into paragraphs by Chromium). It does not
  use the tags for text, so the Alt words never appear and every reading is a no. That is the reader, not the file:
  ny2023g3 p18 reads "Which fraction is equivalent to ? 2 8" before and after the fix. Chromium does use a tag's Alt
  for a picture once the file says it is tagged (see umsmp below), so it reads the tags for pictures, not for text.

## Every no, and whose fault it is

I looked at all 180 readings that got a no from pdf.js or PDFium on rendered crops (blue = the formula, red = the
neighbour box from the reason), and Apple's 177 are the same readings as PDFium's. Then a rule sorted them, using the
fact that the fix never moves drawing commands (checked below), so the order of marks in the page's content stream is
the original drawing order: `outside_readers/explain.py`.

| Cause | readings | pdf.js | PDFium (= Apple) | Whose fault |
|---|---:|---:|---:|---|
| **fix moved it**: the words read next to the formula are drawn on the other side of it in the original | 84 | 84 | 84 | **our file** (engine) |
| **drawn that way in the original**: tag order agrees with the original's drawing order; the source draws those words there | 45 | 26 | 42 | our file kept the source's order |
| **drawn on top of the formula**: the next mark sits inside the formula's box (a check mark over "=") | 48 | 9 | 48 | the check: there is no before or after |
| **reader's box too thin**: PDFium gives the next text piece a box about 1 point tall | 3 | 0 | 3 | the reader (pdf.js says yes) |

Where they are: orcca-p1 129, wallace-algebra 33, NY grade 8 8, grade 6 4, grade 7 3, grades 3, 4 and 5 one each.
When both readers say no, they give the same cause every time.

What each looks like (checked by eye):

- **fix moved it (84).** A glyph drawn just before the formula in the same line is read after it. orcca-p1 p125
  (exercise "10(4/5)"): the original reads `+ 10 ( 4 5 )`, the fixed file reads `+ 10 [four fifths] ( )`; the content
  stream has mark 17 `(` before marks 18 to 20 (the fraction) but the tags put 17 after. Same for system braces
  (orcca p283: `29. [y = 4x − 5] { [y = −1]`), point brackets (p282 `The point [eight fifths] ( ; 4 5)`), radical
  indexes and the end of an earlier fraction. Also lines swapped inside table cells: wallace p346 reads
  `(x−2)(x−3)=0` before `x²−5x+6=0`, p141 reads `y=−5+2` before `y=−5−2(−1)`, p91 moves `x = −1 / 0 / 1` away from
  their `; y = …`, p184 swaps two lines of exponent rules; orcca p215 a chart label.
- **drawn that way in the original (45).** NY question numbers drawn last on the page, so the words after the last
  formula are "28 29 Page" at the top left (ny2023g3 p18, g4 p10, g6 p7/p9/p14, g7 p8/p15/p22, g8 p8/p9/p12/p21/p29);
  a display formula drawn after the question below it (ny2023g6 p12, g8 p27); a fraction drawn after the sentence it
  sits in, so "centimeter wide?" to its right comes before it (ny2023g5 p9); orcca word labels under an equation
  ("bill plus 19% of bill is $150", p85, p110, p355) drawn in between the formula's parts; the next column or grid
  item in orcca; point labels on a graph drawn in their own order (wallace p483). In wallace p313 the formula is the
  top piece of a tall bracket and the next words are the fraction inside it; the page test cannot place that one
  (the check, not the file). "Drawn that way" means the next words are drawn on the side the tags put them, or among
  the formula's own marks.
- **drawn on top (48).** orcca's worked answers put a check mark ✓ over the "=" of the checked equation (p44, p104,
  p105, p110 and others). It is read right after the formula, which is fine; the page has no before or after for it.
- **too thin (3).** ny2023g8 p9 e1 and e2, wallace-algebra p19 e11: PDFium's box for the next text piece is about
  1 point tall, so the line test cannot tell its line. pdf.js says yes to the same three readings.

For the engine (fh1): the 84 "fix moved it" readings are the real problem this check found. The rule that places a
Formula at its host glyph should keep any glyph drawn before the formula's first glyph, in the same mark, ahead of
the Formula tag.

## Everything else: did anything else change?

Compared before and after for all 51 files:

- page count and page text: pdf.js, PDFium, PDFKit and Chromium;
- links, bookmarks, page labels, language and title: pdf.js, PDFium and PDFKit (whatever each reports). PDFium shows
  a link inside the file only as "other", so links to other pages are checked properly by pdf.js and PDFKit only;
- form fields: pdf.js and PDFKit, by field name (not by value or position). PDFium is not asked for fields;
- the tags a file already had: pdf.js on every file that had tags; PDFium only where the original says
  `/Marked true` (PDFium reads no tags from umsmp-8ch1 and 8ch7 before the fix, and the NY books had none);
- page pictures at 150 dpi in two renderers (PDFium and CoreGraphics), 2,335 pages each.

- **40 of 51 files: everything the same** in every reader, except qpdf warnings that went away (Warnings below).
  The other 11: the 8 files the fix wrote into (text order
  and CoreGraphics edge pixels, below), ma2024g4 (veraPDF can open only the fixed file, see Warnings), and umsmp-8ch1
  and umsmp-8ch7 (Chromium now reads picture labels the publisher already wrote, below).
- **Links, form field names, bookmarks, page labels, language, title: the same in all 51 files**, in every reader
  above that reports them.
- **Tags already in the file: unchanged** on every already-tagged page (pdf.js; PDFium where it reads them).
- **Text: same letters, new order** on some pages of the 8 files the fix wrote into. pdf.js text is the same in all
  51. PDFium's text changes order on 17 pages (ny2023g6 1, ny2023g8 2, wallace 14), and Chromium's on the same 17
  pages (it uses PDFium's text): ny2023g6 p14 now reads
  `when 5 + and ? 3` where the original read `when and ? 5 + 3`, and on all 14 wallace pages only spaces and line breaks
  move. PDFKit's text follows the new tags on 337 pages across all 8 files (orcca 148, wallace 155, NY 34), for
  example the answer table at the end of each NY book. No letter is added or lost.
- **Chromium reads 21 picture labels it did not read before** (umsmp-8ch1: 20 pictures on 15 pages; umsmp-8ch7: 1).
  Before the fix it said "Unlabeled image"; after, it reads the Figure tag's Alt that was already in the original:
  "Product Shot 1" on 8ch7, and on 8ch1 a web address the publisher left as the label of a lined-paper picture. The
  fix wrote no formula into these files, but it sets /MarkInfo /Marked from false to true, and Chromium uses a file's
  tags only when that is true. The publisher's Figure tags and their Alt are the same before and after (pdf.js); the
  fix only adds tags for pages 1 and 2. Setting the flag on a file whose pages are now all tagged is right (veraPDF
  rule 6.2-1 goes away), but it is a change that reaches the accessibility tree, so it is listed here. Those 16 pages are the only Chromium text changes outside the 8 files.
- **PDFium pictures: 0 pages differ** out of 2,335.
- **CoreGraphics pictures: 13 pages differ in 7 files** (NY p2 of every grade, the last page of every grade, one
  pixel on orcca p378): 55 pixels on NY p2, at most 1,154 pixels on a last page (ny2023g6 p34). Measured on the
  difference images (not in the saved tables): the largest change is 49 of 255 on NY p2 and at most 12 of 255 on the
  last NY pages. Nothing is visible, even at 4× contrast. On every one of those pages the
  drawing commands are exactly the same once the tag marks (BDC/BMC/EMC) are left out (pypdf), so this is CoreGraphics
  smoothing glyph edges differently inside a mark, not a changed page.

## Warnings: fewer in total, but three veraPDF rules go up in three files

- **qpdf `--check`: never more.** 28 files went from exit 3 (warnings) to exit 0; total warnings 4,076 → 0. No file
  has a warning after that it did not have before.
- **veraPDF PDF/UA-1: in every file, the number of failed rules and the total of failed checks are never higher
  after.** NY files lose rule 6.2-1 (MarkInfo Marked); umsmp-8ch1 and 8ch7 lose 6.2-1 and 7.1-3. But counted rule
  by rule (failed checks are saved per rule), **three files have a rule with more failed checks after**:

  | File | rule | before | after | what the rule says |
  |---|---|---:|---:|---|
  | orcca-p1 | 7.2-22 | 0 | 4,514 | language of Alt text must be known |
  | orcca-p1 | 7.2-34 | 72,261 | 72,344 | language of page text must be known |
  | orcca-p1 | 7.21.7-1 | 5 | 56 | every glyph needs a ToUnicode mapping |
  | wallace-algebra | 7.2-22 | 0 | 6,762 | language of Alt text must be known |
  | wallace-algebra | 7.2-34 | 94,108 | 95,070 | language of page text must be known |
  | wallace-algebra | 7.21.7-1 | 22 | 770 | every glyph needs a ToUnicode mapping |
  | ny2023g6 | 7.21.7-1 | 1 | 2 | every glyph needs a ToUnicode mapping |

  In the same files 7.1-3 ("content tagged or marked as artifact") falls by far more (orcca 453,543 → 379,763,
  wallace 108,584 → 11,232, ny2023g6 1,662 → 938), so the totals go down (orcca 525,819 → 456,685, wallace
  202,719 → 113,837, ny2023g6 1,692 → 968). No other file has any rule go up.
  - **7.2-22 is a real gap in our file.** orcca-p1 and wallace-algebra have no document language (no `/Lang` in
    the original), so the language of each new Formula Alt cannot be known: one failed check per Formula (4,514 and
    6,762, the number of readings written). For the engine: put `/Lang` on the Formula (or its Div) when the
    catalog has none, without touching the document's own language.
  - **7.21.7-1 looks like counting, not a lost mapping.** The fonts and their ToUnicode maps are byte-for-byte the
    same before and after in all three files (pypdf). On ny2023g6 veraPDF flags the same glyph (FrutigerLTStd-Roman
    code 31, page 24) once before and twice after; its report lists the glyph with a different mark id each time, so
    once the text sits in separate marked pieces the same glyph is counted once per piece. I did not run the same
    trace on orcca and wallace.
  - **7.2-34** rises by 0.1 % (orcca) and 1 % (wallace) in files with no document language, where every text item
    fails. Probably the same effect: text split into more marked pieces is more items. Not traced.
  - ma2024g4: veraPDF could not open the original ("unknown type of p…", a parse error). It opens the fixed file and
    finds the same 2 rules (5-1, 7.21.4.2-2) as every other MA 2024 file.

## Second engine (`tagged`)

Not run. When this job ran, `origin/tagged` (05a4efe) had no handoff yet; its last progress line was "step 7
(numbers + evidence) done · next: merge origin/next, full tests, guard, handoff". Once it has one, run:

```
cd ~/Hackathons/work/forgehacks--proof
~/Hackathons/ForgeHacks/.venv/bin/python -m outside_readers.run --engine origin/tagged
```

It exports that branch's engine/ folder into `/tmp/fh12-outside/origin-tagged/engine-src`, fixes the same 51 files
with it, reads them with the same readers and writes `tables.md` there; that is Table 2.

## Limits

- Accessibility tree, not a screen reader. Nothing here says what JAWS, NVDA or VoiceOver would speak.
- "Sure readings" are the engine's own status "ok"; this check says the words are in the file, not that they are the
  right words for the formula (that is the DEV table's job).
- The place test is geometry: same line left to right, else top to bottom. It cannot judge two-column pages, which
  is why "kept order" exists, and it has no answer for a mark drawn on top of the formula.
- Apple's tag tree check uses PDFium's words and boxes under each tag; only the tag order and Alt are Apple's.
- "Once" is counted per page and per words: two identical formulas on one page must give two tags.
- "Kept order" looks for the neighbour's words as a piece of the original page's text. When those words appear more
  than once on the page the match could be a different spot (a reviewer counted 8 such pdf.js cases and 0 PDFium on
  the side that relied on the original).
- The cause of each pdf.js no is worked out from PDFium's tag order and the file's drawing order; pdf.js and PDFium
  give the same tag order on these files, and the same cause wherever both say no.
- Chromium's tree was read from `chrome://accessibility` in Playwright's own Chromium (headless, silent), not in the
  Chrome app a person uses, and only its page count and text are compared.
- These are the 51 practice files. No frozen file was used, so these numbers are not test results.
- The command runs on this Mac only: the practice PDFs live outside the repo (`~/Hackathons/_data/forge`), and pdf.js
  and Playwright are loaded from the site's worktrees. It stops with a plain message if a tool or file is missing,
  and it exits with an error, comparing nothing, if any reader fails.
- These numbers are for engine/ as in `next` at e54176a. `next` has moved on since; rerun the command on it to
  update them.
