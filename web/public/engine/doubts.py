"""Page layouts that look like math but often are not, found by trying hard to make the engine say something wrong.
Each one only lowers a reading to cant_tell; none of them changes what is read.

- A word space inside a number: "5 + 2 3" in a font whose space is narrower than the join limit reads "twenty three".
- Two numbers side by side with nothing between them: "2 3/4" typed as a mixed number.
- A number just before a fraction but left out of the reading: "2 3/4" with a wide gap reads "three fourths".
- Text turned, upside down or mirrored: the marks come out in reverse order ("x = 15" upside down reads "51 = x").
- Text squashed to a hairline, or with a shape or picture painted over it: the reader may not see it.
- A number right above a fraction's top: a column sum (47 over +15 over a rule over 62), not a fraction.
- A fraction bar that runs straight on into another line: one cell of a table border, not a fraction bar.
"""
from __future__ import annotations

from .glyphs import PageContent
from .rules import DIGITS, Box, vbox
from .tree import children, glyph_ids

NUMBER_SPACE = 0.2    # digits of one number this far apart (em) may be two numbers split by a word space (Times 0.25,
                      # Helvetica 0.278; real digits in DEV and TRAIN sit at most 0.146 apart)
COLUMN_REACH = 1.0    # a digit this close above a fraction's top (em) stacks it into a column sum
DENOMINATOR_GAP = 0.6  # a bar this close above a digit (em) makes the digit the bottom of a fraction
COLUMN_SIDE = 0.2     # how far past the bar's ends the column may reach, em
WHOLE_REACH = 1.0     # a digit this close before a fraction's bar (em), outside the reading, may be its whole number
TURN = 0.1            # text turned more than this (sine of the angle) is not read: answer keys printed upside down
SQUASH = 0.3          # text this much flatter or thinner than normal is a speck or a sliver, not a readable mark
SLANT = 0.35          # a slant up to this is italic, not turned
SEGMENT_TOUCH = 0.25  # another line this close to a bar's end (em), on the same height, makes the bar a table rule
SEGMENT_HEIGHT = 1.0  # same height means centres within this many points (or the line's thickness)


def doubts(page: PageContent, tree: dict) -> list[str]:
    used = set(glyph_ids(tree))
    out: list[str] = []
    out += _whole_number_before(page, tree, used)
    out += _turned_text(page, used)
    out += _painted_over(page, used)
    for node in _walk(tree):
        if node["t"] == "num":
            out += _number_gaps(page, node)
        elif node["t"] == "row":
            out += _numbers_side_by_side(node)
        elif node["t"] == "frac":
            out += _column_above(page, node, used)
            out += _segmented_bar(page, node)
    return out


def _walk(node: dict):
    yield node
    for c in children(node):
        yield from _walk(c)


def _number_gaps(page: PageContent, node: dict) -> list[str]:
    for a, b in zip(node["g"], node["g"][1:]):
        ga, gb = page.glyphs[a], page.glyphs[b]
        if vbox(gb).x0 - vbox(ga).x1 > NUMBER_SPACE * max(ga.size, gb.size):
            return [f"a gap inside {node['v']} may be a space between two numbers"]
    return []


def _numbers_side_by_side(node: dict) -> list[str]:
    kids = node["c"]
    for a, b in zip(kids, kids[1:]):
        if a["t"] in ("num", "mixed") and b["t"] in ("num", "mixed", "frac"):
            return ["two numbers sit side by side with no sign between them"]
    return []


def _top(page: PageContent, node: dict) -> float | None:
    ids = glyph_ids(node)
    return max((vbox(page.glyphs[i]).y1 for i in ids), default=None)


def _column_above(page: PageContent, node: dict, used: set[int]) -> list[str]:
    bar = Box(*node["bar"])
    ids = glyph_ids(node)
    if not ids:
        return []
    size = max(page.glyphs[i].size for i in ids)
    top = _top(page, node["n"])
    if top is None:
        return []
    lo, hi = bar.x0 - COLUMN_SIDE * size, bar.x1 + COLUMN_SIDE * size
    for g in page.glyphs:
        if g.i in used or not g.visible or g.ch not in DIGITS:
            continue
        b = vbox(g)
        if lo <= b.cx <= hi and 0 <= b.y0 - top <= COLUMN_REACH * size and not _under_a_bar(page, b, size):
            return ["the number above the top of this fraction makes it look like a column sum"]
    return []


def _under_a_bar(page: PageContent, b: Box, size: float) -> bool:
    """The digit is the bottom of another fraction (answer choices stacked in a column), not a row of a sum."""
    for ln in page.lines:
        x0, y0, x1, _ = ln.bbox
        if ln.visible and ln.kind == "hbar" and x0 <= b.cx <= x1 and 0 <= y0 - b.y1 <= DENOMINATOR_GAP * size:
            return True
    return False


def _segmented_bar(page: PageContent, node: dict) -> list[str]:
    bar = Box(*node["bar"])
    ids = glyph_ids(node)
    size = max((page.glyphs[i].size for i in ids), default=12.0)
    own = node.get("line")
    for k, ln in enumerate(page.lines):
        if k == own or not ln.visible or ln.kind != "hbar":
            continue
        x0, y0, x1, y1 = ln.bbox
        if abs((y0 + y1) / 2 - bar.cy) > max(SEGMENT_HEIGHT, ln.thickness):
            continue
        if -1 <= x0 - bar.x1 <= SEGMENT_TOUCH * size or -1 <= bar.x0 - x1 <= SEGMENT_TOUCH * size:
            return ["the fraction bar runs on into another line, like a table border"]
    return []


def _whole_number_before(page: PageContent, tree: dict, used: set[int]) -> list[str]:
    first = tree["c"][0] if tree["t"] == "row" and tree["c"] else tree
    if first["t"] != "frac":
        return []
    bar = Box(*first["bar"])
    ids = glyph_ids(first)
    size = max((page.glyphs[i].size for i in ids), default=12.0)
    for g in page.glyphs:
        if g.i in used or not g.visible or g.ch not in DIGITS:
            continue
        b = vbox(g)
        if b.y0 <= bar.cy <= b.y1 + 0.3 * size and 0 <= bar.x0 - b.x1 <= WHOLE_REACH * size:
            return ["a number just before the fraction may be its whole number (a mixed number)"]
    return []


def _turned_text(page: PageContent, used: set[int]) -> list[str]:
    for i in used:
        a, b, c, d = page.glyphs[i].matrix[:4]
        if not (a > 0 and d > 0 and abs(b) <= TURN * a and abs(c) <= SLANT * d):
            return ["some of this text is turned, upside down or mirrored"]
        if not SQUASH <= d / a <= 1 / SQUASH:
            return ["some of this text is squashed flat or stretched thin, so it may not be readable"]
    return []


def _painted_over(page: PageContent, used: set[int]) -> list[str]:
    if used & page.covered:
        return ["a shape or picture is painted over part of this, so some of it may be hidden"]
    return []
