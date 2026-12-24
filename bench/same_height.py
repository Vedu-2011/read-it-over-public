"""A second way to match a label to a reading: both boxes rebuilt with ONE letter-height rule (fh4 job 060, Dec 23 2026).

Why: the label boxes and the engine's boxes measure letter height in different ways. Label boxes were snapped to glyph
boxes from PyMuPDF (bench/snap_boxes.py; DEV-4 with its small glyph heights), drawn by eye (set B), or come from the
publisher's own marks (set A); the engine's box runs from each letter's baseline to its font's cap height. In the DEV-4
first look, 16 readings that say the right words overlapped their label by 0.48 to 0.49, just under the 0.50 cut, only
because of that. Decided Dec 23, 2026 (docs/CONTRACTS.md): this rule leads, the old rule is printed beside it.

The rule: a box is rebuilt from the printed letters whose middle lies inside it (2 points of slack, like
bench/snap_boxes.py), each letter given the same height, LOW em under its baseline to HIGH em above it (a sign whose ink
does not sit on its baseline, like a TeX root sign that hangs from it, or turned text, keeps its own box), plus the thin
drawn rules (fraction bars, root lines) wholly inside it. Label and reading are rebuilt the same way from the same
letters, then the same 0.50 cut applies (bench/score.match_readings). A box with no letter inside keeps its own box.

It can never pair a label with a neighbour's math: besides the 0.50 cut on the rebuilt boxes, at least half of the
letters of the smaller box must also be in the other one (letters in both / letters of the smaller >= SHARED). A
neighbour's letters are not the label's, and a box that only grazes a neighbour's edge shares a letter or two at most.
What counts as a right reading does not change: only which reading is compared with which label.
Positions only: no characters, text or tags are read, and nothing is printed.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable

from engine.glyphs import read_pages

LOW, HIGH = 0.2, 0.7       # em under and over the baseline that every letter gets
MIDDLE = 0.3               # a letter's middle, em over its baseline: inside the ink of digits, small letters and signs
MARGIN = 2.0               # points of slack around a box, as in bench/snap_boxes.py
RULE_HEIGHT = 2.0          # a drawn line at most this tall is a rule (fraction bar, root line)
SHARED = 0.5               # share of the smaller box's letters that must also be in the other box to be paired
UPRIGHT = 0.05             # how far from upright a letter may be turned (matrix b and c over a and d)

Box = tuple[float, float, float, float]


def _upright(glyph) -> bool:
    a, b, c, d = glyph.matrix[:4]
    return a > 0 and d > 0 and abs(b) <= UPRIGHT * a and abs(c) <= UPRIGHT * d


def _letters(page) -> list[tuple[int, Box, tuple[float, float]]]:
    """(glyph number on the page, same-height box, middle point) of every visible printed letter."""
    out = []
    for g in page.glyphs:
        if not g.visible or (g.ch is not None and not g.ch.strip()) or g.bbox[2] <= g.bbox[0]:
            continue
        base = g.origin[1]
        own_middle = (g.bbox[1] + g.bbox[3]) / 2
        if _upright(g) and base - LOW * g.size <= own_middle <= base + HIGH * g.size:
            box = (g.bbox[0], base - LOW * g.size, g.bbox[2], base + HIGH * g.size)
            middle = ((g.bbox[0] + g.bbox[2]) / 2, base + MIDDLE * g.size)
        else:   # turned text, or a sign that hangs from its baseline (a TeX root sign): its own box, same for both
            box = g.bbox
            middle = ((g.bbox[0] + g.bbox[2]) / 2, own_middle)
        out.append((g.i, box, middle))
    return out


def _rules(page) -> list[Box]:
    return [ln.bbox for ln in page.lines if ln.visible and ln.bbox[3] - ln.bbox[1] <= RULE_HEIGHT and ln.bbox[2] > ln.bbox[0]]


def rebuild(box: Box, letters, rules) -> tuple[Box | None, frozenset[int]]:
    """The same-height box of the letters (and rules) inside `box`, and which letters they are."""
    x0, y0, x1, y1 = box
    inside = [(i, b) for i, b, (mx, my) in letters
              if x0 - MARGIN <= mx <= x1 + MARGIN and y0 - MARGIN <= my <= y1 + MARGIN]
    if not inside:
        return None, frozenset()
    parts = [b for _, b in inside] + [r for r in rules if r[0] >= x0 - MARGIN and r[2] <= x1 + MARGIN
                                      and r[1] >= y0 - MARGIN and r[3] <= y1 + MARGIN]
    return ((min(p[0] for p in parts), min(p[1] for p in parts), max(p[2] for p in parts), max(p[3] for p in parts)),
            frozenset(i for i, _ in inside))


def with_same_height(rows: list[dict], pdf_of: Callable[[str], bytes]) -> list[dict]:
    """Copies of the rows (labels or readings) with "bbox_same" and "letters_same" added where a box can be rebuilt.
    A document that cannot be read keeps its rows as they are; they are then matched by their own boxes."""
    pages = defaultdict(set)
    for row in rows:
        if row.get("bbox"):
            pages[row["doc"]].add(int(row["page"]))
    found: dict[tuple[str, int], tuple[list, list]] = {}
    for doc, numbers in sorted(pages.items()):
        try:
            for page in read_pages(pdf_of(doc), sorted(numbers)):
                found[(doc, page.page)] = (_letters(page), _rules(page))
        except Exception:                              # positions only: a file the reader cannot open keeps its boxes
            continue
    out = []
    for row in rows:
        where = found.get((row["doc"], int(row["page"]))) if row.get("bbox") else None
        box, letters = rebuild(tuple(row["bbox"]), *where) if where else (None, frozenset())
        out.append({**row, "bbox_same": list(box), "letters_same": letters} if box else dict(row))
    return out


def same_box(row: dict):
    return row.get("bbox_same") or row.get("bbox")


def may_pair(label: dict, reading: dict) -> bool:
    """The neighbour guard: two rebuilt boxes are only compared when they hold mostly the same letters."""
    a, b = label.get("letters_same"), reading.get("letters_same")
    if a is None or b is None:                         # one of them kept its own box: only the 0.50 cut applies
        return True
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= SHARED
