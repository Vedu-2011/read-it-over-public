# Codebook for survey.csv

One row for each state and grade slot: 51 places (50 states and DC) x 4 slots = 204 rows.
Rows without a PDF have empty measurement columns. When one PDF fills two slots, it has two rows with the same `sha256`.

| Column | What it means |
| --- | --- |
| `state` | Two-letter postal code. |
| `state_name` | Full name of the state, or District of Columbia. |
| `grade` | The slot: 3, 5, 8 or HS (high school). |
| `status` | `picked` = one PDF was measured, `not_reachable` = a site was closed to me under the rules in METHOD.md, `no_pdf_found` = I looked and did not find one. |
| `reason` | Why there is no PDF in this slot; empty when there is one. |
| `title` | The title of the PDF, from the file or from the link to it. |
| `kind` | What sort of file it is: released_test, released_items, practice_test, sample_items or scoring_guide. |
| `course` | The high school course or grade the test is for, when there is one. |
| `year` | The latest year printed in the title, on the page or in the link. |
| `linked_from` | The page where I found the link, or a note that only a web search led to the file. |
| `pdf_url` | The address the PDF was downloaded from. |
| `date_checked` | The day I looked. |
| `sha256` | The fingerprint of the exact file I measured, so a later change to the file can be spotted. |
| `bytes` | File size in bytes. |
| `pages` | Number of pages. |
| `tagged` | `yes` if the file has a structure tree with at least one tag. |
| `marked_flag` | `yes` if the file calls itself tagged (its "Marked" setting); recorded only, it does not decide anything. |
| `structure_tags` | How many tags of any kind are in the structure tree. |
| `formula_tags` | How many Formula tags there are, the PDF tag made for math. |
| `formula_with_alt` | How many Formula tags have real words in Alt. |
| `formula_with_actualtext` | How many Formula tags have real words in ActualText. |
| `formula_with_words` | How many Formula tags have real words in Alt, ActualText or both. |
| `figure_tags` | How many Figure tags there are. |
| `figures_with_alt` | How many Figure tags have any words in Alt or ActualText, even filler such as "NONE" or "A graphic is shown." |
| `other_tags_with_words` | How many tags that are not Formula or Figure have words in Alt or ActualText. |
| `marked_text_with_words` | How many marked pieces of page content have words in Alt or ActualText. |
| `mathml_attached` | `yes` if the file has a MathML tag or an attached MathML file. |
| `pages_no_text` | How many pages never draw any text. |
| `pages_blank` | How many of those pages draw nothing else either. |
| `plain_picture_file` | `yes` if at least 9 of every 10 pages have no text. |
| `producer` | The program that wrote the PDF, as the file says. |
| `creator` | The program the document was made in, as the file says. |
| `pdf_made` | The creation date stored in the file, as YYYYMMDD. |
| `sealed` | `yes` if the file is a sealed test file for another part of this project, so its tags were counted and no page was opened. |
| `figure_alt_is_math_by_hand` | Decided by looking: `yes` = at least one figure is typed math and its Alt reads it out, `no` = figures have Alt but none does that, `none` = no figure has Alt, `not looked at` = sealed. |
| `other_words_are_math_by_hand` | The same decision for words on other tags and on marked text. |
| `spoken_math` | The answer: YES, NO or CAN'T TELL, by the rules in METHOD.md. |
| `close_call` | `yes` if the YES rests on one or two pictures or symbols that another person could judge differently. |
| `second_route_check` | `match` if a second program (pikepdf) got the same pages, tagged or not, all tags, Formula tags, Formula tags with words, figures with words and pages with no text. |
| `other_versions_seen` | Accessible, translated or online versions I noticed beside the PDF; empty means I noticed none, not that none exist. |
| `note` | Anything a reader should know about this row. |
