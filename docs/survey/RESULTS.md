# Results: do posted state math tests carry spoken math?

Checked 2026-12-23. Every count here is rebuilt from survey.csv by build.py. The rules are in METHOD.md.

## The headline
**I measured 74 math test PDFs posted for 22 states and DC. 24 of the 74 carry spoken math for even one piece of math.**

- 47 of 74 carry none that I could count under the rules. For 3 of 74 I can't tell, because they are sealed test files for another part of this project and I may not look at their pictures.
- 49 of 74 are tagged. 25 of 74 have no tags at all.
- 0 of 74 are plain pictures from start to finish. Every file has some real text in it. But in some, such as Nevada's and Oregon's, each question is a picture.
- 4 of 74 use the Formula tag, the PDF tag made for math. Those 4 files are from Illinois and Texas, and all 379 of their 379 Formula tags have words.
- 0 of 74 have MathML.
- By place: 9 of the 23 places have at least one PDF with spoken math, and in 4 (Nevada, Pennsylvania, Washington and Wisconsin) every PDF I measured has some.

**How firm is 24?** 4 of the 24 are close calls that rest on one or two pictures or symbols. Without them it is 20 of 74. If all 3 files I could not judge turned out to be yes, it would be 27 of 74.

"Spoken math" means the file stores words for a piece of math, so reading software has something to say. One fraction with words is enough for a yes. A yes does not mean all the math in the file has words.

## What was measured
- One PDF for each of four slots (grade 3, grade 5, grade 8 and high school) in 50 states and DC. That is 204 slots. Grades 4, 6 and 7 were not measured.
- 75 slots were filled, by 74 different PDFs. (Washington has one booklet for grades 3 to 5.)
- 98 slots were not reachable by my rules: the state's site, or the testing site it sends people to, answered with a block or a bot check, could not be read, or asks crawlers to stay out. I did not work around any of these.
- 31 slots had no PDF that I could find. Some of those states use a national college entrance test in high school, which I did not count.
- The PDFs are sample questions (31), released questions (19), practice tests (12), scoring guides that print the questions (7) and full released tests (5).
- They were not all made recently. 38 of 74 have 2025 or 2026 as their latest printed year, and 13 of those 38 carry spoken math. The 38 include 4 South Carolina files whose questions are from 2015 and were matched to newer standards.

## By state
| Place | PDFs measured | Tagged | With any spoken math | Can't tell | Formula tags with words | Slots with no PDF |
| --- | --- | --- | --- | --- | --- | --- |
| Arkansas | 4 | 0 | 0 | 0 | no Formula tags | none |
| Connecticut | 3 | 0 | 0 | 0 | no Formula tags | HS (no PDF found) |
| District of Columbia | 1 | 1 | 0 | 0 | no Formula tags | 3 (not reachable), 5 (not reachable), HS (not reachable) |
| Illinois | 4 | 4 | 2 | 0 | 360 of 360 | none |
| Indiana | 1 | 1 | 0 | 0 | no Formula tags | 3 (not reachable), 5 (not reachable), 8 (not reachable) |
| Louisiana | 3 | 1 | 0 | 0 | no Formula tags | HS (no PDF found) |
| Maine | 4 | 0 | 0 | 0 | no Formula tags | none |
| Massachusetts | 4 | 4 | 3 | 0 | no Formula tags | none |
| Michigan | 2 | 2 | 0 | 0 | no Formula tags | 8 (no PDF found), HS (no PDF found) |
| Nebraska | 2 | 0 | 0 | 0 | no Formula tags | 8 (not reachable), HS (no PDF found) |
| Nevada | 3 | 3 | 3 | 0 | no Formula tags | HS (no PDF found) |
| New Mexico | 3 | 0 | 0 | 0 | no Formula tags | HS (no PDF found) |
| New York | 4 | 0 | 0 | 0 | no Formula tags | none |
| North Carolina | 4 | 2 | 1 | 0 | no Formula tags | none |
| Oklahoma | 3 | 3 | 0 | 3 | no Formula tags | HS (no PDF found) |
| Oregon | 4 | 4 | 0 | 0 | no Formula tags | none |
| Pennsylvania | 4 | 4 | 4 | 0 | no Formula tags | none |
| Rhode Island | 3 | 3 | 2 | 0 | no Formula tags | HS (no PDF found) |
| South Carolina | 4 | 3 | 0 | 0 | no Formula tags | none |
| Tennessee | 4 | 4 | 0 | 0 | no Formula tags | none |
| Texas | 4 | 4 | 3 | 0 | 19 of 19 | none |
| Washington | 3 | 3 | 3 | 0 | no Formula tags | none |
| Wisconsin | 3 | 3 | 3 | 0 | no Formula tags | HS (no PDF found) |
| **All 23 places** | **74** | **49** | **24** | **3** | **379 of 379** | **17** |

The tagged and spoken math columns count different PDFs once each. The reason for every empty slot is in survey.csv.

