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
