# Method: do posted state math tests carry spoken math?

Written Dec 23, 2026, before any test file, web page or robots.txt was downloaded for this survey.
If a rule has to change later, the change goes in "Changes after the start" at the bottom, with the reason. The rules above it stay as they were.

## The question
US states post old or sample math tests as PDFs. Of those PDFs for grades 3, 5, 8 and high school:
1. How many carry any spoken math inside the file?
2. How many are tagged at all?
3. How many are plain pictures (no text in the file)?

"Spoken math" means the file itself stores words, or MathML, for a piece of math, so reading software has something to say.

## The unit
One PDF file. Two links that give the same bytes (same sha256) are one PDF, even when two states or two grades use it.

## Which PDFs
- Places: all 50 states and the District of Columbia (51).
- Slots: grade 3, grade 5, grade 8 and high school. That makes 204 slots (51 x 4), one row each in survey.csv, filled or not.
- For each slot, one PDF: the newest released or sample math test for that grade, posted as a PDF on the state's own site or on the vendor site the state links to.

The same rule for every state:
1. It must be a file made to show test questions: a released test, released items, a practice test or sample items. Blueprints, standards, item specifications, reference sheets, answer keys and score reports do not count.
2. It must be the state's regular math test in English at the normal print size. Alternate assessments, Spanish, large print and braille versions are not the pick. If one is linked beside the pick, that is written down.
3. Newest means the latest year printed in the title, on the page or in the link. Files with no year come after files with one.
4. Ties go in this order: released test, released items, practice test, sample items, then the first one listed. If a test is split into parts, take the first part.
5. A scoring guide or annotated copy counts only when it prints the questions in full and the state has nothing from rule 1 for that slot.
6. A file that covers several grades fills every slot it covers. A slot is never filled with a neighbouring grade.
7. High school: a general grade 10 or 11 math test if there is one, then Algebra 1 (or the first integrated course), then Geometry, then Algebra 2.
8. National college entrance tests (SAT, ACT and their practice forms) are not state tests and are not counted, even when a state uses one as its high school test.
9. If a state posts only single-question PDFs, take the first one listed.

How each state is searched: web searches for the state's released and sample math tests, then the state's assessment pages, then the pages and vendor site they link to. At most about 30 page requests per state. "No PDF found" means I did not find one this way. It does not mean none exists.

## Manners
- robots.txt is read first for every site and obeyed. The rules for all crawlers ("*") apply, and so do any rules written for "Claude-User", because Claude is doing the looking for a person. A longer crawl delay in robots.txt replaces the 3 seconds.
- A 403, a login, a CAPTCHA, a robots.txt block, or a robots.txt that cannot be read means "not reachable by my rules", with the reason. No block is worked around, and no copy is taken from an archive or another site.
- One request at a time per site, at least 3 seconds apart. The user agent says only "Mozilla/5.0 (compatible; pdf-structure-survey/1.0)".
- Pages are read as plain HTML. A list that appears only after scripts run may be missed.
- Every PDF is deleted after it is measured. Only the table is kept.

## Sealed files: tags only
Massachusetts 2025, New York 2024 and 2025, and Oklahoma 2024 to 2025 are test files for another part of this project. For those the script counts tags and prints only numbers. Nobody opens a page, and no words or math from them are written down anywhere.

## What gets counted
- Tagged: the file has a structure tree with at least one tag in it. The "Marked" flag is recorded beside it but does not decide.
- Formula tag: a structure tag of type Formula, or a custom tag the file maps to Formula, or a MathML "math" tag.
- Words on a Formula tag: Alt or ActualText on that tag with at least one letter or digit, that is not just an image file name or a stand-in such as "image", "equation" or "formula".
- MathML: a MathML tag in the structure tree, or a MathML file attached to a tag or to the PDF.
- Figure with Alt: a Figure tag with Alt text that passes the same words test.
- Other math text: Alt or ActualText on any other tag or on marked text inside a page. These are looked at by hand.
- Page with no text: a page whose drawing commands, including the forms it uses, never show text.
- Plain picture file: at least 9 of every 10 pages have no text.

## Yes, no, can't tell
- YES, carries spoken math: at least one Formula tag with words, or MathML, or an Alt or ActualText that puts a piece of math into words.
- An Alt on a figure counts only if the figure is math: a typed number, fraction, expression or equation saved as a picture. A graph, number line, shape, chart, table or drawing is not counted as math here, even with a good description. This is decided by looking at the page, and written in its own column.
- NO: the file opened, was counted, and has none of these.
- CAN'T TELL: the file will not open or is locked, or the two counting routes disagree, or the only possible evidence is on figures or marked text in a sealed file that I may not look at.
One tagged fraction is enough for YES. The table also gives how many Formula tags have words out of all Formula tags.

## Checks
- Counting is done with pypdf. Ten PDFs picked at random (Python random seed 20261223, from the sorted list of sha256 values) are counted again with pikepdf.
- A fresh reviewer re-downloads 12 random rows (seed 1224) from the live links under the same rules and recounts them, and reads every sentence of the results for claims that go too far.
- build.py rebuilds every number in RESULTS.md from survey.csv.

## What the numbers will not show
- They are not a screen reader test. Words in a file can be wrong, or a reader may skip them. Plain typed math such as "3 + 4" may read fine with no tag at all.
- They do not show that the words are right.
- They do not cover the real test on test day, or online tests, braille, large print, read-aloud or human readers. States offer versions like these, and a NO here never means a state gives blind students nothing.
- They do not say whether any state follows any law.
- They cover one file per slot, picked by a rule. They are not a count of every file a state has posted, and not a random sample.
- "Not reachable" and "no PDF found" are about this search, not about the state.

## Changes after the start
- Dec 23, about 4 AM PT, before the count was complete. Some files print each whole question as one picture. The rule above says a figure is math when it is "a typed number, fraction, expression or equation saved as a picture". A picture of a whole question counts when it has typed math like that in it and its Alt reads that math out. A graph, clock, shape or table by itself still does not count.
- Same time. pypdf reads some plain Alt strings as if they were UTF-16, which turns "square root of two" into Chinese characters. measure.py now puts those strings back. The file is fine; the reading was wrong. No count is meant to change because of this.
- Same time. Every Oklahoma file is treated as sealed, not only 2024 and 2025. The newest guides (2026) may repeat older questions.
- Same time. A state counts as "not reachable" when its own site, or the testing portal its site sends people to for test questions, was closed to me and nothing else was found.
- Dec 23, after the review. An online-only practice test, including one that opens with a login, counts as "no PDF found" when the pages around it could be read. "Not reachable" is for a site that was closed to me.
- Same time. Two picks bend the "newest" rule. Indiana high school skips a newer slide deck made to train teachers. Louisiana grade 3 has no printed year, and I found no dated test for that grade. Both reasons are in the note column.
- Same time. Georgia moved from "no PDF found" to "not reachable", because the state's file host is closed by robots.txt.
