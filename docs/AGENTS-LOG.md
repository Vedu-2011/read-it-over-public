# Agent log (real events only)
- 2026-12-22 · planner · picked the idea after a check on real files: the first plan (general PDF tagging) died when 138 of 150 sampled handbooks turned out to be tagged already.
- 2026-12-22 · fh1 · Claude Code · built the rules engine first slice: glyph reader, layout rules, checker, speech/MathML, `engine.fix` (Formula tags with Alt, pixels identical on all 29 pages of the NY dev file), reading-order script. My own new test caught a PDFium one-pixel shift when a text show is split on a half pixel (made-up font only; kept as an xfail test).
