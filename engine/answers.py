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
