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
veraPDF rules count a little higher in three files (see Warnings). The drawing commands keep every glyph in place on
all 2,335 pages.

**Second engine (`tagged` at 4d91bfd, which also writes into pages the publisher tagged):** 13,743 readings written
in 35 files; pdf.js finds 13,606 (12,963 + 643), PDFium and Apple 13,548. The nos have the same causes as Table 1
(the same 84 "fix moved it" readings among them), plus 18 on publisher-tagged pages where the fixed tag tree reads
the same words in the same order as the publisher's on all 352 pages it wrote into (the page-position test cannot
judge those). One real finding: on ma2022g7 p6 a Formula took the page header "Session 1" in with the equation, so
its Alt hides it (Table 2).

Check it yourself (about two hours, most of it Chromium; `--no-chrome` takes about 30 minutes):

```
cd ~/Hackathons/work/forgehacks--proof
~/Hackathons/ForgeHacks/.venv/bin/python -m outside_readers.run                      # this branch's engine
~/Hackathons/ForgeHacks/.venv/bin/python -m outside_readers.run --engine 4d91bfd        # Table 2; any engine commit works
```

It writes `results.json`, `summary.json` and `tables.md` to `/tmp/fh12-outside/<engine>/`. Saved fixes and reader
output there are reused only when the engine/ folder (its git tree) and the file list are the same; `--fresh` redoes all. This run's copy:
[`outside-readers/tables-e54176a.md`](outside-readers/tables-e54176a.md) (every no listed with its reason) and
[`outside-readers/summary-e54176a.json`](outside-readers/summary-e54176a.json); Table 2's:
[`outside-readers/tables-4d91bfd.md`](outside-readers/tables-4d91bfd.md),
[`outside-readers/summary-4d91bfd.json`](outside-readers/summary-4d91bfd.json).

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
The `tagged` branch writes into tagged pages too; see Table 2 below.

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
fact that the fix never moves, adds or drops a glyph (checked on every page, below), so the order of marks in the
page's content stream is the original drawing order: `outside_readers/explain.py`.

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
- the drawing commands of every page, with the tag marks (BDC/BMC/EMC) left out (pypdf), 2,335 pages.

- **40 of 51 files: everything the same** in every reader, except qpdf warnings that went away (Warnings below).
  The other 11: the 8 files the fix wrote into (text order
  and CoreGraphics edge pixels, below), ma2024g4 (veraPDF can open only the fixed file, see Warnings), and umsmp-8ch1
  and umsmp-8ch7 (Chromium now reads picture labels the publisher already wrote, below).
- **Links, form field names, bookmarks, page labels, language, title: the same in all 51 files**, in every reader
  above that reports them.
- **Tags already in the file: unchanged** on every already-tagged page (pdf.js; PDFium where it reads them).
- **Text: same letters, new order** on some pages of the 8 files the fix wrote into. pdf.js text is the same in all
  51. PDFium's text changes order on 17 pages (ny2023g6 1, ny2023g8 2, wallace 14; each is a page where a text
  array was cut, see Drawing commands), and Chromium's on the same 17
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
  rule 6.2-1 goes away), but it is a change that reaches the accessibility tree, so it is listed here. The tool checks every page in full: these 16 Chromium pages are the only PDFium or Chromium page text that
  changed in any way other than letters reordered on a page where a text array was cut.
- **Drawing commands: no glyph moved, added or lost on any of the 2,335 pages.** With the tag marks left out, 2,053
  pages are exactly the same. On the other 282 (all in the 8 files the fix wrote into) the fix cut a text-drawing
  array (`TJ`) into two or three pieces at a formula's edge so each piece can sit in its own mark: wallace p51
  `[(1) -2.8 ()) -331.7 (a) … (b) 32.1] TJ` becomes `[(1) -2.8 ()) -331.7] TJ [(a) … ] TJ [(f) … (b) 32.1] TJ`.
  Joined back, the glyphs and the spacing numbers are the same, in the same order, on every one of those pages.
  The check is `drawing_check` in `outside_readers/analyse.py`.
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

## Table 2: second engine (`tagged`)

`origin/tagged` at 4d91bfd (engine/ tree bcb83da; its handoff is
`private-notes`). This engine also writes into pages the
publisher already tagged: it cuts the publisher's marked text at the formula and puts a Formula tag in its place
in the publisher's tag tree. Same 51 files, same readers, same checks:

```
~/Hackathons/ForgeHacks/.venv/bin/python -m outside_readers.run --engine origin/tagged
```

Copy of its output: [`outside-readers/tables-4d91bfd.md`](outside-readers/tables-4d91bfd.md) and
[`outside-readers/summary-4d91bfd.json`](outside-readers/summary-4d91bfd.json).

