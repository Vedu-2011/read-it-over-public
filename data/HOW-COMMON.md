# Math missing from PDF stored order

I ran `python -m data.audit_order --sheets` against the nonfrozen sources and an AI agent looked at 10 rendered page crops for each reported PDF. A crop is a check that a candidate really shows the type of math the detector counted. The local JSON records the page, PDF-point coordinates and glyph IDs for each sampled crop. The page crops and results are in `~/Hackathons/_data/forge/audit/`.

The detector looks for two numeric rows separated by a short rule, raised digits without a stored power marker, radical glyphs drawn after their radicands or accompanied by separate bar glyphs, and inline equations with characters stored out of visual order. It checks for an Alt tag attached to the expression or an Alt describing the relevant notation attached to one of its marks. It counts a mixed number's stacked fraction where detected. A power or fraction may be part of a larger expression.

These are candidate counts from the detector, with a visual sample for each file. The PDF drawing and tagging methods limit which expressions it can find. Image-only math, unrecognized vector radicals, and failures outside the tested patterns can be missed. A zero means the detector found no qualifying case. The ten checks per file measure neither recall nor how a screen reader behaves. I omitted the six 2024 Massachusetts grades 3–8 information sheets because they have fewer than ten candidates to check. The 2019 Massachusetts release is missing from the corpus.

- **Massachusetts** had 7 flagged expressions among 681 detected candidates in 22 checked PDFs.
- **New York** had 133 flagged expressions among 133 detected candidates in 6 checked PDFs.

| Document | Candidates | Fractions | Powers | Roots | Equations | Flagged total | Eye checks |
|---|---:|---:|---:|---:|---:|---:|---:|
| ma2021g3 | 24 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2021g4 | 32 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2021g5 | 45 | 0 | 4 | 0 | 0 | 4 | 10 |
| ma2021g6 | 14 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2021g7 | 32 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2021g8 | 37 | 0 | 2 | 0 | 0 | 2 | 10 |
| ma2021g10 | 44 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2022g3 | 43 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2022g4 | 28 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2022g5 | 43 | 1 | 0 | 0 | 0 | 1 | 10 |
| ma2022g6 | 10 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2022g7 | 19 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2022g8 | 21 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2022g10 | 61 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2023g3 | 22 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2023g4 | 23 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2023g5 | 39 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2023g6 | 20 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2023g7 | 11 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2023g8 | 25 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2023g10 | 26 | 0 | 0 | 0 | 0 | 0 | 10 |
| ma2024g10 | 62 | 0 | 0 | 0 | 0 | 0 | 10 |
| ny2023g3 | 22 | 22 | 0 | 0 | 0 | 22 | 10 |
| ny2023g4 | 21 | 21 | 0 | 0 | 0 | 21 | 10 |
| ny2023g5 | 37 | 36 | 1 | 0 | 0 | 37 | 10 |
| ny2023g6 | 10 | 8 | 2 | 0 | 0 | 10 | 10 |
| ny2023g7 | 26 | 26 | 0 | 0 | 0 | 26 | 10 |
| ny2023g8 | 17 | 9 | 5 | 3 | 0 | 17 | 10 |

The acquisition links and checksums are in [SOURCES.csv](SOURCES.csv).
