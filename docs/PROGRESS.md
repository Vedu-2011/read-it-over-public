# PROGRESS — notes between lanes

## 2026-12-22 · fh1 (engine) · contract extensions (added fields only; nothing renamed)

Reading (from `engine.read`):
- `"problems"`: list of plain-English strings from the checker (empty when ok). Use it to explain "can't tell".
- `"mode": "rules"`: which reader made it (the trained model will say something else).
- `confidence` is fixed (0.9 ok / 0.2 cant_tell). NOT calibrated: don't show it as a percentage.

Tree nodes:
- `frac` may carry `"line"`: the index of the bar in the page's line list (used by `fix` to tag the bar).
- `root` carries `"g"` (the radical glyph), `"bar"` (box of its top bar, or null) and, when there is a bar,
  `"line"` (its index in the page's line list), same idea as `frac`.

Glyph entries in a Reading keep the contract fields `i, ch, bbox, size, font`. Ignore any extra keys.

`engine.fix(pdf_bytes, readings, answers)`:
- `answers` = `{reading id: words a person confirmed}`. Replaces the engine's words, and also writes
  readings the engine marked cant_tell. CLI: `--answers answers.json`.
- report = `{version: "rules-1", formulas_written: [ids], formulas_skipped: [{id, why}],
  pages_tagged: [{page, struct_parents, paragraphs, formulas, formulas_after_host_text, mcids}],
  pages_already_tagged: [page numbers], struct_tree_created: bool, marked_set: bool}`.
- skip reasons besides the checker's `why`: `page_already_tagged`, `inside_form_xobject`,
  `glyph_in_two_formulas`, `no words`.
- Pages that already have tags are left alone in this version (MA-style files get no formulas yet).

Dev tools (not run time): `python -m engine.dev.verify_fix orig.pdf fixed.pdf --page 9 --json out.json`,
`python -m engine.dev.reading_order file.pdf --page 9`, `node engine/dev/chrome_open.mjs a.pdf b.pdf`,
`node engine/dev/chrome_ax.mjs file.pdf 9 out.json`, `swift engine/dev/pdfkit_open.swift a.pdf b.pdf`.