Sure readings 15,196 (one fewer than Table 1: this engine rates orcca p370-e15 low confidence). Written: 13,743, in
35 files. Not written on purpose: 1,453 (page_already_tagged, on pages it leaves alone).

| Reader | yes | kept order | no | cannot tell |
|---|---:|---:|---:|---:|
| pdf.js tag tree | 12,963 | 643 | 137 | 0 |
| PDFium tag tree | 12,924 | 624 | 195 | 0 |
| Apple CoreGraphics tag tree | 12,924 | 624 | 195 | 0 |
| Chromium accessibility tree | 0 | 0 | 13,743 | 0 |
| macOS PDFKit text | 0 | 0 | 13,743 | 0 |

Per file (yes / kept order / no / cannot tell), files where it wrote formulas:

| File | written | pdf.js | PDFium | Apple tag tree | Chromium | PDFKit text |
|---|---:|---|---|---|---|---|
| ny2023g3 | 31 | 27 / 4 / 0 / 0 | 27 / 3 / 1 / 0 | 27 / 3 / 1 / 0 | 0 / 0 / 31 / 0 | 0 / 0 / 31 / 0 |
| ny2023g4 | 20 | 17 / 3 / 0 / 0 | 17 / 2 / 1 / 0 | 17 / 2 / 1 / 0 | 0 / 0 / 20 / 0 | 0 / 0 / 20 / 0 |
| ny2023g5 | 34 | 27 / 6 / 1 / 0 | 27 / 6 / 1 / 0 | 27 / 6 / 1 / 0 | 0 / 0 / 34 / 0 | 0 / 0 / 34 / 0 |
| ny2023g6 | 36 | 32 / 4 / 0 / 0 | 32 / 0 / 4 / 0 | 32 / 0 / 4 / 0 | 0 / 0 / 36 / 0 | 0 / 0 / 36 / 0 |
| ny2023g7 | 32 | 27 / 5 / 0 / 0 | 27 / 2 / 3 / 0 | 27 / 2 / 3 / 0 | 0 / 0 / 32 / 0 | 0 / 0 / 32 / 0 |
| ny2023g8 | 37 | 31 / 6 / 0 / 0 | 29 / 0 / 8 / 0 | 29 / 0 / 8 / 0 | 0 / 0 / 37 / 0 | 0 / 0 / 37 / 0 |
| ma2021g5 | 12 | 8 / 0 / 4 / 0 | 8 / 0 / 4 / 0 | 8 / 0 / 4 / 0 | 0 / 0 / 12 / 0 | 0 / 0 / 12 / 0 |
| ma2021g6 | 9 | 8 / 0 / 1 / 0 | 8 / 0 / 1 / 0 | 8 / 0 / 1 / 0 | 0 / 0 / 9 / 0 | 0 / 0 / 9 / 0 |
| ma2021g7 | 10 | 9 / 0 / 1 / 0 | 9 / 0 / 1 / 0 | 9 / 0 / 1 / 0 | 0 / 0 / 10 / 0 | 0 / 0 / 10 / 0 |
| ma2021g8 | 15 | 14 / 0 / 1 / 0 | 14 / 0 / 1 / 0 | 14 / 0 / 1 / 0 | 0 / 0 / 15 / 0 | 0 / 0 / 15 / 0 |
| ma2021g10 | 30 | 29 / 0 / 1 / 0 | 29 / 0 / 1 / 0 | 29 / 0 / 1 / 0 | 0 / 0 / 30 / 0 | 0 / 0 / 30 / 0 |
| ma2022g5 | 9 | 9 / 0 / 0 / 0 | 9 / 0 / 0 / 0 | 9 / 0 / 0 / 0 | 0 / 0 / 9 / 0 | 0 / 0 / 9 / 0 |
| ma2022g6 | 24 | 23 / 0 / 1 / 0 | 23 / 0 / 1 / 0 | 23 / 0 / 1 / 0 | 0 / 0 / 24 / 0 | 0 / 0 / 24 / 0 |
| ma2022g7 | 40 | 38 / 0 / 2 / 0 | 38 / 0 / 2 / 0 | 38 / 0 / 2 / 0 | 0 / 0 / 40 / 0 | 0 / 0 / 40 / 0 |
| ma2022g8 | 7 | 6 / 0 / 1 / 0 | 6 / 0 / 1 / 0 | 6 / 0 / 1 / 0 | 0 / 0 / 7 / 0 | 0 / 0 / 7 / 0 |
| ma2022g10 | 12 | 11 / 0 / 1 / 0 | 11 / 0 / 1 / 0 | 11 / 0 / 1 / 0 | 0 / 0 / 12 / 0 | 0 / 0 / 12 / 0 |
| ma2023g5 | 12 | 10 / 0 / 2 / 0 | 10 / 0 / 2 / 0 | 10 / 0 / 2 / 0 | 0 / 0 / 12 / 0 | 0 / 0 / 12 / 0 |
| ma2023g7 | 4 | 4 / 0 / 0 / 0 | 4 / 0 / 0 / 0 | 4 / 0 / 0 / 0 | 0 / 0 / 4 / 0 | 0 / 0 / 4 / 0 |
| ma2023g8 | 5 | 5 / 0 / 0 / 0 | 5 / 0 / 0 / 0 | 5 / 0 / 0 / 0 | 0 / 0 / 5 / 0 | 0 / 0 / 5 / 0 |
| ma2023g10 | 17 | 17 / 0 / 0 / 0 | 17 / 0 / 0 / 0 | 17 / 0 / 0 / 0 | 0 / 0 / 17 / 0 | 0 / 0 / 17 / 0 |
| ma2024g10 | 20 | 20 / 0 / 0 / 0 | 20 / 0 / 0 / 0 | 20 / 0 / 0 / 0 | 0 / 0 / 20 / 0 | 0 / 0 / 20 / 0 |
| amsi-decimals | 63 | 63 / 0 / 0 / 0 | 63 / 0 / 0 / 0 | 63 / 0 / 0 / 0 | 0 / 0 / 63 / 0 | 0 / 0 / 63 / 0 |
| amsi-fractions | 147 | 147 / 0 / 0 / 0 | 146 / 1 / 0 / 0 | 146 / 1 / 0 / 0 | 0 / 0 / 147 / 0 | 0 / 0 / 147 / 0 |
| amsi-lineq | 73 | 73 / 0 / 0 / 0 | 70 / 3 / 0 / 0 | 70 / 3 / 0 / 0 | 0 / 0 / 73 / 0 | 0 / 0 / 73 / 0 |
| amsi-percent | 53 | 53 / 0 / 0 / 0 | 53 / 0 / 0 / 0 | 53 / 0 / 0 / 0 | 0 / 0 / 53 / 0 | 0 / 0 / 53 / 0 |
| orcca-p1 | 4,513 | 4140 / 285 / 88 / 0 | 4115 / 270 / 128 / 0 | 4115 / 270 / 128 / 0 | 0 / 0 / 4513 / 0 | 0 / 0 / 4513 / 0 |
| sis-mm5 | 12 | 12 / 0 / 0 / 0 | 12 / 0 / 0 / 0 | 12 / 0 / 0 / 0 | 0 / 0 / 12 / 0 | 0 / 0 / 12 / 0 |
| sm35-4p50 | 1 | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 0 / 0 / 1 / 0 | 0 / 0 / 1 / 0 |
| sm35-5p23 | 3 | 3 / 0 / 0 / 0 | 3 / 0 / 0 / 0 | 3 / 0 / 0 / 0 | 0 / 0 / 3 / 0 | 0 / 0 / 3 / 0 |
| sm35-p9 | 21 | 21 / 0 / 0 / 0 | 21 / 0 / 0 / 0 | 21 / 0 / 0 / 0 | 0 / 0 / 21 / 0 | 0 / 0 / 21 / 0 |
| sm67-7p76 | 3 | 3 / 0 / 0 / 0 | 3 / 0 / 0 / 0 | 3 / 0 / 0 / 0 | 0 / 0 / 3 / 0 | 0 / 0 / 3 / 0 |
| umsmp-6ch6 | 972 | 962 / 10 / 0 / 0 | 958 / 14 / 0 / 0 | 958 / 14 / 0 / 0 | 0 / 0 / 972 / 0 | 0 / 0 / 972 / 0 |
| umsmp-8ch1 | 395 | 392 / 2 / 1 / 0 | 390 / 4 / 1 / 0 | 390 / 4 / 1 / 0 | 0 / 0 / 395 / 0 | 0 / 0 / 395 / 0 |
| umsmp-8ch7 | 309 | 296 / 11 / 2 / 0 | 296 / 11 / 2 / 0 | 296 / 11 / 2 / 0 | 0 / 0 / 309 / 0 | 0 / 0 / 309 / 0 |
| wallace-algebra | 6,762 | 6425 / 307 / 30 / 0 | 6423 / 308 / 31 / 0 | 6423 / 308 / 31 / 0 | 0 / 0 / 6762 / 0 | 0 / 0 / 6762 / 0 |

