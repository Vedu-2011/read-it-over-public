# What VoiceOver said

**Newest first: after the stacked fraction fix, VoiceOver gave the words for all 5 fractions on the New York page.** The first run, below it,
is why the fix was made.

## Second run, Dec 25, 2026, 4:31 PM PT: stacked fractions

Same Mac, same kind of script, sound off, text from VoiceOver's box. The files were fixed by a later build (branch `fraction-tags`,
engine 52de0b7) that writes a stacked fraction as one piece (FRACTION-TAGS.md). How the app reads math did not change. This time
the page as New York posted it was checked too. The file holds only that page. The screen was filmed.

| File in Preview | Math words the script reached | VoiceOver gave them, word for word |
|---|---|---|
| New York 2023 Grade 3, page 8 (Questions 15 and 16), fixed | 5 | **5** |
| Census Bureau `sis-mm5`, PDF page 5, fixed | 4 | **4** |
| NASA worksheet `sm35-p9`, fixed, first 24 items only | 10 | **10** |

New York Question 16, item by item:

- **As posted:** `4` · `16` · `Which fraction is equivalent to ? 4` · `A 2 1 B 2` · `GO ON`
- **Fixed:** `16` · `Which fraction is equivalent to` · `four fourths, image` · `?` · `A` · `two over one, image` · `B` · `two halves, image` ·
  `C` · `four over one, image` · `D` · `four halves, image`

On the Census page it gave `q sub one equals blank` and `q sub three equals blank`, the two kinds of piece it lost in the first run.
The box was empty in two of the pictures, both where a single letter came next (B and C); the film shows both letters.

**Not checked in this run:** Census PDF pages 2 and 3 (the script stopped before the math), the rest of the NASA page, any other
program, NVDA, JAWS, and a person who uses a screen reader. VoiceOver still calls each piece an image.

# The first run, before the fix

An automated check of the Mac's own screen reader, run by Claude on December 25, 2026. It is not a test by a blind person.

**How.** MacBook, macOS 26.6, VoiceOver with its default settings, three PDFs fixed by the app and opened in Preview. A script
pressed Control-Option-Right Arrow to go item by item and saved a picture of VoiceOver's caption panel, the box that shows
the text it is speaking. The sound was meant to be off, so this is the text from the box. Nobody checked it by ear.
The three files are ones I practiced on. None is in the final test.

| Fixed PDF | Math words the app wrote on the pages checked | VoiceOver gave them, word for word |
|---|---|---|
| NASA worksheet `sm35-p9` | 21 | **21** |
| Census Bureau `sis-mm5`, PDF pages 2 and 3 | 8 | **4** |
| New York 2023 Grade 3, page 8 (Questions 15 and 16) | 5 | **0** |
| **All** | **34** | **25** |

## What worked: math on one line

The box showed the app's words and then "image", for example:

- `minus two open parenthesis minus five plus three close parenthesis, image`
- `plus three open parenthesis minus eight plus six close parenthesis minus three, image`
- `minimum equals blank, image`

"Image" is what VoiceOver called each of these. They are math in the file.

The app skipped 5 pieces on the same NASA page. There VoiceOver's box had the plain marks, and two problems ran together:

- `b) + 3 ( + 2 + 1 ) – 2 ( - 3 + 9 ) h)`
- `c) - 15 ( - 2 + 3 ) + 3 ( - 2 + 9 ) k) + 5 ( + 8 – 5 ) – 4 ( - 6 + 8 )`

## What failed: stacked fractions and small lowered numbers

New York Question 16, item by item: `Which fraction is equivalent to` · `4` · `4` · `?` · `A` · `2` · `1` · `B` · `2` · `2` · `C` ·
`4` · `1` · `D` · `4`. The words "four fourths" are in the file, but VoiceOver in Preview did not give them. On the Census
pages it did the same with Q1 and Q3: `Q`, `1`, `=`.

This matches what Apple's PDFKit handed over (WHAT-THE-BROWSER-HANDS-OVER.md): the words come through when the math is drawn
in one piece, and not when it is drawn in several.

## Not checked

- The original files, before the fix, in VoiceOver.
- Chrome, Safari, Firefox and Adobe Reader with VoiceOver.
- NVDA, JAWS and other screen readers, phones, tablets and Windows.
- The other pages of the Census file, and VoiceOver's "read all" command from start to end.
- A person who uses a screen reader.
