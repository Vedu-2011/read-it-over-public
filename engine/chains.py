"""Working shown over several printed lines, each new line starting with "=":

        3(5n)               x = 3/4 of 100
      = (3 x 5)n              = 75
      = 15n

One line alone ("= 15n") is only half a sentence, so the lines are put together and read as one: "three times open
parenthesis five n ... equals ...". The equals sign must sit right under an equals sign of the line above, or, when
the line above has none, that line must start right above the first mark after the equals sign. The checker
(engine/check.py) tests the same things again on the finished tree."""
from __future__ import annotations

UNDER = 0.25        # the equals signs (or line starts) sit this close to one above the other, em
CLEAR_LEFT = 3.0    # nothing printed this far to the left of the first equals sign of a line, em
CLEAR_RIGHT = 1.5   # nor this far to the right of the line above, em
LINES_APART = 1.6   # empty space between two lines of one working, em
ROW_ABOVE = (0.8, 2.6)   # the line above has its baseline this far up, em
OPENERS = "(["


def short_lines(pm) -> list[set[int]]:
    """Lines of a working that are too short for the finder: "53m" with "= m x 53" under it, and "= 15n" under
    another "=". Alone they could be anything, but the lines above and below say they are math."""
    out = []
    for i in pm.atoms:
        if pm.g(i).ch != "=" or not _starts_row(pm, i):
            continue
        after = _next_on_row(pm, i)
        if after is None:
            continue
        g, x0 = pm.g(i), pm.box[after].x0
        lo, hi = ROW_ABOVE
        if any(pm.g(j).ch == "=" and lo * g.size <= pm.g(j).origin[1] - g.origin[1] <= hi * g.size
               and abs(pm.box[j].x0 - pm.box[i].x0) <= UNDER * g.size for j in pm.atoms):
            run = _row_run(pm, i)[1:]
            while run and pm.g(run[-1]).ch in (".", ",", ";"):
                run.pop()
            if run and run[0] == after and all(_plain(pm, j) for j in run):
                out.append({i, *run})
            continue
        above = [j for j in pm.atoms if lo * g.size <= pm.g(j).origin[1] - g.origin[1] <= hi * g.size
                 and abs(pm.box[j].x0 - x0) <= UNDER * g.size]
        if not above:
            continue
        start = min(above, key=lambda j: pm.g(j).origin[1])
        run = _row_run(pm, start)
        text = [pm.g(j).ch or "" for j in run]
        if run[0] != start or "=" in text or len(run) < 2 or not (text[0].isalnum() or text[0] in OPENERS):
            continue
        if all(_plain(pm, j) for j in run):
            out.append(set(run))
    return out


def _plain(pm, j: int) -> bool:
    ch = pm.g(j).ch or ""
    return ch.isdigit() or ch.isalpha() and not pm.is_word_letter(j) or ch != "" and ch in "+-\u2212\u2013\u00d7\u00f7\u00b7\u22c5()[]_\u25a1" \
        or j in pm.dots


def _row_run(pm, i: int) -> list[int]:
    """The marks printed on the same line as mark i with no wide gap, left to right."""
    g = pm.g(i)
    row = sorted((j for j in pm.atoms if abs(pm.box[j].cy - pm.box[i].cy) <= 0.6 * g.size), key=lambda j: pm.box[j].x0)
    at = row.index(i)
    lo = hi = at
    while lo > 0 and pm.box[row[lo]].x0 - pm.box[row[lo - 1]].x1 <= CLEAR_RIGHT * g.size:
        lo -= 1
    while hi + 1 < len(row) and pm.box[row[hi + 1]].x0 - pm.box[row[hi]].x1 <= CLEAR_RIGHT * g.size:
        hi += 1
    return row[lo:hi + 1]


def _starts_row(pm, i: int) -> bool:
    """Nothing is printed or drawn to the left of the equals sign i."""
    b, size = pm.box[i], pm.g(i).size
    near = [pm.box[j] for j in pm.atoms if j != i] + [pm.bar_box(k) for k in pm.bars]
    return not any(b.x0 - CLEAR_LEFT * size <= o.x1 and o.x0 < b.x0 and o.y0 <= b.y1 and o.y1 >= b.y0 for o in near)


def _next_on_row(pm, i: int) -> int | None:
    b, size = pm.box[i], pm.g(i).size
    row = [j for j in pm.atoms if j != i and pm.box[j].x0 >= b.x1 - 0.1 * size and pm.box[j].x0 - b.x1 <= size
           and abs(pm.g(j).origin[1] - pm.g(i).origin[1]) <= 0.1 * size]
    return min(row, key=lambda j: pm.box[j].x0, default=None)


def chain_up(pm, groups: list, span) -> list[list]:
    """Put groups (glyphs, bars, roots, kinds) that are lines of one working together. span(glyphs, bars) is the box
    of a group. Every group comes back in exactly one list, top line first."""
    plain = groups
    groups = _with_equals(pm, groups)
    boxes = [span(g[0], g[1]) for g in groups]
    above: dict[int, int] = {}
    for b, (gl, _ln, _rt, _k) in enumerate(groups):
        first = min(gl, key=lambda i: pm.box[i].x0)
        if pm.g(first).ch != "=" or not _starts_row(pm, first):
            continue
        fits = [a for a in range(len(groups)) if a != b and a not in above.values() and _follows(pm, groups, boxes, a, b, first)]
        if fits:
            above[b] = min(fits, key=lambda a: boxes[a].y0)
    below = {a: b for b, a in above.items()}
    out = []
    for k in range(len(groups)):
        if k in above:
            continue
        chain = [plain[k]]                      # a line that follows nothing keeps the marks the finder gave it
        while k in below:
            k = below[k]
            chain.append(groups[k])
        out.append(chain)
    return out


def _with_equals(pm, groups: list) -> list:
    """The finder leaves out an equals sign at the start of a line. Give it back to the group right after it."""
    taken = set().union(*(g[0] for g in groups)) if groups else set()
    firsts = {min(g[0], key=lambda i: pm.box[i].x0): k for k, g in enumerate(groups)}
    out = list(groups)
    for i in pm.atoms:
        if pm.g(i).ch == "=" and i not in taken and _starts_row(pm, i):
            k = firsts.get(_next_on_row(pm, i))
            if k is not None:
                gl, ln, rt, kinds = groups[k]
                out[k] = (gl | {i}, ln, rt, kinds)
    return out


def _follows(pm, groups, boxes, a: int, b: int, equals: int) -> bool:
    up, low, e = boxes[a], boxes[b], pm.box[equals]
    size = pm.g(equals).size
    if not -0.15 * size <= up.y0 - low.y1 <= LINES_APART * size:
        return False
    signs = [pm.box[i] for i in groups[a][0] if pm.g(i).ch == "="]
    if signs:
        if not any(abs(s.x0 - e.x0) <= UNDER * size for s in signs):
            return False
    else:
        after = _next_on_row(pm, equals)
        if after is None or abs(pm.box[after].x0 - up.x0) > UNDER * size:
            return False
    own = groups[a][0] | groups[b][0]
    for j in pm.atoms:
        o = pm.box[j]
        if j in own or j in pm.labels:
            continue
        if low.y1 <= o.cy <= up.y0 and o.x1 >= min(up.x0, low.x0) and o.x0 <= max(up.x1, low.x1):
            return False                        # something is printed between the two lines
        if up.y0 <= o.cy <= up.y1 and 0 <= o.x0 - up.x1 <= CLEAR_RIGHT * size and (pm.g(j).ch or "x") not in ".,;":
            return False                        # the line above goes on
    return True
