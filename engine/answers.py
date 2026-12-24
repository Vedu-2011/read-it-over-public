"""Answer lines that are drawn, not typed: the rule after "3 + 4 =" or after "Minimum =". (job 050)

A drawn line counts as a blank only when it could not be anything else: it lies at the foot of the row, right beside
a sign such as "=" or "+", with nothing written on it and nothing tucked under it. In the tree it is a text leaf
"blank" with no marks and "line" = its index in page.lines.
"""
from __future__ import annotations

from .tree import BLANK

SIGNS_BESIDE = set("=+\u2212\u00d7\u00f7<>\u2264\u2265\u2260")   # a line beside one of these is a place to write
SHORTEST, LONGEST = 1.2, 25.0       # how long an answer line is, em
FOOT = (-0.35, 0.1)                 # where it lies next to the row's baseline, em
BESIDE = 0.9                        # how far from the sign it may start, em
WRITING = 1.0                       # nothing may stand on the line within this height, em
TUCKED = 0.35                       # ... or touch it from below within this depth, em
NAME_GAP = 0.6                      # a name stands this close to its "=", em
NAME_ALONE = 1.0                    # ... and nothing stands before the name within this distance, em


def answer_lines(pm) -> dict[int, int]:
    """line index -> the sign it lies beside."""
    out: dict[int, int] = {}
    signs = [i for i in pm.atoms if pm.g(i).ch in SIGNS_BESIDE]
    for k in pm.bars:
        if k < 0 or not signs:
            continue
        lb = pm.bar_box(k)
        for i in signs:
            g, sb = pm.g(i), pm.box[i]
            size = g.size
            if not SHORTEST * size <= lb.w <= LONGEST * size or not FOOT[0] * size <= lb.cy - g.origin[1] <= FOOT[1] * size:
                continue
            if not (0 < lb.x0 - sb.x1 <= BESIDE * size or 0 < sb.x0 - lb.x1 <= BESIDE * size) or not _empty(pm, k, size):
                continue
            out[k] = i
            break
    return out


def _empty(pm, k: int, size: float) -> bool:
    """Nothing is written on line k, nothing hangs right under it, and it is not one of several ruled lines."""
    lb = pm.bar_box(k)
    for i in pm.atoms:
        b = pm.box[i]
        if min(b.x1, lb.x1) - max(b.x0, lb.x0) > 0.05 * size and -TUCKED * size <= b.y1 - lb.y0 and b.y0 - lb.y1 <= WRITING * size:
            return False
    for m, ln in enumerate(pm.page.lines):
        x0, y0, x1, y1 = ln.bbox
        if m != k and ln.visible and x1 >= lb.x0 - 0.2 * size and x0 <= lb.x1 + 0.2 * size and \
                y1 >= lb.y0 - TUCKED * size and y0 <= lb.y1 + WRITING * size:
            return False
    return True


ROOM = 3.0                          # an empty place to write after "=" is at least this wide, em
ROOM_BAND = (-0.4, 0.85)            # ... and nothing stands in it from this far below the baseline to this far above, em
SENTENCE_GAP = 2.0                  # words of one line stand closer than this, em
NEXT_LINE = 2.2                     # the next line of a paragraph starts within this depth, em
RELATION_SIGNS = set("=<>\u2264\u2265\u2260")


def empty_room(pm, sign: int) -> bool:
    """"8 + 11 =" and then only blank paper: a place to write the answer, with no line, box or picture drawn there and no
    printed answer further along the row. Rows of a table drawn just above and below the writing do not count."""
    g, b = pm.g(sign), pm.box[sign]
    size = g.size
    if size <= 0:
        return False
    x0, x1 = b.x1 + 0.05 * size, b.x1 + ROOM * size
    y0, y1 = g.origin[1] + ROOM_BAND[0] * size, g.origin[1] + ROOM_BAND[1] * size

    def hits(box) -> bool:
        return box[2] > x0 and box[0] < x1 and box[3] > y0 and box[1] < y1
    page = pm.page
    if any(i != sign and hits((pm.box[i].x0, pm.box[i].y0, pm.box[i].x1, pm.box[i].y1)) for i in pm.atoms):
        return False
    if any(ln.visible and hits(ln.bbox) for ln in page.lines + page.pieces) or any(hits(im.bbox) for im in page.images):
        return False
    for ln in page.drawn:
        if not ln.visible:
            continue
        if any(x0 < x < x1 and lo < y1 and hi > y0 for x, lo, hi in ln.uprights):
            return False
        if not ln.uprights and hits(ln.bbox) and not (ln.bbox[0] <= x0 and ln.bbox[2] >= x1 and ln.bbox[1] <= y0 and ln.bbox[3] >= y1):
            return False                          # a drawn shape partly in the room; one that holds the whole row is a frame
    return not _printed_answer(pm, sign, b.x1, size) and not _sentence_wraps(pm, sign, size)


def _wall(page, edge: float, base: float, size: float) -> float:
    """The x of the nearest drawn upright line after edge that crosses the row: the wall of a table cell. What stands
    beyond it is another cell, not part of this one."""
    lo, hi = base, base + 0.6 * size
    xs = [ln.bbox[0] for ln in page.lines if ln.visible and ln.kind == "vbar" and ln.bbox[0] > edge
          and ln.bbox[1] < lo and ln.bbox[3] > hi]
    xs += [x for ln in page.drawn if ln.visible for x, y0, y1 in ln.uprights if x > edge and y0 < lo and y1 > hi]
    return min(xs, default=float("inf"))


