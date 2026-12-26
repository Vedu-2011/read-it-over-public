# A stranger's walk through the live site

I opened 21 PDFs that a judge might try on https://read-it-over.vercel.app/fix/, in three browser engines, on Dec 25, 2026.
Results are first, the list of files is after them. This checks that the site works and tells the truth. It does not measure how much math it finds.

## Results on the live site

81 runs: all 21 files at 1440 px wide, and 6 of them at 375 px (phone size), each in Chromium, WebKit (Safari's engine) and Firefox.
These are Playwright's own headless browsers with a silent stand-in voice, on one Mac. I did not test on a real phone.

A run fails if the site crashes, goes more than 60 seconds with no message, gives a download that won't open, or says something that is not true.
Math it missed is not a fail here.

| | Chromium | WebKit | Firefox |
|---|---|---|---|
| Runs | 27 | 27 | 27 |
| Crashes | 0 | 0 | 0 |
| More than 60 s with no message | 0 | 0 | 0 |
| Downloads that won't open | 0 | 0 | 0 |
| Said something not true, at 1440 | 4 | 4 | 4 |
| Said something not true, at 375 | 2 | 2 | 2 |

No run asked another site for anything, and no page scrolled sideways. All three engines gave the same counts and the same sentences for every file.

**The two untrue messages**

1. `protected` opens without a password, but the site said "This PDF is locked with a password."
2. `irs-w4`, `jpl-rocket-math` and `plos-paper`: every piece found was a "can't tell", so no math words went in. The site still said "Fixed PDF saved."

Both are fixed on the `stranger-walk` branch and are **not live until that branch is deployed**. On a local build of the branch I reran the failed files, plus
two more encrypted PDFs, in the three engines: 24 runs, and every message was true. (On an earlier build one of the 24, in Firefox, left no result the first time and passed when run again. The Mac was very busy then, and I did not save the reason. On the final build all 24 finished the first time.) The site now says "This PDF is encrypted, so I can't fix it",
and "PDF saved, but I put no new math words in it." A review of those fixes found the second problem in one more place: a PDF the site had already fixed,
dropped in again, was called fixed a second time. That is fixed too, with a test.

**The saved PDFs.** 42 PDFs came down, and 15 of them had no math words in them (the second untrue message). Each one opens in PDFium and in pypdf and has the same number of pages
as the original. I drew every page before and after at 54 dots per inch, in gray, without what is typed in form boxes: no dot changed by more than 24 of 255 levels.

**How long it took.** From dropping the file to having something to save (the PDF, or the web copy when the math can't go into the PDF):

| File | Pages | Chromium | WebKit | Firefox |
|---|---|---|---|---|
| irs-1040-instructions | 126 | 147 s | 124 s | 231 s |
| constitution | 85 | 22 s | 19 s | 32 s |
| ks2-2026-arithmetic | 20 | 22 s | 20 s | 30 s |
| every other file with something to save | 2 to 35 | under 13 s | under 11 s | under 13 s |

The Mac was busy with other work, so a quiet one may be faster. On the 126-page file the message kept changing; the longest wait between two changes was 21 seconds, in Firefox.

**The "Try it in 60 seconds" steps.** I pressed each button by its exact name, in the three engines, at both sizes. Every button is there and does what the step says.
The steps changed on the live branch the same afternoon, so I checked both versions.

- **The first version (three steps).** One thing was not as written: step 2 said to scroll to Question 16, but nothing on the home page is labelled Question 16.
  That part is headed "The page looks fine. The file doesn't."
- **The newer version (two steps, in the write-up as of commit a03b319).** That line is gone, and the steps work as written. The one new part is typing the words yourself. I typed an answer
  on three files, in the three engines, at both sizes: 18 of 18 worked. On one file my words were in the saved PDF. The other two PDFs came with their own reading tags and
  no safe place for the math, so the site put my words in the web copy only, and said so.

**First tries I threw out.** Five of six first runs of the typing check stopped because my script waited for a PDF button on a file where the site had said the words go in the web copy. Four phone runs in Chromium broke because my script pressed the Play button that a phone hides. One run of the three steps used a worksheet where
the box I drew was part of a bigger picture. The site said so and put the words in the web copy only, so my script waited for a PDF button that was not coming. I fixed the script,
picked a worksheet with typed math for step 3, and ran those again. Only the second runs are counted above.

## Known and not fixed

- **Text that is not math can be read as math.** In the Constitution, "Wm" with a raised m (short for William) becomes "w to the power of m", 3 times. In the Chinese W-4,
  "W-4 (2026)" becomes "w minus four open parenthesis two thousand twenty six close parenthesis", 4 times. The reader was already frozen after its final test, so I did not change it.
- **Forms and tax booklets give a lot of "can't tell".** The 1040 instructions gave 1,262 of them out of 1,299 pieces.
- A damaged PDF with an empty encryption entry gets the "encrypted" message, though it is only damaged. A review of the code found this by trying the parts. I did not see it on the site.
- **One flick of the scroll wheel can be lost** in Chromium, at both widths, if it comes while the page is still gliding by itself. The page is not pulled back
  afterwards, so the next flick should work. A test catches this now and then: at phone width, 2 of 16 tries on the code before my fixes and 4 of 16 after them. My fixes do not touch scrolling.

To run it again: `web/tests/stranger/walk.mjs` (the files), `web/tests/stranger/steps.mjs` (the first three steps) and `web/tests/stranger/typed.mjs` (typing an answer).

## The files

The files are not in this repo. Each one came from the address below on Dec 25, 2026, or was made from one of them.

| File | What it is | Pages | Where it came from | Terms |
|---|---|---|---|---|
| census-hm8 | worksheet, already tagged | 9 | https://www2.census.gov/programs-surveys/sis/activities/math/hm-8_student.pdf | US government |
| cfpb-tip-worksheet | worksheet with boxes to fill in | 2 | https://files.consumerfinance.gov/f/documents/cfpb_building_block_activities_figuring-out-how-much-tip_worksheet.pdf | US government |
| perimeter-area-worksheet | worksheet, no tags | 2 | https://upload.wikimedia.org/wikipedia/commons/f/f6/Checking-understanding-of-perimeter-and-area-worksheet-questions.pdf | Open Government Licence 3 |
| jpl-rocket-math | lesson printed from a web page | 7 | https://upload.wikimedia.org/wikipedia/commons/9/90/Simple_Rocket_Science_Continued_%E2%80%93_Math_Lesson_NASA_JPL_Education_%281966064701365%29.pdf | public domain |
| ks2-2026-arithmetic | national test, England | 20 | https://assets.publishing.service.gov.uk/media/6a0af8a5279ebb7d24f8f3b1/2026_KS2_mathematics_Paper1_arithmetic.pdf | official page |
| ks2-2026-reasoning | national test, England | 24 | https://assets.publishing.service.gov.uk/media/6a0af8d3c75cc34a8ff8f3e2/2026_KS2_mathematics_Paper3_reasoning.pdf | official page |
| mit-calculus-exam | college exam | 3 | https://ocw.mit.edu/courses/18-01-single-variable-calculus-fall-2006/exam1.pdf | CC BY-NC-SA |
| mit-calculus-solution | college handout made with LaTeX | 5 | https://ocw.mit.edu/courses/18-01sc-single-variable-calculus-fall-2010/4c79fff7e6ea9fb28d9c6002995757c6_MIT18_01SCF10_ex01sol.pdf | CC BY-NC-SA |
| mit-python-slides | PowerPoint export | 35 | https://ocw.mit.edu/courses/6-0001-introduction-to-computer-science-and-programming-in-python-fall-2016/e921a690079369751bcce3e34da6c6ee_MIT6_0001F16_Lec1.pdf | CC BY-NC-SA |
| plos-paper | paper in columns | 4 | https://journals.plos.org/ploscompbiol/article/file?id=10.1371/journal.pcbi.1003149&type=printable | CC BY |
| nasa-1966-scan | old scan with hidden text under it | 18 | https://ntrs.nasa.gov/api/citations/19660001134/downloads/19660001134.pdf | US government |
| irs-w4 | form | 8 | https://www.irs.gov/pub/irs-pdf/fw4.pdf | US government |
| irs-w4-chinese | form, not in English | 5 | https://www.irs.gov/pub/irs-pdf/fw4zhs.pdf | US government |
| irs-1040-instructions | more than 100 pages | 126 | https://www.irs.gov/pub/irs-pdf/i1040gi.pdf | US government |
| constitution | long file with no math | 85 | https://www.govinfo.gov/content/pkg/CDOC-110hdoc50/pdf/CDOC-110hdoc50.pdf | US government |
| error-page-renamed | not a PDF: a web page saved with a .pdf name | - | the "503" error page that https://www.nature.com/articles/s41586-021-03819-2.pdf sent back | - |
| locked | needs a password to open | 9 | made from census-hm8 | - |
| protected | encrypted, but opens without a password | 2 | made from perimeter-area-worksheet | - |
| copier-scan | picture of a page, a little crooked, no text | 2 | made from perimeter-area-worksheet | - |
| cut-off-download | the first half of a PDF | - | made from mit-python-slides | - |
| empty | 0 bytes | - | made | - |
