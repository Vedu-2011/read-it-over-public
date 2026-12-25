# What VoiceOver said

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