def _sentence_wraps(pm, sign: int, size: float) -> bool:
    """"Check -8 in the equation 2/3(a + 1) + 5 =" at the end of a line of words, with "1/3, we find" on the next line:
    the sentence and its math go on below, so the blank paper after the "=" is only the end of the line."""
    base, edge = pm.g(sign).origin[1], pm.box[sign].x0
    row = sorted((i for i in pm.atoms if i != sign and pm.box[i].x1 <= edge + 0.05 * size
                  and abs(pm.g(i).origin[1] - base) <= 0.3 * size), key=lambda i: -pm.box[i].x0)
    line: list[int] = []
    for i in row:
        if pm.box[i].x1 < edge - SENTENCE_GAP * size:
            break
        line.append(i)
        edge = min(edge, pm.box[i].x0)
    letters = run = 0
    for i in sorted(line, key=lambda i: pm.box[i].x0):
        run = run + 1 if (pm.g(i).ch or "").isalpha() else 0
        letters = max(letters, run)
    if letters < 3:
        return False                              # no word on the line: a list of sums, not a sentence
    lo, hi = base - NEXT_LINE * size, base - 0.25 * size
    return any(pm.box[i].y1 > lo and pm.box[i].y1 < hi and pm.box[i].x1 > edge and pm.box[i].x0 < pm.box[sign].x1
               for i in pm.atoms)


def _printed_answer(pm, sign: int, edge: float, size: float) -> bool:
    """Something is printed further along the row and it is not the next problem: maybe the answer itself, as in
    "8 + 11 =        19" or a fraction in an answer column. The next problem has an "=" or another relation of its own."""
    base = pm.g(sign).origin[1]
    wall = _wall(pm.page, edge, base, size)
    row = sorted((i for i in pm.atoms if i != sign and edge <= pm.box[i].x0 < wall and pm.box[i].y1 > base - 0.6 * size
                  and pm.box[i].y0 < base + 1.0 * size), key=lambda i: pm.box[i].x0)
    cell: list[int] = []
    for i in row:
        if cell and pm.box[i].x0 - max(pm.box[j].x1 for j in cell) >= ROOM * size:
            break
        cell.append(i)
    return bool(cell) and not any(pm.g(i).ch in RELATION_SIGNS for i in cell)


def name_before(pm, sign: int) -> list[int]:
    """The one word right before an "=" when it is the whole left side: the "Minimum" of "Minimum = ____". A word
    with other words before it is part of a sentence, not a name."""
    g = pm.g(sign)
    row = sorted((i for i in pm.atoms if pm.box[i].x1 <= pm.box[sign].x0 + 0.05 * g.size and i not in pm.labels
                  and abs(pm.g(i).origin[1] - g.origin[1]) <= 0.5 * g.size), key=lambda i: -pm.box[i].x0)
    word: list[int] = []
    edge = pm.box[sign].x0
    for i in row:
        b, h = pm.box[i], pm.g(i)
        gap = edge - b.x1
        if h.ch is not None and h.ch.isalpha() and abs(h.origin[1] - g.origin[1]) <= 0.05 * g.size and \
                abs(h.size - g.size) <= 0.05 * g.size and gap <= (0.17 if word else NAME_GAP) * g.size:
            word.append(i)
            edge = b.x0
            continue
        if gap < NAME_ALONE * g.size:
            return []
        break
    return word[::-1] if len(word) >= 3 else []


def answer_seeds(pm) -> list[tuple[set[int], set[int]]]:
    """(marks, lines) of every row with a drawn answer line, grown sideways from the sign beside it."""
    seeds = []
    for k, sign in sorted(pm.answers.items()):
        glyphs, box = pm.grow({sign}, {k}, set()), pm.box[sign]
        first = min(glyphs, key=lambda i: pm.box[i].x0)
        other = [m for m, s in pm.answers.items() if m != k and 0 < box.x0 - pm.bar_box(m).x1 <= BESIDE * pm.g(sign).size]
        if other:                                 # "____ + ____": a blank on both sides of the sign
            seeds.append((glyphs, {k, *other}))
            continue
        if first == sign and box.x0 < pm.bar_box(k).x0:
            name = name_before(pm, sign) if pm.g(sign).ch == "=" else []
            if not name:
                continue                          # nothing on the other side of the sign: not an expression, or a
                                                  # fraction or root, which takes the line in as it grows
            pm.names.append(name)
            glyphs |= set(name)
        if any((pm.g(i).ch or "").isalnum() for i in glyphs):
            seeds.append((glyphs, {k}))
    return seeds


def ends_at_blank(pm, a: tuple[set[int], set[int]], b: tuple[set[int], set[int]]) -> bool:
    """Two groups on one row meet at a drawn answer line and no sign joins them there: the next item starts."""
    def marks(group):
        out = [(pm.bar_box(k), "_") for k in group[1] if k in pm.answers] + [(pm.box[i], pm.g(i).ch) for i in group[0]]
        return sorted(out, key=lambda m: m[0].x0)
    left, right = sorted((marks(a), marks(b)), key=lambda m: m[0][0].x0)
    last, first = left[-1][1], right[0][1]
    return "_" in (last, first) and last not in SIGNS_BESIDE and first not in SIGNS_BESIDE


def blank_line(k: int) -> dict:
    return {"t": "text", "v": BLANK, "g": [], "line": k}


def is_blank_line(node: dict) -> bool:
    return node["t"] == "text" and node["v"] == BLANK and "line" in node


def blank_lines(node: dict) -> list[int]:
    """The drawn answer lines a tree uses."""
    from .tree import children
    own = [node["line"]] if is_blank_line(node) else []
    return own + [k for c in children(node) for k in blank_lines(c)]