Every no, by cause (`explain.py`):

| Cause | pdf.js | PDFium (= Apple) | Whose fault |
|---|---:|---:|---|
| fix moved it | 84 | 84 | our file (engine): the very same 84 readings as Table 1 |
| drawn that way in the original | 26 | 42 | our file kept the source's order |
| drawn on top of the formula | 9 | 48 | the check |
| reader's box too thin | 0 | 3 | the reader |
| **publisher's tag order kept** | 18 | 18 | the check (below) |

The NY, orcca and wallace rows are the same as Table 1 (orcca one reading fewer). The new files add 18 nos, the same
18 readings in all three tag readers, and no other no:

- **The publisher's tag order kept (18).** All 18 are on pages the publisher had already tagged. On every one of the
  352 such pages this engine wrote a formula on, the fixed tag tree holds exactly the same words in exactly the same
  order as the original's (pdf.js; each new Formula counted by the words it holds; spaces left out, letters
  normalised so a math italic x is x). The reference on those pages is the publisher's reading order, not the
  drawing order or the page position, and the page-position test cannot judge it. Where they are: 13 on the
  "Mathematics Reference Sheet" page of nine MA books (ma2021 g5 to g8 and g10, ma2022 g6 to g8 and g10), where each
  line of the unit conversion grid became a Formula in its own place and the publisher reads the grid column by
  column (looked at by eye on ma2021g5 p26; the others are the same page by their text); ma2023g5 p11 (2), two
  answer choices side by side, where the Formulas replace the publisher's "1.071", "<", "1.09" pieces in place
  (looked at by eye); umsmp-8ch1 p23 (1, "Solving Multi-Step Linear Equations") and umsmp-8ch7 p30 (2, "Creating
  Cubes"), not looked at by eye beyond the word-order check.
- **One real finding: a Formula hides other words.** Of the 13,743 Formulas, one holds more letters than the
  engine read: ma2022g7 p6, "two x minus one equals nine" holds `2x − 1 = 9 Session 1`. The publisher's marked
  piece that held the equation also held the page header "Session 1" (at x 476 to 549, y 743 to 759), and the
  Formula took the whole piece, so its Alt hides "Session 1". For the engine: cut the publisher's piece to the
  formula's own glyphs.
- **Four Formulas pdf.js shows one page early.** pdf.js lists four new Formulas on a page where the engine wrote no
  reading: ma2023g7 p12 (the three Alts of p13's formulas) and umsmp-6ch6 p120 ("six s squared", from p121). In the
  file each of them points to the right page (`/Pg` is p13 and p121) and its marked content is drawn on that page,
  so the file says the right page. Why pdf.js also lists them one page early is not traced. On their own pages all
  four are found once and in place by pdf.js, PDFium and Apple.
- Also seen, harmless: in the 27 publisher-tagged files, 1,415 of the 2,581 Formulas pdf.js lists are followed by
  an empty text item, the empty leftover of the cut piece.

Nothing else changed, as in Table 1: 15 of 51 files are the same in every reader; links, form field names,
bookmarks, page labels, language and title are the same in all 51; PDFium pictures differ on 0 of 2,335 pages and
CoreGraphics on the same 13 NY and orcca pages as Table 1; the drawing commands, with tag marks left out, are
exactly the same on 1,970 pages and the same glyphs and spacing with text arrays cut on 365, different on 0. What
differs, beyond Table 1's list:

- **The tags the publisher wrote changed, by design**, on pages of the 27 publisher-tagged files it wrote into (it
  puts the Formula into the publisher's tree). The words in that tree are in the same order on all 352 pages, above.
- **PDFium's and Chromium's text change order** on some pages of those files (for example ma2021g5 p16 and p26,
  ma2022g10 p6, p22 and p50). As in Table 1, each such page is one where a text array was cut, and the letters
  are the same. The only other page text change is the same 16 umsmp picture-label pages in Chromium as Table 1
  (letters added there: the labels); umsmp-8ch1 p39 is one of them and is also a page where this engine cut a text
  array, and the check still lists it.

Warnings: the same as Table 1. qpdf 4,076 → 0. veraPDF: no file has more failed checks in total after; the same three
rules go up in the same three files (orcca 7.2-22 0 → 4,513, one per Formula written; 7.2-34 72,261 → 72,344;
7.21.7-1 5 → 56; wallace and ny2023g6 exactly as in Table 1). None of the 27 publisher-tagged files it writes into
has any rule go up. 23 of them declare a document language; the 4 AMSI files do not, but set `/Lang` on one of their
own tags, and veraPDF finds no Alt-language failure in them, so the Formulas probably inherit it (not traced).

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
- Table 2's word-order check on publisher-tagged pages uses pdf.js only, counts each page as a whole, and leaves
  out spaces; it says the same words come in the same order, not that each word sits in the same tag as before.
- The check for new Formulas on a page with no reading for them skips a new Formula whose Alt is the same as one of
  the publisher's own Formulas on that page. No page changed its page count in either table; if one did, the
  drawing and text checks would list it but compare only the pages both files have.
- Table 1 is for engine/ as in `next` at e54176a, Table 2 for `tagged` at 4d91bfd (the commit its handoff names).
  Both branches have moved on since (`tagged` has 76550cb and 2844870, which change engine/); rerun the command with
  `--engine <commit>` to update them.
