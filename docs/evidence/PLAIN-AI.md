# Compared with plain Claude (practice pages)

Commands: `python -m engine.dev.plain_ai ask` (needs an API key) and `python -m engine.dev.plain_ai score` (offline).
Model: claude-opus-5-6, effort medium, one request per page, one run. Cost: $3.95. The raw answers write out the math of Massachusetts test pages, which I may not share in changed form, so they are not in this repository.
These are practice pages I also used to fix mistakes, so the numbers favour my app. The frozen test files were not used.

Claude got the page in one of two ways: the text the file stores, or a picture of the page (110 dpi). It was told how to
word fractions, powers and brackets, so it loses nothing for wording. A label also counts as found when it sits inside a
longer answer.

## Pages with an answer key (108 labels)

| Reader | Found and right |
|---|---|
| Claude, picture of the page | 106 of 108 |
| Claude, stored text | 103 of 108 |
| Read It Over | 90 of 108 |

- Claude's two "misses" from the picture are labels with odd wording by the publisher ("A equals I w"), so it really got
  all 108.
- My app's 18 misses are all on one formula sheet with hidden text.
- Claude's three real misses from stored text are all in New York grade 3, question 16. The choices are 2/1, 2/2, 4/1 and
  4/2. From the stored text it answered one half, two halves, one fourth and two fourths, and did not say it was unsure.

## Pages without an answer key (New York 2023, grades 4 to 8)

My app gives 168 confident readings there. Compared with Claude:

| Claude read | Same as my app |
|---|---|
| the picture | 158 of 168 |
| the stored text | 114 of 168 |

- This is counted on the readings my app gives. Earlier builds gave 150 and then 159 of them, so the bottom number
  moved because the app reads more now. Claude's answers are the same ones; nothing was asked again.
- Ten are not in Claude's picture answers. Nine are percents printed in a sentence, like "75%", which the app reads since December 24
  and Claude did not list. The other is "x equals blank" (grade 8, page 29, question 43), where the page prints
  "Answer x = ______". An AI agent looked at each of the ten on its page: my app's readings are right.
- From the stored text, 54 do not match: the same nine percents and 45 others. Most of the 45 are "can't tell" from Claude, because the file stores the letters broken. A few are wrong readings, such
  as a power put on the wrong part.
- Until December 23 I counted 112. The scorer marked two right answers from Claude (grade 8, page 11) as misses because my
  app says "end power" before a closing bracket and Claude did not. Fixed, so 114.
- Two readers agreeing is good evidence, not proof. They could share a mistake.

## What my app misses

From the pictures Claude listed 341 items on these five tests, and 188 of them are not in my app's list. Many are single
letters or point names, which I leave out on purpose, and three are square roots we both read but word differently. The
real misses are mostly fractions and inequalities:

- on pages that are one big picture with no text (19 of 198 pages in the six tests)
- inside drawn tables and diagrams
