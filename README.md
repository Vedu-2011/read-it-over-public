# Read It Over

Read It Over finds the math in a worksheet PDF and writes it into the file as words a screen reader can say.
On page 9 of the New York 2023 grade 3 released math test, question 16 asks "Which fraction is equivalent to
4/4?". In the original file, a screen reader gets "4", "4" after the question mark. After the fix, the fraction is a
Formula tag with the words "four fourths", in the right place in the sentence, and the four answer
choices read "A, two over one", "B, two halves", "C, four over one", "D, four halves". The page looks exactly the same.

Fractions are read the way a teacher reads them ("three fourths", "two and one half"). A researcher who studies STEM
education for blind students suggested this; it is one person's advice, not an endorsement. A whole number over 2 to 20
or 100 gets ordinal words. Everything else keeps "over" ("two over one", "x over four"), and so does any fraction whose
ordinal words could be heard two ways ("twenty fourths" could mean 20/4 or 1/24, so 20/4 is "twenty over four").
The engine reads its own words back and only keeps them if they give the same expression.
Add `--fraction-style over` for the Massachusetts answer-key wording ("four over four").

It runs on your computer. No cloud AI, no paid API: just numpy and pypdf.

## Run it (two commands)

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m engine fix worksheet.pdf -o worksheet.fixed.pdf --report report.json
```

`report.json` lists every formula written and every formula skipped, with the reason.
`python -m engine read worksheet.pdf` prints what the engine found, one JSON line per expression.
If a person has checked some words, pass them in with `--answers answers.json`
(`{"p9-e1": "four fourths"}`). This also writes formulas the engine marked "can't tell".
`--mode model` builds the trees with the trained relation model instead of the rules (the default stays `rules`).
`--fraction-style over` says 3/4 as "three over four" instead of "three fourths".

## How it works

1. `engine/glyphs.py` reads every glyph on a page: its character, box, font and the operator that draws it.
   It also finds the thin bars used as fraction lines.
2. `engine/rules.py` groups glyphs into expressions with simple layout rules: fractions, mixed numbers,
   powers, subscripts and roots.
3. `engine/check.py` checks each reading. Every glyph must be used exactly once, the layout must match within
   stated tolerances, and the speech must read back to the same tree. If any check fails, the reading
   is "can't tell", with the reason, and it is never written into the file.
4. In `--mode model`, `engine/relations.py` does step 2 instead: a small neural net (numpy only, weights in
   `engine/model/relations.json`, 59 KB) labels each pair of marks as over / under / power / subscript /
   inside root / next to / separate, and the tree is built from those labels. Its confidence is calibrated on
   documents it never trained on, and readings below the cut (0.9285, picked on DEV) become "can't tell".
   Training: `python -m engine.dev.train_relations` (seed fixed; made-up pages + MA 2021–2023).
5. `engine/fix.py` wraps the drawing operators in marked content and adds Formula elements with Alt text to
   the tag tree. Nothing that draws is changed.

## What I checked (on the DEV file, so these are dev checks, not test results)

On `ny2023g3.pdf`, the engine found 22 expressions and all 22 passed the checker.
The fixed file was then checked in five ways:
- PDFium (Chrome's PDF renderer) shows the same pixels at 150 dpi on all 29 pages.
- No text was lost: pdfminer reads the same 14,640 characters.
- `qpdf --check` is clean.
- veraPDF (PDF/UA-1) shows no new failure types, and one old type (missing MarkInfo) is gone.
- Chrome 160 opens it. So does macOS PDFKit, the library Preview uses: all 29 pages, same page 9 text,
  and an identical Quick Look thumbnail. Acrobat Reader is not installed here, so I did not check it.

Proof is in `docs/evidence/`. Run `python -m pytest` for the tests (138 pass, 1 known edge case marked xfail).

**Rules vs model (DEV table, one command: `python -m engine.dev.dev_table`, report in `docs/evidence/DEV-TABLE.md`).**
On 108 DEV expressions (MA 2024 grade 10 + NY Q16), the rules and the model **tie**: both get 80/108 right without the checker
(wording-tolerant scorer; 59/108 on the strict official scorer). With the checker and
the cut, the model answers fewer (86) and is wrong less often (7) than rules + checker (95 answered, 15 wrong). The
cut was picked on these same DEV files, so that last number is optimistic, and DEV has only 2 documents, so the
intervals are rough. Stored text and layout text get 36/108 (32 on the official scorer) and 0 of the 37 hard ones. On made-up test pages the
model is much better (97.5% vs 86.9% of trees exact), but made-up pages are not a real-world result.

The whole engine (both modes, with the model weights) runs in the browser through Pyodide: NY file read + fixed in
about 3.6 s per mode, output byte-identical to the Mac (`docs/BROWSER-CHECK.md`).

## Limits (read these)

- Rules are the default. The model did not beat them on real DEV files, so it is opt-in (`--mode model`).
  Fractions and mixed numbers are checked on real files most; powers and roots have few real examples.
- The engine only finds 2-D math (fractions, powers, roots), so plain one-line equations are not tagged yet.
- Pages that already have tags are left alone, so already-tagged files (like the MA 2022 test) get no
  formulas yet.
- Math drawn inside form XObjects is skipped.
- In rules mode the `confidence` numbers are fixed (0.9 for ok, 0.2 for can't tell) and not calibrated.
  In model mode they are calibrated, but on only a few real documents.
- No screen reader was tested and no screen reader user has tried it. The reading order in `docs/evidence/`
  comes from a program walking the tag tree. Chrome's own accessibility tree did not show the PDF content
  through CDP, so I could not check it that way (`docs/evidence/READING-ORDER.md`).
- Known edge case: when every glyph lands exactly on a half pixel, splitting one text-show operator in two can
  move a glyph by one pixel in PDFium. I have only seen this with a made-up test font. The real NY file
  shows 0 changed pixels.
- The NY 2023 grade 3 file is the DEV file. The frozen test files have not been opened.
