# Stacked fractions: tags that Preview's PDF code and Firefox both hand over

## Step 1: which shape works (hand-made copies of New York Question 16, five fractions, Dec 25 2026)

Read with Apple's PDFKit (the code Preview uses) and Firefox 162.0.1. No screen reader was run. Every copy draws the same pixels.
MathML = the fraction attached to its Formula tag (/AF). Chrome = Chrome for Testing 161 as it ships.

| Shape | PDFKit hands over the words | Firefox hands over the math | Chrome | Trouble |
|---|---|---|---|---|
| Today: top, bottom and line are three pieces, no MathML | 0 of 5 | 5 of 5, as a description | 0 of 5 | the problem |
| Three pieces + MathML | 0 of 5 | 5 of 5 | not run | PDFKit |
| A. One piece around all of it + MathML | 5 of 5 | 5 of 5 | 0 of 5 | under the first fraction PDFKit also lists "4, 16, Which fraction is equivalent to ?, 4": the question twice |
| B. One part is the piece, the others marked as decoration | 5 of 5 | 5 of 5 | not run | real digits are called decoration |
| D. One piece, each digit's own text switched off inside it | 5 of 5 | 5 of 5 | not read (Chrome's reading came back empty) | none seen in PDFKit or Firefox |
| **E. One piece, and inside it one Span whose replacement text (/ActualText) is the same words** | **5 of 5** | **5 of 5** | **5 of 5** | none seen: question once, nothing lost |

C (moving the draw commands) was not needed: each fraction's three parts are already drawn one after another.
Chosen: E. Made by engine/dev/fraction_shapes.py.

## Step 2: what the engine does now

**This is a LATER version than the one in the final test, and only the writing of the file changed.** The part that finds, reads, checks
and words the math is the same. On all 51 practice files the readings (words, "can't tell", boxes) came out the same as before. The
final-test set was not opened and nothing was run on it.

- A formula drawn in parts becomes one marked piece: `/Formula <</MCID n>> BDC /Span <</ActualText (three eighths)>> BDC ...the same
  drawing... EMC EMC`. No drawing command is moved.
- Its Formula tag keeps the words (Alt) and gets the math as MathML in an attached file (/AF), made from the same checked reading as
  the words. Words a teacher typed go in as those exact words, not as a guess at the math.
- Joined only when nothing else is drawn or marked between the parts. If not, the formula is written the old way, with its words.
- Word draws the line of a fraction as decoration. When the reading says the line is the formula's own, it moves into the formula.
- The Span is left out in two cases: only letters and no line (Preview would drop the formula), and letters inside a mark of the file's
  own that does not hold the whole formula (Chrome would give neither the digits nor the words).

## Before and after, read by the programs themselves (Dec 25, 2026)

Before = the build on `origin/live`. After = this branch. Counted: formulas whose words, or math, the program hands over. **Not a
screen reader test.** "Firefox math" = Firefox gives real math it can walk through; before, it gave the words as a description.
Chrome = Google's Chrome for Testing 161 as it ships. PdfTags = the same with its own test switch on (off by default).
Made with `engine/dev/ax_tree.py WORK_DIR --compare`.

| File | Math | PDFKit | Firefox | Firefox math | Chrome | PdfTags |
|---|---|---|---|---|---|---|
| **ny2023g3, page 8** (Question 16) | 5 | **0 → 5** | 5 → 5 | 0 → 5 | 0 → 5 | 5 → 5 |
| sm35-p9 (NASA) | 21 | 21 → 21 | 0 → 21 | 0 → 21 | 0 → 0 | 17 → 17 |
| sis-mm5 (Census) | 12 | 6 → 12 | 6 → 12 | 0 → 12 | 0 → 0 | 12 → 12 |
| sm67-7p76 (NASA) | 3 | 3 → 3 | 0 → 3 | 0 → 3 | 0 → 0 | 2 → 2 |
| otu-fractions | 44 | 3 → 44 | 41 → 44 | 0 → 44 | 0 → 39 | 41 → 41 |
| amsi-fractions | 147 | 88 → 147 | 61 → 147 | 0 → 147 | 1 → 78 | **143 → 132** |
| kpu-fractions (mixed numbers) | 238 | 238 → 238 | 0 → 238 | 0 → 238 | 0 → 202 | 238 → 238 |
| ny2023g5 | 34 | 1 → 34 | 33 → 34 | 0 → 34 | 0 → 31 | crashed |
| ny2023g8 (powers, roots) | 37 | 6 → 37 | 31 → 37 | 0 → 37 | 0 → 11 | crashed |
| wmcs-integers (powers) | 36 | 36 → 36 | 0 → 36 | 0 → 36 | 0 → 6 | 36 → 36 |
| **All** | **577** | **402 → 577** | **177 → 577** | **0 → 577** | **1 → 372** | **494 → 483** of 506 |

