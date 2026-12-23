"""Find drawn tables, graphs and pictures on a page that nothing reads aloud, so the app can warn the teacher.

A page gets a warning when it holds a drawing (a coordinate plane, a shape, a number line, a table of values, a
fraction model, a picture with labels) that no reading covers. Left out on purpose, to keep false alarms few: page
rules and frames, a single box around text, tables of plain words, answer-bubble grids, and logos or pictures with no
text in them. Pure Python, like the rest of the engine.
"""
from __future__ import annotations

from collections import Counter
from typing import NamedTuple

from .glyphs import PageContent

GAP = 6.0              # points: drawn marks closer than this belong to one drawing
MIN_W = 72.0           # a drawing is at least one inch wide
MIN_H = 8.0            # and this tall (a number line is short)
TABLE_H = 30.0         # a table is at least this tall
TEXT_H = 12.0          # a drawing shorter than this is one line of type tall (maybe words drawn as outlines)
LONG_LINE = 0.6        # a short drawing needs one line this share of its width (the axis of a number line)
FULL_PAGE = 0.5        # a picture covering this share of the page is a cover or a scan, not a figure
MIN_SIDE = 20.0        # a lone drawn path this big both ways is a shape worth a warning
MIN_MARKS = 4          # a drawing made only of small marks needs this many
EDGE = 3.0             # a table line further than this inside the drawing's edge splits it into cells
WIDE_RULE = 0.6        # a line longer than this share of the page width (or height) is a page rule
FRAME_W, FRAME_H = 0.5, 0.3   # a rectangle at least this share of the page is a frame around a question
RECT_POINTS = 6        # a big path with at most this many points and only two x and two y values is a rectangle
RULED_SLACK = 0.1      # a table may have this share of marks that bend (a tick, a corner mark)
RULED_SHARE = 0.9      # share of a path's moves that must be straight across or down for it to be table rules
WORDY = 0.75           # a table whose text is mostly words of 4+ letters
FEW_DIGITS = 0.15      # and has few digits is a table of plain words
WORD_LEN = 4
GRID_REPEAT, GRID_SPREAD = 3, 3.0   # answer grids repeat each digit at least this often, evenly


class Mark(NamedTuple):
    bbox: tuple
    kind: str
    pen: float           # stroke width, 0 when only filled
    straight: bool       # moves only straight across and straight down, like the rules of a table
    points: tuple


def unread_drawings(page: PageContent, readings=()) -> list[dict]:
    """[{"bbox": [x0, y0, x1, y1], "kind": "table" | "diagram" | "picture", "marks": n}] for one page."""
    covered = [r["bbox"] for r in readings]
    items = [m for m in _marks(page) if not any(_inside(m.bbox, b) for b in covered)]
    glyphs = [g for g in page.glyphs if g.visible and g.ch and not g.ch.isspace()]
    out = []
    for group in _clusters(items):
        box = _union([items[k].bbox for k in group])
        if box[2] - box[0] < MIN_W or box[3] - box[1] < MIN_H:
            continue
        marks = [items[k] for k in group]
        inside = [g for g in glyphs if _inside(g.bbox, box)]
        kind = _kind(marks, box, inside)
        if kind:
            out.append({"bbox": [round(v, 1) for v in box], "kind": kind, "marks": len(marks)})
    return out


def _marks(page: PageContent) -> list[Mark]:
    """Every visible drawn mark that could be part of a drawing."""
    x0, y0, x1, y1 = page.mediabox
    pw, ph = x1 - x0, y1 - y0
    out = []
    for ln in page.lines + page.drawn:
        if not ln.visible:
            continue
        w, h = ln.bbox[2] - ln.bbox[0], ln.bbox[3] - ln.bbox[1]
        if (ln.kind == "hbar" and w > WIDE_RULE * pw) or (ln.kind == "vbar" and h > WIDE_RULE * ph):
            continue
        kind = ln.kind
        if kind == "big" and _is_rectangle(ln.points):
            if w > FRAME_W * pw and h > FRAME_H * ph:
                continue
            kind = "box"
        straight = kind in ("hbar", "vbar", "box") or _is_ruled(ln.points)
        out.append(Mark(ln.bbox, kind, ln.thickness, straight, ln.points))
    for im in page.images:
        b = im.bbox
        if (b[2] - b[0]) * (b[3] - b[1]) < FULL_PAGE * pw * ph:
            out.append(Mark(b, "image", 0.0, False, ()))
    return out


def _kind(marks, box, inside) -> str | None:
    kinds = Counter(m.kind for m in marks)
    if not inside and _decoration(kinds, marks):
        return None
    if _answer_grid(inside):
        return None
    if kinds["image"]:
        return "picture" if inside else None
    bent = sum(1 for m in marks if not m.straight)
    if bent <= RULED_SLACK * len(marks):
        if box[3] - box[1] < TABLE_H and _number_line(marks, box):
            return "diagram"
        if box[3] - box[1] < TABLE_H or _wordy(inside) or not _has_inner_line(marks, box):
            return None
        return "table"
    if box[3] - box[1] < TEXT_H and not any(m.kind in ("hbar", "big", "bar", "path") and
                                             m.bbox[2] - m.bbox[0] >= LONG_LINE * (box[2] - box[0]) for m in marks):
        return None                       # short and with no long line: words drawn as outlines, not a number line
    if len(marks) < MIN_MARKS and not any(m.kind == "big" or (m.kind == "path" and _side(m) >= MIN_SIDE)
                                          for m in marks):
        return None
    return "diagram"


