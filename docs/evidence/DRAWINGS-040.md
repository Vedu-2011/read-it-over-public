# Drawings nothing reads aloud — checked by eye (fh1, job 040 step 5, Dec 23 2026)

`engine/drawings.py` adds one field to the fix report, `pages_with_unread_drawings` (docs/CONTRACTS.md). It points at
coordinate planes, shapes, number lines, tables of values, fraction models and labelled pictures that no reading covers,
so the app can tell the teacher a person has to describe them.

How I checked: I drew each flagged box in red on the rendered page (PDFium) and looked at every page myself, in 2x2
contact sheets. Pages came from the 34 TRAIN/DEV files only (967 pages); no frozen file was opened. Each set was picked at
random before I looked at it: about two thirds from flagged pages and one third from quiet pages, so both false alarms
and misses show up.

| Set | When I looked | Flagged pages | Flagged and really a drawing | False alarm pages | Quiet pages | Quiet and really nothing | Missed pages |
|---|---|---|---|---|---|---|---|
| 3 | first look, before any fix from it | 24 | 24 | 0 | 16 | 12 | 4 |
| 4 | first look, after the set 3 fixes | 26 | 25 | 1 | 14 | 14 | 0 |
| 4 | after the last fixes (same 40 pages) | 25 | 25 | 0 | 15 | 15 | 0 |

- The set 3 misses were two number lines shorter than the old height floor, a two-way table with many words, and a
  scatter plot that an "answer bubble" rule wrongly dropped. All four are flagged now (I lowered the height floor to
  8 points for drawings with a long line, capped the "table of words" rule at 15% digits, and removed the bubble rule).
- The set 4 false alarm was a New York cover page: one picture covering the whole page. Pictures covering half the page
  or more are now skipped.
- Box-level slips on pages that were still right: a few small boxes over words drawn as outlines (a "1 pound = 0.45
  kilogram" line on a reference sheet), and a table title. Drawings shorter than one line of type (12 points) now need a
  long line, like a number line's axis, so these are gone; a row of drawn cookies (16 points tall) is still flagged.
- Known gap (read the field as "this page has at least these"): on two right pages a second drawing beside a flagged
  one had no box of its own (buckets C and D on ma2023g4 p9, square C on ma2022g4 p26). The page still gets its warning.
- Honest note: set 4's last row was checked after I used set 4 to tune, so the clean numbers are the first-look rows:
  49 of 50 flagged pages were real drawings, and 26 of 30 quiet pages were really quiet.

Whole TRAIN/DEV run (967 pages, readings from `engine.read`): 274 pages flagged, 529 boxes (456 diagram, 73 table, 0
picture). Real pages with broken drawing commands: 0.
