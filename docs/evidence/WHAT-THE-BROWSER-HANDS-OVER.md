# What the browser hands over

**Chrome's PDF viewer ignores the words my fix adds, and Apple's PDFKit (what Preview uses) does not hand them over on the
New York sample page.** Firefox does put them in the page it builds.

This is NOT a screen reader test. No screen reader was turned on and nobody who uses one took part. I read the
accessibility tree: the list of text, pictures and labels a program offers to a screen reader. What a screen reader says
from that list can be different. Read by a script on December 25, 2026.

## Question 16, word for word

The question on paper: Which fraction is equivalent to 4/4? A 2/1, B 2/2, C 4/1, D 4/2. The words my fix writes into the
file (as the Alt text of a Formula tag) are: four fourths, two over one, two halves, four over one, four halves.
`|` is a new line or a new item in the tree.

| Program and version | Original file | Fixed file |
|---|---|---|
| **Google Chrome for Testing 161.0.8219.4** as it ships (Google's build of Chrome for automatic tests) | `Which fraction is equivalent to ? 4 \| 4 \| A 2 \| 1 \| B 2 \| 2 \| C 4 \| 1 \| D 4 \| 2` | The same, letter for letter. **None of the five.** |
| The same Chrome with its own test switch `PdfTags` turned on (off by default) | The same as above | `Which fraction is equivalent to` **four fourths** `?` A **two over one**, B **two halves**, C **four over one**, D **four halves**. Each is a math item with the words as its description, and the drawn digits inside it. **All five, in the right places.** |
| **Apple PDFKit**, macOS 26.4.1 (Preview 11.0 is built on it) | `4 \| 16 \| Which fraction is equivalent to ? \| 4 \| A 2 \| 1 \| B 2 \| 2 \| C 4 \| 1 \| D 4 \| 2` (the top 4 comes before the question) | `Which fraction is equivalent to \| 4 \| 4 \| ? \| A \| 2 \| 1 \| B \| 2 \| 2 \| C \| 4 \| 1 \| D \| 4 \| 2`. The order is now right, but each fraction is a group with no label. **None of the five.** |
| **Firefox 162.0.1** (Playwright's build), the page it builds to show a PDF | `Which fraction is equivalent to ? \| 4 \| 4 \| A 2 \| 1 \| B 2 \| 2 \| C 4 \| 1 \| D 4 \| 2` | `Which fraction is equivalent to` **four fourths** `?` A **two over one**, B **two halves**, C **four over one**, D **four halves**. The words are an `aria-description` on a plain `span`, and the drawn digits are still there too. **All five, in the right places.** |
| **The web copy** (the HTML file the site saves), in Chrome for Testing 161 | There is no original | `16 Which fraction is equivalent to` [fraction: 4, 4] `?` A [fraction: 2, 1] B [fraction: 2, 2] C [fraction: 4, 1] D [fraction: 4, 2]. Real math (MathML) in the right places. It holds a fraction with a top and a bottom, **not the words**. A screen reader has to make the words itself. |
| **The site's own page** after the sample is read, in Chrome for Testing 161 | "The file said": `Which fraction is equivalent to ? 4 4` | Five buttons in a group called "Your worksheet": **fraction: four fourths**, **fraction: two over one**, **fraction: two halves**, **fraction: four over one**, **fraction: four halves**. **All five**, but as a list: the question around them is not in that group. Only the first one is also shown inside its sentence, under "It says now". |

The plain text around the math came through in every row. Without that, a missing word would mean nothing.

## What it means

- The words are in the file. Whether a student gets them depends on the program that opens it.
- **Chrome** does pass on the Alt text of a real picture. It does not pass on the Alt text of math. The code for it is
  there and it works, but it is switched off. In Chromium's source at 161.0.8219.4, `pdf/pdf_features.cc` line 47:
  `BASE_FEATURE(kPdfTags, base::FEATURE_DISABLED_BY_DEFAULT);`. The same source turns a Formula tag into a math item
  (`pdf/pdf_accessibility_constants_helper.cc` line 53) and its Alt into a description
  (`components/pdf/renderer/pdf_accessibility_tree_builder_structure.cc` lines 458 to 460).
- **PDFKit and Firefox are opposites.** It depends on how many pieces the math is drawn in. PDFKit hands over the
  words when the tag holds one piece. Firefox hands them over when it holds more than one, and with one piece it makes an
  empty math item with only the drawn characters. My fix tags a stacked fraction as three pieces: the top, the bottom and the line. Math
  written on one line is usually one piece.

## Three practice worksheets

Two are NASA pages and one is from the Census Bureau. All three are public domain and none is in the final test. The
numbers count the math my fix wrote words for, and how many of those came out word for word. The original files have none.

| Fixed file | Words written | Drawn in one piece | Chrome for Testing | The same with `PdfTags` | Firefox | PDFKit |
|---|---|---|---|---|---|---|
| New York 2023 Grade 3, page 8 | 5 | 0 | 0 | 5 | 5 | 0 |
| NASA `sm35-p9` | 21 | 21 | 0 | 17 | 0 | 21 |
| Census Bureau `sis-mm5` | 12 | 6 | 0 | 12 | 6 | 6 |
| NASA `sm67-7p76` | 3 | 3 | 0 | 2 | 0 | 3 |
| **All 41** | **41** | **30** | **0** | **36** | **11** | **30** |

With `PdfTags` on, Chrome still misses 5 of the 41. In those five it puts the math's characters in with the words around them,
and makes no math item. In some of the 36, part of the math's characters end up outside the math item too.

Two made-up pages show the readers work: each has a real picture with Alt text and one piece of math with Alt text. All
of the programs hand over the picture's words on both pages. The math follows the same one-piece rule.

## A test of one possible change (not in the app)

I made a copy of the fixed New York page with each fraction's three pieces put inside one. It looks the same, pixel for
pixel. PDFKit then hands over all five, and Firefox drops all five. Calling the tag a Figure instead of a Formula, in one
piece, worked in both, but then the file calls the fraction a picture and not math. Chrome as it ships gave none of the
five either way.

## Not checked

- Any screen reader: VoiceOver, NVDA, JAWS or others.
- The Google Chrome app people have on their computers. This is Google's test build, run without a window. Google can
  turn a switch on for some people from its side, and I can't see that.
- Preview itself and Safari. I read PDFKit inside a small program with no window.
- Firefox's own accessibility tree. I read the page it builds, one step earlier.
- Adobe Acrobat and Reader, Edge, phones, tablets and Windows.

## Run it again

    cd web && npm ci && npx playwright install chromium firefox && npm run build && cd ..
    # save the three worksheets (addresses in data/worksheets.csv) as WORK_DIR/orig/NAME.pdf, then for each NAME:
    .venv/bin/python -m engine fix WORK_DIR/orig/NAME.pdf -o WORK_DIR/fixed/NAME.pdf --report WORK_DIR/fixed/NAME.json
    .venv/bin/python engine/dev/ax_tree.py WORK_DIR
    (cd web && node scripts/serve-out.mjs 3125) &
    node engine/dev/ax_tree.mjs site http://localhost:3125/fix/ WORK_DIR/out

The reading takes about a minute and makes no sound. The PDFKit part needs a Mac.
