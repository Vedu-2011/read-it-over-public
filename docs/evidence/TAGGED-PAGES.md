# How files that already have tags hold their math (fh4 job 040, step 1, Dec 23 2026)

Practice files only. Command: `.venv/bin/python -m engine.dev.tagged_survey` (refuses any path with "frozen" in it).
Rows: `docs/evidence/tagged-pages.json`. A "math piece" is one reading the engine finds (any status) on a page that
today's fixer skips because the page already has tags (`/StructParents`, or text inside marked content with an MCID).

- **DEV-3 practice worksheets**: only the 40 pages with labels. 164 math pieces (144 read "ok") on 16 tagged pages in
  12 documents. (The job's 144-of-201 figure counts labels; this counts the engine's readings.)
- **State tests**: Massachusetts 2021-2024 (every page) and New York 2023 grades 3-8. 1,472 pieces on 277 tagged pages
  in 23 Massachusetts files. New York 2023 has a tag tree, but its pages carry no `/StructParents`, so today's fixer
  already writes into them; none of its pieces are counted here.

## Where the math sits

| | DEV-3 | State tests |
|---|---:|---:|
| inside a tag the ParentTree names | 162 | 1,470 |
| marked as decoration (Artifact) | 2 | 2 |
| text outside every tag | 0 | 0 |
| inside a Form XObject | 0 | 0 |
| marked, but no ParentTree entry | 0 | 0 |

## What already says it (tags above the math, or a marked piece around it)

| | DEV-3 | State tests |
|---|---:|---:|
| nothing says it | 162 | 311 |
| Alt or ActualText with math words ("over", "plus", "equals" ...) | 0 | 1,087 |
| Alt with other words | 0 | 72 |

So the Massachusetts files already speak most of their math; the practice worksheets speak none.

## Which tag owns it (RoleMap applied)

| role | DEV-3 | State tests |
|---|---:|---:|
| P | 70 | 172 |
| LBody (list item text) | 52 | 135 |
| Figure + P (math runs from a Figure into words) | 25 | 3 |
| Figure alone | 9 | 339 |
| P + Span | 6 | 10 |
| Span | 0 | 524 |
| Formula | 0 | 265 |
| other (TD, Figure + LBody, LBody + Span) | 0 | 22 |

Every DEV-3 Figure that holds math has no Alt (Word writes an equation object as a Figure).

## Shape of the marking

`own` = the marked pieces hold only this math; `mixed` = they also hold words. `wraps_text` = the marking starts
outside a BT..ET text block and wraps whole blocks (Word: one tag around many one-word blocks; InDesign: one tag around
one block); `inside_text` = the marking starts inside the text block.

| shape | DEV-3 | State tests |
|---|---:|---:|
| mixed, wraps text, one marked piece | 97 | 80 |
| own, wraps text, several pieces | 22 | 12 |
| own, wraps text, one piece | 19 | 218 |
| mixed, wraps text, several pieces | 17 | 5 |
| mixed, inside text, one piece | 7 | 125 |
| own, inside text, one piece | 0 | 661 |
| own, inside text, several pieces | 0 | 172 |
| own, partly inside and partly wrapping, several | 0 | 168 |
| mixed, other (inside text several, partly inside) | 0 | 29 |

## What the PDF rules allow (why "wraps text" matters)

A marked sequence (BDC..EMC) and a text block (BT..ET) must each nest properly (ISO 32000, marked content). So a tag
that starts outside a text block can only be cut where no text block is open. Word draws every word run as its own
text block, so its tags can be cut between blocks. InDesign wraps one text block per tag; to cut inside that block the
tag is first moved inside it (BT, BDC .. EMC, ET), which is allowed only when nothing that draws sits between the tag
and the block. Anything else is skipped with a plain reason.

## Order of work (from the counts)

1. One marked piece holding words and math (97 + 7 in DEV-3): cut the tag around the math, Formula in the same parent.
2. Math spread over several marked pieces of one parent (22 + 17), including InDesign's Span inside a P.
3. A marked piece that holds only the math (19): no cut, the piece moves under a new Formula.
4. Figure with no Alt that holds only the math (9, plus the 25 that run from a Figure into words): last, and only if
   it can be proved safe.
5. Never: Artifact math (moving it into the tags would change what is decoration), math that already has spoken words
   (reported as already spoken), math under a tag whose Alt or ActualText covers more than the math.