**No PDF measured in 28 places.**
- Not reachable by my rules (23): Alaska, Arizona, California, Colorado, Delaware, Florida, Georgia, Hawaii, Idaho, Iowa, Kentucky, Maryland, Minnesota, Mississippi, Missouri, New Hampshire, New Jersey, Ohio, South Dakota, Utah (high school: no PDF found), Virginia, West Virginia and Wyoming.
- Reached, but no PDF found (5): Alabama, Kansas, Montana, North Dakota and Vermont.

These lists are about my search. They do not say what those states post.

## Five real examples
1. **Every Formula tag has words.** Illinois, [Mathematics Grade 8 Samples to Success](https://www.isbe.net/Documents/Math-Grade-08-Samples-for-Success.pdf). 294 of 294 Formula tags have words.
2. **Math saved as pictures, with words on the pictures.** Pennsylvania, [2025 Item and Scoring Sampler- Algebra 1](https://www.pa.gov/content/dam/copapwp-pagov/en/education/documents/instruction/assessment-and-accountability/keystone-exams/keystone-exams-item-and-scoring-samplers/2025%20keystone%20algebra%20i%20item%20sampler.pdf). No Formula tags, but 166 of 166 figures have words, and expressions and fractions are among them.
3. **The whole question is one picture, and its words read the question out.** Nevada sends people to Smarter Balanced, which posts [Smarter Balanced Mathematics Practice Test Scoring Guide, Grade 8](https://portal.smarterbalanced.org/library/en/grade-8-math-practice-test-scoring-guide.pdf). 51 of 51 figures have words.
4. **The words send you to another version.** Oregon, [OSAS Mathematics Sample Test Scoring Guide, High School CAT](https://www.oregon.gov/ode/educator-resources/assessment/Documents/OSAS_Math_CAT_Sample_Test_Scoring_Guide_HS.pdf). 61 of 66 figures have words, but the ones on the question pictures name the question and say the full content is best viewed on the online portal with text-to-speech or a screen reader. They do not read the math, so this file is a no. (It prints questions in English and again in Spanish, so most pictures are counted twice.) The math may well be spoken on that portal. I did not test it.
5. **No tags at all.** Maine, [Paper Item Type Samplers - Math, For Students](https://www.nwea.org/uploads/ME2404_GHS_ITS_MATH_FINAL.pdf). 16 pages with text and 0 tags. The page it is linked from has an online sampler and mentions a text-to-speech resource.

Two more things worth knowing:
- **Having words is not the same as having the right words.** In Washington's [Math Grades 6-8 Student Sample Test Booklet](https://ospi.k12.wa.us/sites/default/files/2022-12/mathgrades6-8studentsampletestbooklet2018.pdf), a picture on page 2 shows two fifths plus four fifths. Its words say two fourths plus five fourths. I counted it as a yes, because this survey counts words and does not grade them.
- **A yes can be thin.** In Massachusetts' [MCAS 2026 released items, Grade 5 Mathematics](https://www.doe.mass.edu/mcas/2026/release/g5-math.pdf), the only spoken math is the reference sheet on page 5. Most other pictures say only "A graphic is shown." That is one of the 4 close calls.

## Limits
- **This is a tag count, not a screen reader test.** I did not listen to any file. Plain typed math such as 3 + 4 may read fine with no tag, and a tag with words may still be skipped by some software.
- **States offer other versions.** Beside the PDFs in 7 places (Louisiana, Maine, Nevada, New Mexico, New York, North Carolina and Oregon) I noticed at least one of these: braille, large print, text-to-speech or human reader versions. Others may have them where I did not look (column `other_versions_seen`). A no here is about one PDF. It never means that a state gives blind students nothing.
- **These are practice and released files, not the live test.** What students get on test day may be different.
- **It is one PDF per slot, picked by a written rule.** It is not a random sample or a full list of what states post, so 24 of 74 should not be stretched to all state tests. 28 of 51 places have no PDF in it.
- **Some files are near copies of each other.** Rhode Island's test uses Massachusetts questions, and in grades 3, 5 and 8 all but three or four pages have the same text. Without Rhode Island it is 22 of 71.
- **7 PDFs came from a web search only** (Connecticut, Louisiana and Nebraska). They sit on the state's site or its testing vendor's site, but I saw no page linking to them, so they may be files the state no longer points people to.
- **Some files are old.** The newest PDF I could reach is sometimes from years ago, while the state's current practice test is online.
- **The three Nevada files are Smarter Balanced guides**, made by a group of states. Other member states may use the same guides. I counted them only where a state page I could read led me to them.
- **A written rule decides what is math.** Graphs, shapes and tables with good descriptions are not counted as spoken math here. The "by hand" decisions were made by an AI model (Claude) looking at the pages and the stored words, not by a teacher or a blind reader. They are in their own columns so anyone can disagree.
- **It says nothing about whether any state follows any law.**

## How it was checked
- Every PDF was counted by two programs, one built on pypdf and one on pikepdf. I compared pages, tagged or not, all tags, Formula tags, Formula tags with words, figures with words and pages with no text. All 74 files matched, including 10 picked by a random seed that was fixed before the first download.
- A fresh AI reviewer, which had not seen the counting, downloaded 12 random rows again from the live links and counted them with its own program. All 12 matched. It also read every sentence here, and the wording and one status (Georgia) were fixed after that. No person has checked the table yet.