def _decoration(kinds, marks) -> bool:
    """A logo, a seal, a filled swoosh or letters drawn as outlines: shown on a page with no text inside it."""
    lines = [m for m in marks if m.kind in ("hbar", "vbar", "bar", "path") or
             (m.kind in ("big", "box") and (m.pen > 0 or len(m.points) >= 2 * RECT_POINTS and m.straight))]
    if not lines:
        return True
    return set(kinds) <= {"shape", "path"} and kinds["shape"] > kinds["path"]


def _side(m) -> float:
    return min(m.bbox[2] - m.bbox[0], m.bbox[3] - m.bbox[1])


def _has_inner_line(marks, box) -> bool:
    """True when some rule splits the drawing into cells; a lone box around text has none."""
    def inside_x(x):
        return box[0] + EDGE < x < box[2] - EDGE

    def inside_y(y):
        return box[1] + EDGE < y < box[3] - EDGE
    for m in marks:
        if not m.straight:
            continue
        b = m.bbox
        if b[3] - b[1] <= EDGE:
            if inside_y((b[1] + b[3]) / 2):
                return True
        elif b[2] - b[0] <= EDGE:
            if inside_x((b[0] + b[2]) / 2):
                return True
        elif inside_x(b[0]) or inside_x(b[2]) or inside_y(b[1]) or inside_y(b[3]):
            return True               # a cell that does not fill the drawing sits beside or inside another
        elif any(inside_x(x) and inside_y(y) for x, y in m.points):
            return True               # rules drawn as one path cross inside the drawing
    return False


def _number_line(marks, box) -> bool:
    """A long straight line with tick marks crossing it, drawn with no arrow heads."""
    for axis in marks:
        b = axis.bbox
        if b[3] - b[1] > EDGE or b[2] - b[0] < LONG_LINE * (box[2] - box[0]):
            continue
        y = (b[1] + b[3]) / 2
        ticks = [m for m in marks if m.bbox[2] - m.bbox[0] <= EDGE and m.bbox[1] < y < m.bbox[3]
                 and b[0] - EDGE <= m.bbox[0] <= b[2] + EDGE]
        if len(ticks) >= MIN_MARKS:
            return True
    return False


def _answer_grid(inside) -> bool:
    """A grid of answer bubbles: every digit 0-9 printed again and again, about the same number of times."""
    counts = Counter(g.ch for g in inside if g.ch.isdigit())
    if len(counts) < 10:
        return False
    low, high = min(counts.values()), max(counts.values())
    return low >= GRID_REPEAT and high <= GRID_SPREAD * low


def _wordy(inside) -> bool:
    letters = [g for g in inside if g.ch.isalpha()]
    if not letters:
        return False
    in_words, run = 0, 0
    for g in inside + [None]:
        if g is not None and g.ch.isalpha():
            run += 1
            continue
        if run >= WORD_LEN:
            in_words += run
        run = 0
    digits = sum(1 for g in inside if g.ch.isdigit())
    return in_words > WORDY * len(inside) and digits < FEW_DIGITS * len(inside)


def _is_ruled(points) -> bool:
    """Only straight across and straight down moves: the lines of a table or a grid."""
    if len(points) < 2:
        return False
    straight = sum(1 for a, b in zip(points, points[1:]) if abs(a[0] - b[0]) < 0.5 or abs(a[1] - b[1]) < 0.5)
    return straight >= RULED_SHARE * (len(points) - 1)


def _is_rectangle(points) -> bool:
    if not points or len(points) > RECT_POINTS:
        return False
    return len({round(p[0], 1) for p in points}) <= 2 and len({round(p[1], 1) for p in points}) <= 2


def _inside(a, b, slack: float = 1.0) -> bool:
    return a[0] >= b[0] - slack and a[1] >= b[1] - slack and a[2] <= b[2] + slack and a[3] <= b[3] + slack


def _near(a, b) -> bool:
    return a[0] - GAP <= b[2] and b[0] - GAP <= a[2] and a[1] - GAP <= b[3] and b[1] - GAP <= a[3]


def _union(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _clusters(items) -> list[list[int]]:
    parent = list(range(len(items)))

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    order = sorted(range(len(items)), key=lambda k: items[k].bbox[0])
    for n, a in enumerate(order):
        ax1 = items[a].bbox[2]
        for b in order[n + 1:]:
            if items[b].bbox[0] - GAP > ax1:
                break
            if _near(items[a].bbox, items[b].bbox):
                parent[find(b)] = find(a)
    groups: dict[int, list[int]] = {}
    for k in range(len(items)):
        groups.setdefault(find(k), []).append(k)
    return list(groups.values())
