# Page 9 reading order, before and after the fix (NY 2023 grade 3, DEV file)

This is a program reading the file. It is NOT a screen reader test and no screen reader user took part.
NY 2023 grade 3 is the DEV file: these are dev checks, not test results.

## How I made it

- Fix: `python -m engine fix ny2023g3.pdf -o ny.fixed.pdf --report r.json` (rules engine, `rules-1`).
- Reading order: `python -m engine.dev.reading_order <file> --page 9 --json <out>`.
  It walks the PDF tag tree depth first with pypdf 7.4.2, in true kid order. For each marked-content id
  it prints the text my glyph reader (`engine/glyphs.py`) finds under that id. A Formula element prints its
  Alt text. If the page has no tags, it prints the text in content-stream order.
- Chrome: `node engine/dev/chrome_ax.mjs <file> 9 <out>`. This is Playwright driving Google Chrome
  160.0.8195.44 headless (`--headless=new --force-renderer-accessibility=complete`) and asking
  `Accessibility.getFullAXTree` through CDP for every frame.

## Before (`reading-order-p9-before.txt`)

Page 9 has no tags. In content order, question 16 comes out as:

```
Which fraction is equivalent to  ?
4
4
A
2
1
B
...
```

The fraction reads as two loose numbers ("4", "4") after the question mark.

## After (`reading-order-p9-after.txt` / `.json`)

```
Which fraction is equivalent to
  Formula Alt="four over four"
?
A
  Formula Alt="two over one"
B
  Formula Alt="two over two"
C
  Formula Alt="four over one"
D
  Formula Alt="four over two"
```

Each fraction is a Formula element with its Alt text, placed right after the words to its left on the same
line, even when the fraction is drawn later in the page's content stream. Across the whole file, all 22
formulas the engine found were placed after their words (`formulas_after_host_text` in
`fix-ny2023g3-report.json`).

## Chrome (`chrome-ax-p9-before.json`, `chrome-ax-p9-after.json`)

This did not work, and I am saying so plainly. Chrome opens both files in its PDF viewer (29 pages; see
`fix-ny2023g3-chrome.json` and the screenshot). But through CDP the page content is one `EmbeddedObject` node
with 0 children. The viewer frame (288 nodes) holds only the toolbar and the page thumbnails. So I could not
read Chrome's own view of the tags this way, before or after. What I tried:
1. `--force-renderer-accessibility`, waiting 8 s, `Accessibility.getFullAXTree` on every frame.
2. `--force-renderer-accessibility=complete`, waiting 15 s, same call.
Next things to try (not done): a headed Chrome with the macOS accessibility API (AXUIElement) or VoiceOver
itself, run by a person.