PdfTags: Chrome's test build crashed on ny2023g5 and ny2023g8, with the old files and with the new ones. They are left out of that column.

**PDFKit on all 51 practice files (19,906 formulas): 13,791 → 19,730.** Nothing it gave before was lost. The 176 it still does not give:
orcca-p1 60, siy-gr9a 57, siy-gr7a 20, siy-gr8a 16 and wallace-algebra 14 are still in several pieces, because something else is drawn
or marked between the parts or the cut is not sure; osbc-m8mod3 6 and wmcs-algebra 3 are in one piece under a tag of the file's own.
Their words are in the file as before, and all 19,906 have MathML (0 before).

## Where it got worse

- **Chrome with PdfTags on, amsi-fractions.** 143 → 132. Many words now stand inside the sentence ("For the fraction five sevenths , the
  top number is called the numerator") and no longer as a math item of their own. 11 of them are split over two lines or items, so the count misses
  them. Only the same 4 as before are not there at all.
- **Chrome as it ships gives words where it gave digits**, on screen the same, but in copied text and in search too: "3 8" is now "three
  eighths" there. A search for the digits of a stacked fraction no longer finds it. 5,023 formulas in 29 of the 51 files.
- **Said twice:** on 3 pages of all 51 files (ny2023g7 page 26, orcca-p1 pages 337 and 338) Chrome's text has the words of one to three
  fractions twice, because another word is printed level with the line of the fraction.
- **PDF/A-1:** three practice files say they are PDF/A-1 (sta-2024mlp3, sta-2024p2, sta-2025p2). That standard allows no attached files, so
  with the math attached that label is no longer true.
- Files are a little bigger. A fixed file with 238 mixed numbers is 1.0 MB.

## What was checked

- Pixels: every page of all 51 files draws the same as the original at 150 dpi, but for page 324 of orcca-p1 (106 pixels) and page 172 of
  wallace-algebra (95 pixels). Those two pages come out exactly the same from the `origin/live` build, so it is not this change.
- Letters: on every page Chrome's PDF code gives every letter it gave before, or the words in their place. No letters were lost
  against the `origin/live` build. Against the originals there is an older loss, the same in both builds and not fixed here: in siy-gr7a,
  siy-gr8a and siy-gr9a the page footer loses 6 letters in Chrome's text ("Grade 7: Term 1" comes out as "G d 7: T 1") on about 600 pages.
- Marks: none opens in one text block and closes in another. The qpdf library (inside pikepdf 10.19.0) finds no fault in any fixed file.
- Fixing a fixed file again: 6 files, same words, still one piece each. The browser's Python makes the same bytes as the Mac: 6 files.
- Engine tests: 2,046 pass; 4 are known not to (marked so before this work).
- A fresh Claude reviewer attacked it with 109 hand-made bad files (huge readings, broken tag trees, files that already have /AF). Four
  faults found, all fixed and tested. A second fresh reviewer took the last change (words inside a file's own mark) with about 70 hand-made
  files and 1,900 random ones: no fault in it. Odd file names, titles, languages and typed answers (markup, line breaks, 5,000 letters) add nothing to
  the file but the exact words.

## What was not checked

- **No screen reader was run.** Whether VoiceOver says it well is for a person to hear. Files for that: `_data/forge/voiceover-next/`.
- veraPDF and the qpdf program are not on this Mac. Adobe Acrobat, NVDA and JAWS were not tried.
- What Preview says on an iPhone or iPad.
