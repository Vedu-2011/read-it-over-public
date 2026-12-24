"""Self-checks for every expression. If any check fails the reading is "cant_tell" with the reason.

1. Every glyph used exactly once: each visible mark inside the expression's box is in the tree once, no glyph twice,
   and every fraction bar in the box belongs to a fraction.
2. Layout: each node's placement is derived again from its parent's rule (numerator above its bar, power raised
   and smaller, row items left to right on one line, ...) and compared with where the glyphs really are, within
   the tolerances below (in font sizes, "em").
3. Speech read-back: the speech is parsed back into a tree, which must equal the tree it came from.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field, replace

from .answers import BESIDE, FOOT, SHORTEST, WRITING, blank_lines, is_blank_line
from .doubts import doubts, own_line_above
from .glyphs import PageContent
from .rules import FUNCTION_NAMES, MIXED_LOW, ORDINALS, POWER_HIGH, RADICAL, SUP_RAISE, SUP_RATIO, WHOLE_WORDS, Box, vbox
from .units import KNOWN
from .speech import UNIT_WORDS, SpeechError, _parenthesised, parse_speech, to_speech
from .tree import LEAF_TYPES, canonical, children, glyph_ids, printed_lines

TOL_V = 0.35       # vertical tolerance, em
TOL_ROW = 0.15      # a number, letter or sign on a line may sit this far off its baseline, em
SMALL = 0.85        # a number or letter smaller than this next to its line's size is not an ordinary part of the line
TOL_H = 0.5        # horizontal tolerance, em
TOL_OVERLAP = 0.15  # row items may overlap this much sideways (kerning), em
EDGE_GAP = 0.12     # an outside number, letter or sign closer than this to the region touches it, em
HIGH_BAR = 0.6      # some fonts (Georgia, Verdana) put that line up to this far above the marks, em
BAR_ENDS = 0.15     # ... and there it must start and end with a mark, give or take this much, em
OVER_GAP = 0.3      # a line or odd mark this close above the region changes what it means ("3.3" repeating), em
# Where the ink of a small mark sits above its own baseline, in em (fonts agree closely). The reader's box for a
# glyph runs from baseline to cap height, so without this a dot or dash lifted over a digit seems to overlap it.
MARK_INK = {".": (0.0, 0.12), "\u00b7": (0.2, 0.35), "\u02d9": (0.55, 0.7), "-": (0.2, 0.33),
            "\u2010": (0.2, 0.33), "\u2013": (0.2, 0.3), "\u2212": (0.2, 0.3), "_": (-0.2, -0.08)}
REACH = 0.65        # how far to look for the next mark on the row, em
JOINERS = set("\u00d7\u00f7=<>\u2264\u2265\u2260\u2248\u00b7\u22c5*/^")      # nothing starts or ends with one of these
MINUS_SIGNS = set("-\u2212\u2013")
DIGITS_AND_SIGNS = set("0123456789($.") | MINUS_SIGNS
RELATIONS = set("=<>\u2264\u2265\u2260\u2248")
CARRY_ON = JOINERS | set("+-\u2212\u00b1~|%\u00b0\u221a\u2220!\u2032'$\u00a2")   # next to the region, the expression goes on
EDGE_SIGNS = set("+-\u2212\u2013\u2014\u00d7\u00f7=<>\u2264\u2265\u221a()")
HALF_GAP = 0.45     # the top and bottom of a fraction stand at most this far from its bar, em
MINUS_LONG = 1.5    # a drawn dash no longer than this at the height of a minus sign may be one, em
INSIDE_MARGIN = 0.5  # a mark counts as inside the expression box if its centre is this far inside, points


@dataclass
class CheckResult:
    status: str                       # "ok" | "cant_tell"
    why: str | None
    problems: list[str] = field(default_factory=list)
    speech: str | None = None


def check(page: PageContent, glyph_list: list[int], line_list: list[int], tree: dict, bbox: Box,
          fraction_style: str = "teacher") -> CheckResult:
    problems: list[tuple[str, str]] = []
    problems += _check_symbols(page, glyph_list, tree)
    problems += _check_glyph_use(page, glyph_list, line_list, tree, bbox)
    rules = _typed_root_rules(tree)          # a root's top line typed as dashes is not a minus sign
    bars = set(line_list) | _root_bars(page, tree)
    problems += _check_shapes(page, bars, bbox)
    printed = printed_lines(tree)            # one, unless "=" lines were put together under each other
    layout = Layout(page)
    for k, part in enumerate(printed):
        own = [i for i in glyph_list if i in set(glyph_ids(part))] if len(printed) > 1 else glyph_list
        box = layout.box(part) if len(printed) > 1 else bbox
        problems += _check_whole(page, [i for i in own if i not in rules], box, follows=k > 0, blanks=blank_lines(part))
        problems += _check_edges(page, own, bars, box, set(glyph_list), blanks=blank_lines(part))
    if not any(kind == "glyph_unused" for kind, _ in problems):
        problems += [("layout_mismatch", msg) for msg in layout.problems(tree)]
    speech = None
    try:
        speech = to_speech(tree, fraction_style)
        if canonical(parse_speech(speech)) != canonical(tree):
            problems.append(("low_confidence", f"the words {speech!r} read back as a different expression"))
    except SpeechError as err:
        problems.append(("unknown_symbol", f"cannot say it in words: {err}"))
    problems += _check_signs(page, tree)
    problems += _check_dots_over(page, glyph_list) + _check_unit_rates(page, tree) + _check_codes(page, tree)
    problems += [("low_confidence", msg) for msg in _check_after_roots(tree)]
    problems += [("low_confidence", msg) for msg in _check_points(tree)]
    problems += [("low_confidence", msg) for msg in doubts(page, tree)]
    if speech and re.search(r"\b(s i n|c o s|t a n|l o g)\b", speech):
        problems.append(("low_confidence", "a function name was split into letters"))
    if not problems:
        return CheckResult("ok", None, [], speech)
    order = ["unknown_symbol", "glyph_unused", "layout_mismatch", "low_confidence"]
    why = min((kind for kind, _ in problems), key=order.index)
    return CheckResult("cant_tell", why, [f"{kind}: {msg}" for kind, msg in problems], speech)


# ------------------------------------------------------------------ 0. symbols

def _check_symbols(page: PageContent, glyph_list: list[int], tree: dict) -> list[tuple[str, str]]:
    out = []
    for i in glyph_list:
        if page.glyphs[i].ch is None:
            out.append(("unknown_symbol", f"glyph {i} has no character in the font (font {page.glyphs[i].font})"))
    for node in _walk(tree):
        if node["t"] in LEAF_TYPES and "\ufffd" in node.get("v", ""):
            out.append(("unknown_symbol", "the tree holds a symbol with no character"))
            break
    return out


# ------------------------------------------------------------------ 1. every glyph once

def _check_glyph_use(page: PageContent, glyph_list: list[int], line_list: list[int], tree: dict,
                     bbox: Box) -> list[tuple[str, str]]:
    out = []
    used = glyph_ids(tree)
    seen: set[int] = set()
    for i in used:
        if i in seen:
            out.append(("glyph_unused", f"glyph {i} is used twice"))
        seen.add(i)
    for i in sorted(set(glyph_list) - seen):
        out.append(("glyph_unused", f"glyph {i} ({page.glyphs[i].ch!r}) is in the region but not in the tree"))
    for i in sorted(seen - set(glyph_list)):
        out.append(("glyph_unused", f"glyph {i} is in the tree but not in the region"))
    inner = Box(bbox.x0 + INSIDE_MARGIN, bbox.y0 + INSIDE_MARGIN, bbox.x1 - INSIDE_MARGIN, bbox.y1 - INSIDE_MARGIN)
    ends = [Layout(page).box(p) for p in printed_lines(tree)] if tree.get("lines") else []
    for g in page.marks_near(inner.y0, inner.y1):
        if g.i in seen:
            continue
        b = vbox(g)
        if g.ch in (".", ",", ";") and any(-0.5 <= b.x0 - e.x1 <= 0.3 * g.size and abs(g.origin[1] - e.y0) <= 0.1 * g.size for e in ends):
            continue                            # the full stop after a short last line, under a longer line
        if inner.x0 <= b.cx <= inner.x1 and inner.y0 <= b.cy <= inner.y1:
            out.append(("glyph_unused", f"glyph {g.i} ({g.ch!r}) sits inside the expression but is not in the tree"))
    bars = [n["line"] for n in _walk(tree) if n["t"] == "frac" and "line" in n] + blank_lines(tree)
    for k in set(bars):
        if bars.count(k) > 1:
            out.append(("glyph_unused", f"bar {k} is used by two fractions"))
    for k in sorted(set(line_list) - set(bars) - _root_bars(page, tree)):
        out.append(("glyph_unused", f"bar {k} is in the region but no fraction uses it"))
    for k, ln in enumerate(page.lines):
        if k in bars or k in line_list or not ln.visible or ln.kind != "hbar":
            continue
        lb = Box(*ln.bbox)
        if inner.x0 <= lb.cx <= inner.x1 and inner.y0 <= lb.cy <= inner.y1:
            out.append(("glyph_unused", f"bar {k} sits inside the expression but is not in the tree"))
    return out


def _check_edges(page: PageContent, glyph_list: list[int], used_lines: set[int],
                 bbox: Box, region: set[int] = frozenset(), blanks: list[int] = ()) -> list[tuple[str, str]]:
    """A number, letter or sign touching the region from outside means part of the expression was left behind:
    "2(3x + 1)" must not be read when the page says "-2(3x + 1)"."""
    inside, out = set(glyph_list) | page.labels | region, []
    size = max((page.glyphs[i].size for i in glyph_list), default=12.0)
    first = min(glyph_list, key=lambda i: vbox(page.glyphs[i]).x0, default=0)
    for g in page.marks_near(bbox.y0 - 0.5 * size, bbox.y1 + 0.5 * size):
        if g.i in inside:
            continue
        b = vbox(g)
        low = g.origin[1] + MARK_INK[g.ch][0] * g.size if g.ch in MARK_INK and not g.tight else b.y0
        if b.x0 >= bbox.x0 - 1 and b.x1 <= bbox.x1 + 1 and -0.1 * size <= low - bbox.y1 <= OVER_GAP * size and \
                (g.ch is None or g.ch in MARK_INK or not g.ch.isalnum() and g.ch not in ",;:?!'\"()"):
            out.append(("glyph_unused", f"glyph {g.i} ({g.ch!r}) sits right over the expression, like a repeating bar"))
            continue
        if not g.ch or not (g.ch.isalnum() or g.ch in EDGE_SIGNS):
            continue
        if g.ch.isupper() and glyph_list and b.cx < bbox.x0 and _is_a_point(page, glyph_list):
            continue                       # the name of a point: the A in A(-4, 8) is read before it
        if g.ch.isalpha() and any(page.lines[k].bbox[2] >= bbox.x1 - 0.01 and b.x0 >= bbox.x1 - 0.5 for k in blanks) \
                and len(_word_from(page, g, +1)) >= 3:
            continue                       # the next item's name right after an answer line: "____ Median ="
        if g.ch == ")" and b.x0 >= bbox.x1 - 0.5 and glyph_list and _closes_a_sentence(page, g, first):
            continue                       # "(For example: 3 + 4 = 7)"
        side = max(b.x0 - bbox.x1, bbox.x0 - b.x1)
        stacked = max(b.y0 - bbox.y1, bbox.y0 - b.y1)
        if g.ch.isdigit() and b.x0 >= bbox.x0 - 1 and b.x1 <= bbox.x1 + 1 and 0 <= b.y0 - bbox.y1 <= 0.45 * size \
                and not own_line_above(page, g, bbox, size):
            out.append(("glyph_unused", f"glyph {g.i} ({g.ch!r}) sits right on top, like a column of numbers"))
        elif bbox.y0 <= b.cy <= bbox.y1 and side <= EDGE_GAP * size or \
                b.x0 >= bbox.x0 - 1 and b.x1 <= bbox.x1 + 1 and -0.1 * size <= stacked <= EDGE_GAP * g.size:
            out.append(("glyph_unused", f"glyph {g.i} ({g.ch!r}) touches the expression but is not part of it"))
    bars = [(f"line {k}", ln) for k, ln in enumerate(page.lines) if k not in used_lines] + \
        [(f"part {k} of a bigger drawing", ln) for k, ln in enumerate(page.pieces)]
    for name, ln in bars:
        x0, y0, x1, _ = ln.bbox
        if ln.visible and ln.kind == "hbar" and x0 >= bbox.x0 - 1 and x1 <= bbox.x1 + 1 \
                and 0 <= y0 - bbox.y1 + 0.1 * size <= OVER_GAP * size:
            out.append(("glyph_unused", f"{name} sits right over the expression, like a repeating bar"))
        elif ln.visible and ln.kind == "hbar" and 0 < y0 - bbox.y1 <= HIGH_BAR * size and _over_marks(page, glyph_list, ln, size):
            out.append(("glyph_unused", f"{name} runs over some of the marks from end to end, like a repeating bar"))
        elif ln.visible and ln.kind == "hbar" and x1 - x0 <= MINUS_LONG * size \
                and bbox.y0 + 0.1 * size <= (y0 + ln.bbox[3]) / 2 <= bbox.y0 + 0.7 * size \
                and max(x0 - bbox.x1, bbox.x0 - x1) <= REACH * size:
            out.append(("glyph_unused", f"{name} is a short dash drawn beside the expression, like a minus sign"))
    for k, ln in enumerate(page.lines):
        if k not in used_lines and _half_a_fraction(page, ln, inside, bbox, size):
            out.append(("glyph_unused", f"line {k} has the expression on one side and something close on the other, like a fraction"))
        if k not in used_lines and k not in blanks and _open_blank_beside(page, ln, glyph_list, bbox, size):
            out.append(("glyph_unused", f"line {k} beside the expression looks like an answer line that belongs to it"))
    return out


def _is_a_point(page: PageContent, glyph_list: list[int]) -> bool:
    """(6, 8) and nothing more: the letter before it is the name of the point. In F(x) = 5 and C(5, 2) + 1 it is part of the math."""
    chs = [page.glyphs[i].ch for i in sorted(glyph_list, key=lambda i: vbox(page.glyphs[i]).x0) if (page.glyphs[i].ch or "").strip()]
    return len(chs) > 2 and chs[0] == "(" and chs[-1] == ")" and chs.count("(") == 1 and "," in chs


def _over_marks(page: PageContent, glyph_list: list[int], ln, size: float) -> bool:
    """The line starts where one mark starts and ends where one ends, and no other writing stands on it (an underlined word above)."""
    x0, y0, x1, y1 = ln.bbox
    boxes = [vbox(page.glyphs[i]) for i in glyph_list if (page.glyphs[i].ch or "").strip()]
    if not any(abs(b.x0 - x0) <= BAR_ENDS * size for b in boxes) or not any(abs(b.x1 - x1) <= BAR_ENDS * size for b in boxes):
        return False
    inside = set(glyph_list)
    return not any(g.i not in inside and (g.ch or "").strip() and min(b.x1, x1) - max(b.x0, x0) > 0.1 * size and -0.1 * size <= b.y0 - y1 <= 0.35 * size
                   for g in page.marks_near(y0 - 0.2 * size, y1 + 1.2 * size) for b in (vbox(g),))


def _half_a_fraction(page: PageContent, ln, inside: set[int], bbox: Box, size: float) -> bool:
    """A line right under (or over) the expression with a mark tucked close on its other side, inside the line's
    ends, is a fraction bar, so the expression is only half of it. An underlined answer has the next line of text
    further down, or longer than the underline."""
    if not (ln.visible and ln.kind == "hbar"):
        return False
    x0, y0, x1, y1 = ln.bbox
    if x0 > bbox.x0 + 0.3 * size or x1 < bbox.x1 - 0.3 * size:
        return False
    under = -0.1 * size <= bbox.y0 - y1 <= HALF_GAP * size
    if not under and not -0.1 * size <= y0 - bbox.y1 <= HALF_GAP * size:
        return False
    near = []
    for g in page.marks_near(y0 - HALF_GAP * size, y1 + HALF_GAP * size):
        if g.i in inside:
            continue
        b = vbox(g)
        gap = y0 - b.y1 if under else b.y0 - y1
        if -0.1 * size <= gap <= HALF_GAP * size and b.x1 > x0 - REACH * size and b.x0 < x1 + REACH * size:
            near.append(b)
    return bool(near) and min(b.x0 for b in near) >= x0 - 0.2 * size and max(b.x1 for b in near) <= x1 + 0.2 * size


def _open_blank_beside(page: PageContent, ln, glyph_list: list[int], bbox: Box, size: float) -> bool:
    """An empty line at the foot of the row right before or after the expression: "x = 9" in "6 + ____x = 9" and
    "3 + 4 = $" in "3 + 4 = $____" are only half of what the page says. A name such as "Median" starts a new item."""
    if not (ln.visible and ln.kind == "hbar") or not glyph_list:
        return False
    x0, y0, x1, y1 = ln.bbox
    before, after = bbox.x0 - x1, x0 - bbox.x1
    if x1 - x0 < SHORTEST * size or not -0.1 * size <= max(before, after) <= BESIDE * size:
        return False
    end = (min if before > after else max)((page.glyphs[i] for i in glyph_list), key=lambda g: vbox(g).x0)
    if not FOOT[0] * size <= (y0 + y1) / 2 - end.origin[1] <= FOOT[1] * size:
        return False
    if before > after and end.ch and end.ch.isalpha() and (len(_word_from(page, end, +1)) >= 3 or _names_the_next(page, end)):
        return _mark_before(page, ln, end) != "="        # "Minimum = ____ Median = ____": the item before is done
    return not any(min(b.x1, x1) - max(b.x0, x0) > 0.05 * size and b.y1 > y0 - 0.1 * size and b.y0 < y1 + WRITING * size
                   for g in page.marks_near(y0 - 0.1 * size, y1 + WRITING * size) for b in (vbox(g),))


def _place(page: PageContent, g) -> int:
    """Where glyph g stands in the page's list: its own number, except for a stand-in mark."""
    return g.i if 0 <= g.i < len(page.glyphs) and page.glyphs[g.i] is g else page.glyphs.index(g)


def _closes_a_sentence(page: PageContent, close, first: int) -> bool:
    """The bracket was opened before a word ("(For example: 23 + 34 = 57)") and nothing it could be multiplied by or
    raised to follows, so it belongs to the sentence, not to the sum."""
    k, depth = _place(page, close), 0
    if not first < k:
        return False
    at = None
    for q in range(k - 1, max(-1, k - 400), -1):
        ch = page.glyphs[q].ch
        depth += (ch == ")") - (ch == "(")
        if depth < 0:
            at = q
            break
    if at is None or at >= first or not page.glyphs[at].visible:
        return False
    opened = page.glyphs[at]
    if any((h.ch or "").isalnum() and abs(h.origin[1] - opened.origin[1]) <= 0.3 * opened.size and
           -0.2 * opened.size <= vbox(opened).x0 - vbox(h).x1 <= 0.12 * opened.size for h in page.glyphs[max(0, at - 3):at]):
        return False                       # "2(each 3 + 4)"
    word = _word_from(page, page.glyphs[at + 1], +1) if (page.glyphs[at + 1].ch or "").isalpha() else ""
    if len(word) < 3 or word.lower() in KNOWN or word.lower() in FUNCTION_NAMES or at + 1 + len(word) >= first:
        return False
    edge = vbox(close)
    for h in page.marks_near(edge.y0, edge.y1):
        b = vbox(h)
        if h.i == close.i or b.cx <= edge.cx:
            continue
        if b.x0 - edge.x1 <= 1.5 * close.size and b.y1 >= edge.y0 and b.y0 <= edge.y1 and \
                not (h.ch in ".,;" and b.x0 - edge.x1 <= 0.2 * close.size):
            return False                   # anything else beside it could carry the sum on
    return True


def _row_neighbours(page: PageContent, inside: set[int], bbox: Box, size: float) -> tuple[list, list]:
    """Visible marks on the region's row within reach, nearest first: (left side, right side)."""
    left, right = [], []
    mid = (bbox.y0 + bbox.y1) / 2
    for g in page.marks_near(bbox.y0, bbox.y1):
        if g.i in inside:
            continue
        b = vbox(g)
        if min(b.y1, bbox.y1) - max(b.y0, bbox.y0) < 0.1 * size and not b.y0 <= mid <= b.y1:
            continue
        if -0.2 * size <= bbox.x0 - b.x1 <= REACH * size:
            left.append((bbox.x0 - b.x1, g))
        elif -0.2 * size <= b.x0 - bbox.x1 <= REACH * size:
            right.append((b.x0 - bbox.x1, g))
    return [g for _, g in sorted(left, key=lambda t: t[0])], [g for _, g in sorted(right, key=lambda t: t[0])]


def _check_whole(page: PageContent, glyph_list: list[int], bbox: Box, follows: bool = False,
                 blanks: list[int] = ()) -> list[tuple[str, str]]:
    """The region is a whole expression: brackets pair up, no sign is left hanging at an end, and the next mark on
    the row is not a sign that would carry the expression on. follows: this printed line goes on from the one above,
    so it starts with "="."""
    if not glyph_list:
        return []
    marks = [page.glyphs[i] for i in glyph_list]
    # a drawn answer line stands in the row like a typed "____"
    marks += [replace(marks[0], i=-1, ch="_", bbox=page.lines[k].bbox, origin=page.lines[k].bbox[:2], tight=True) for k in blanks]
    marks.sort(key=lambda g: vbox(g).x0)
    text = [g.ch or "" for g in marks]
    size = max(g.size for g in marks)
    feet = [g.origin[1] for g in marks if g.i >= 0]
    one_line = max(feet) - min(feet) < 0.1 * size
    out = []
    if sum(c in "([{" for c in text) != sum(c in ")]}" for c in text):
        out.append(("glyph_unused", "a bracket has no partner in the region"))
    if text[0] in JOINERS and not (follows and text[0] == "="):
        out.append(("glyph_unused", f"the region starts with {text[0]!r}, so something before it is missing"))
    if text[-1] in JOINERS | {"+", "-", "\u2212", "/"} and not (text[-1] == "=" and marks[-1].i in page.open_signs):
        out.append(("glyph_unused", f"the region ends with {text[-1]!r}, so something after it is missing"))
    if text[-1] == "$" and len(text) > 1 and not text[-2].isdigit():
        out.append(("glyph_unused", "the region ends with '$' and no amount, so something after it is missing"))
    if any(a.ch in RELATIONS and b.ch in RELATIONS and vbox(b).x0 - vbox(a).x1 > 0.2 * size
           for a, b in zip(marks, marks[1:]) if a.ch and b.ch):
        out.append(("glyph_unused", "two signs in a row with nothing between them"))
    if any(a in JOINERS and b in JOINERS and a + b not in ("<=", ">=") for a, b in zip(text, text[1:])
           if one_line):
        out.append(("glyph_unused", "two signs in a row with nothing between them"))
    if _line_above_goes_on(page, marks[0], size):
        out.append(("glyph_unused", "the line above ends with a sign, so the expression starts there"))
    left, right = _row_neighbours(page, set(glyph_list) | page.labels, bbox, size)
    for side, near in (("before", left), ("after", right)):
        if not near:
            continue
        g, then = near[0], near[1] if len(near) > 1 else None
        ch = g.ch or "\ufffd"
        carries = ch in CARRY_ON or ch in "?_" and side == "before" or "\ue000" <= ch <= "\uf8ff" or ch == "\ufffd"
        if ch in "-\u2013" and side == "after" and then is not None and (then.ch or "").isalpha():
            carries = False                                   # "1/2-pound"
        if ch in "([{" and side == "after" or ch in ")]}" and side == "before":
            carries = vbox(g).x0 - bbox.x1 < 0.12 * size if side == "after" else bbox.x0 - vbox(g).x1 < 0.12 * size
        if ch == ":" and then is not None:
            carries = (then.ch or "").isdigit()               # a ratio, not "Solve: 3x"
        elif ch == ":":
            carries = side == "after" or not _ends_a_word(page, g, bbox.x0)
        if side == "before" and "".join(h.ch or " " for h in reversed(near[:3])).strip().lower() in FUNCTION_NAMES:
            carries = True
        if side == "after" and ch.isalpha() and vbox(g).x0 - bbox.x1 < 0.3 * size:
            word = _word_from(page, g, +1)                    # the bh in "1/2 bh"
            carries = len(word) < 3 and word.lower() not in WHOLE_WORDS | ORDINALS and word not in "aAI"
        if side == "after" and marks[-1].i < 0 and len(text) > 1 and text[-2] == "=" and ch.isupper():
            carries = carries and not _names_the_next(page, g)    # "Minimum = ____ Q1 = ____"
        if side == "before" and ch.isalpha() and text[0].isdigit() and any(c in RELATIONS for c in text):
            carries = _word_from(page, g, -1).lower() == "of"      # "3/4 of 12 = 9" is not "12 = 9"
        if ch.isdigit() and side == "before":
            base = marks[0]
            carries = abs(g.origin[1] - base.origin[1]) > TOL_ROW * size and g.size < 0.93 * size      # log base 2
        if side == "before" and ch in "xX" and text[0] in DIGITS_AND_SIGNS and _word_from(page, g, -1) in ("x", "X"):
            carries = True                                   # "4 cm x 60 = 240" is not "60 = 240"
        if ch.isalpha() and _word_from(page, g, -1 if side == "before" else 1).lower() in CARRY_WORDS[side] and \
                (side == "before" or _more_after(page, g)):
            carries = True                                   # "10 minus 4 + 2 = 8", "= 6 cm squared", "= 40 miles per hour"
        if side == "before" and text[0] in ("x", "X") and len(marks) > 1 and text[1].isdigit() and \
                vbox(marks[1]).x0 - vbox(marks[0]).x1 >= 0.12 * size and bbox.x0 - vbox(g).x1 >= 0.12 * size:
            carries = True                                   # "(4 + 2) x 3 = 18" is not "x 3 = 18"
        if side == "before" and text[0] in MINUS_SIGNS and (ch.isdigit() or ch in ")]"):
            carries = True                                   # "2203.50 - 339 = ..." is not "minus 339 = ..."
        if side == "before" and text[0] in MINUS_SIGNS and ch.isalpha() and len(marks) > 1 and \
                len(_word_from(page, g, -1)) > 1 and \
                vbox(marks[1]).x0 - vbox(marks[0]).x1 > 0.2 * size and bbox.x0 - vbox(g).x1 < 0.6 * size:
            carries = True                                   # "$90 kg - 30 = 60": a minus with a space on both sides
        if side == "after" and ch in ".," and then is not None and (then.ch or "").isdigit() and \
                vbox(then).x0 - vbox(g).x1 <= EDGE_GAP * size and vbox(g).x0 - bbox.x1 <= EDGE_GAP * size:
            carries = True                                   # "0.333..." is not "0"
        if side == "after" and text[-1].isdigit() and vbox(g).x0 - bbox.x1 <= EDGE_GAP * size and \
                (ch == "\u2026" or ch == "." and then is not None and then.ch == "." and vbox(then).x0 - vbox(g).x1 <= EDGE_GAP * size):
            carries = True                                   # nor is it "0.333"
        if carries:
            out.append(("glyph_unused", f"glyph {g.i} ({g.ch!r}) right {side} the expression would carry it on"))
    return out


def _more_after(page: PageContent, g) -> bool:
    """"= 6 cm times 3" goes on; "220 times the daily dose" does not. The other words always do."""
    word = _word_from(page, g, +1)
    if word.lower() != "times":
        return True
    k = _place(page, g) + len(word)
    then = next((h.ch for h in page.glyphs[k:k + 3] if (h.ch or "\ufffd").strip()), " ")
    return then is None or then.isdigit() or then in "([$"


def _line_above_goes_on(page: PageContent, first, size: float) -> bool:
    """The expression starts its printed line and the line of text above ends with a sign: "... 4 cm x" and then
    "60 = 240 cm". An "=" at the end of a line is left out: lists of sums to do end that way."""
    seen = page.marks_near(first.origin[1] - 0.3 * size, first.origin[1] + 1.8 * size)
    if any(vbox(g).x1 <= vbox(first).x0 and first.origin[0] - vbox(g).x1 <= 3 * size and g.i not in page.labels and
           abs(g.origin[1] - first.origin[1]) <= 0.3 * size for g in seen):
        return False
    above = [g for g in seen if 0.8 * size <= g.origin[1] - first.origin[1] <= 1.8 * size]
    if not above:
        return False
    foot = min(g.origin[1] for g in above)
    line = sorted((g for g in above if g.origin[1] - foot <= 0.1 * size), key=lambda g: vbox(g).x0)
    if len(line) < 3 or vbox(line[0]).x0 - vbox(first).x0 > size:
        return False
    end, before = line[-1], line[-2]
    space = vbox(end).x0 - vbox(before).x1
    return end.ch in GOES_ON and before.ch not in JOINERS and space <= REACH * size or \
        end.ch in ("x", "X") and 0.12 * size <= space <= REACH * size and \
        (before.ch.isdigit() or _word_from(page, before, -1).lower() in KNOWN) if before.ch else False


def _ends_a_word(page: PageContent, colon, x0: float) -> bool:
    """"Jet flight:  5 x 8 = 40": a colon right after a word, with a space behind it, is not a ratio."""
    k = _place(page, colon)
    before = page.glyphs[k - 1] if k else None
    return before is not None and (before.ch or "").isalpha() and len(_word_from(page, before, -1)) >= 3 and \
        -0.05 * colon.size <= vbox(colon).x0 - vbox(before).x1 <= 0.1 * colon.size and abs(before.origin[1] - colon.origin[1]) <= 0.05 * colon.size \
        and x0 - vbox(colon).x1 >= 0.2 * colon.size


def _mark_before(page: PageContent, ln, beside) -> str | None:
    """The mark right before a drawn line on the row of the mark beside it."""
    row = [g for g in page.marks_near(beside.origin[1] - beside.size, beside.origin[1] + beside.size) if vbox(g).x1 <= ln.bbox[0] + 0.1 * g.size
           and abs(g.origin[1] - beside.origin[1]) <= 0.1 * beside.size]
    return max(row, key=lambda g: vbox(g).x1).ch if row else None


def _names_the_next(page: PageContent, g) -> bool:
    """A capital letter, maybe with a small lowered number, and then "=": the next item starts here."""
    row = sorted((h for h in page.marks_near(g.origin[1] - g.size, g.origin[1] + g.size) if vbox(h).x0 > vbox(g).x0
                  and abs(h.origin[1] - g.origin[1]) <= 0.5 * g.size), key=lambda h: vbox(h).x0)
    while row and (row[0].ch or "").isdigit() and row[0].size <= SMALL * g.size and row[0].origin[1] < g.origin[1]:
        row.pop(0)
    return bool(row) and row[0].ch == "=" and vbox(row[0]).x0 - vbox(g).x1 <= 1.5 * g.size


def _word_from(page: PageContent, g, step: int) -> str:
    """The word that starts (step 1) or ends (step -1) with this letter, following the file's own order."""
    word, i = g.ch, _place(page, g)
    while 0 <= i + step < len(page.glyphs):
        a, b = page.glyphs[i], page.glyphs[i + step]
        first, last = (a, b) if step > 0 else (b, a)
        if not (b.ch or "").isalpha() or abs(a.origin[1] - b.origin[1]) > 0.1 * a.size or \
                not -0.3 * a.size < vbox(last).x0 - vbox(first).x1 < 0.2 * a.size:
            break
        word = word + b.ch if step > 0 else b.ch + word
        i += step
    return word


def _check_shapes(page: PageContent, used_lines: set[int], bbox: Box) -> list[tuple[str, str]]:
    """A picture or drawn shape in or right beside the expression may be a letter, a blank or a strike-through that
    nothing can read, so the words would leave it out."""
    out = []
    size = max(bbox.y1 - bbox.y0, 6.0)
    shapes = [(f"{ln.kind} {k}", Box(*ln.bbox)) for k, ln in enumerate(page.lines)
              if ln.visible and ln.kind != "hbar" and k not in used_lines]
    shapes += [(f"part {k} of a bigger drawing", Box(*ln.bbox)) for k, ln in enumerate(page.pieces)
               if ln.kind != "hbar"]
    reach = 0.5 * min(size, 14.0)
    near = Box(bbox.x0 - reach, bbox.y0, bbox.x1 + reach, bbox.y1)
    # A picture or a note can hold a digit right beside the math whatever its size: a scanned page under the text,
    # or a note a viewer draws on top of the page.
    for name, b in [(f"picture {k}", Box(*im.bbox)) for k, im in enumerate(page.images)] + \
            [(f"note {k}", Box(*n)) for k, n in enumerate(page.notes)]:
        if b.x1 >= near.x0 and b.x0 <= near.x1 and b.y1 >= near.y0 and b.y0 <= near.y1:
            out.append(("unknown_symbol", f"{name} is drawn in or beside the expression and cannot be read"))
    for name, b in shapes:
        around = b.x0 <= bbox.x0 and b.x1 >= bbox.x1 and b.y0 <= bbox.y0 + 1 and b.y1 >= bbox.y1 - 1
        if around or b.y1 - b.y0 > 4 * size or b.w > 8 * size:
            continue                                          # a box drawn around it, or a border or a graph
        beside = b.x1 >= bbox.x0 - reach and b.x0 <= bbox.x1 + reach and bbox.y0 - 0.5 <= b.cy <= bbox.y1 + 0.5
        raised = b.x0 >= bbox.x0 and b.x1 <= bbox.x1 and bbox.y1 < b.cy <= bbox.y1 + 0.5 * reach and b.y0 < bbox.y1       # room for a power
        if beside or raised or _between(page, b, bbox):
            out.append(("unknown_symbol", f"{name} is drawn in or beside the expression and cannot be read"))
    return out


def _between(page: PageContent, b: Box, bbox: Box) -> bool:
    """A small drawn sign with the math on one side and a number or letter on the other: "5 (circle) 3 = 8"."""
    if not bbox.y0 - 0.5 <= b.cy <= bbox.y1 + 0.5:
        return False
    left = b.x1 <= bbox.x0
    for g in page.marks_near(bbox.y0 - 2, bbox.y1 + 2):
        o, em = vbox(g), g.size
        if (g.ch or "").isalnum() and o.y0 < b.cy < o.y1 and max(b.w, b.y1 - b.y0) <= 1.6 * em and \
                (0 <= bbox.x0 - b.x1 <= em and 0 <= b.x0 - o.x1 <= em if left else 0 <= b.x0 - bbox.x1 <= em and 0 <= o.x0 - b.x1 <= em):
            return True
    return False


def _root_bars(page: PageContent, tree: dict) -> set[int]:
    out = set()
    for n in _walk(tree):
        if n["t"] == "root" and n.get("bar"):
            for k, ln in enumerate(page.lines):
                if [round(v, 2) for v in ln.bbox] == [round(v, 2) for v in n["bar"]]:
                    out.add(k)
    return out


GOES_ON = set("+\u2212\u00d7\u00f7")
CARRY_WORDS = {"before": {"plus", "minus", "times"}, "after": {"plus", "minus", "times", "squared", "cubed", "per",
               "hundred", "thousand", "million", "billion", "trillion"}}
UNITS = set(UNIT_WORDS)
NEXT_TO_FACTORIAL = set("=+-\u2212\u00d7\u00f7<>\u2264\u2265\u2260)]}")


def _check_signs(page: PageContent, tree: dict) -> list[tuple[str, str]]:
    """Marks that mean one thing in math and another in a sentence. "5!" is a factorial only with a sign after it
    ("5! = 120"); "x!=3" is a typed "not equal". "1:2" is a ratio; "3:45" could be a time. "12 cm" must keep the cm
    together so it is said "twelve centimeters", not "twelve c m"."""
    out = []
    for kids in _sequences(tree):
        for k, c in enumerate(kids):
            prev = kids[k - 1] if k else None
            after = kids[k + 1] if k + 1 < len(kids) else None
            if c["t"] == "id" and prev is not None and prev["t"] == "num" and after is not None and \
                    after["t"] == "id" and (c["v"] + after["v"]).lower() in UNITS:
                out.append(("low_confidence", f"{c['v']}{after['v']} after a number is a unit said as two letters"))
            if prev is not None and prev["t"] == c["t"] == "op" and prev["v"] in RELATIONS and c["v"] in RELATIONS:
                out.append(("low_confidence", f"{prev['v']}{c['v']}: two signs in a row may be one typed sign"))
            if c["t"] != "op" or c["v"] not in "!:" or len(c["v"]) != 1:
                continue
            if c["v"] == "!":
                if prev is None or not (prev["t"] in ("num", "id", "sup") or _is_op(prev, ")")) or \
                        _gap(page, prev, c) > 0.15 * _size(page, c):
                    out.append(("low_confidence", "a ! that does not sit right after a number"))
                elif after is None or after["t"] != "op" or after["v"] not in NEXT_TO_FACTORIAL:
                    out.append(("low_confidence", "a ! at the end could be an exclamation mark, not a factorial"))
                elif after["v"] == "=" and _gap(page, c, after) < 0.15 * _size(page, c):
                    out.append(("low_confidence", "!= could be a typed 'is not equal to'"))
                continue
            if prev is None or after is None or prev["t"] not in ("num", "id") or after["t"] not in ("num", "id"):
                out.append(("low_confidence", "a colon that is not between two numbers is not a ratio"))
            elif after["t"] == "num" and len(after["v"]) == 2 and after["v"].isdigit() and int(after["v"]) < 60 \
                    and prev["t"] == "num" and len(prev["v"]) <= 2:
                out.append(("low_confidence", f"{prev['v']}:{after['v']} could be a time of day, not a ratio"))
    return out


DOT_WIDE = 0.25     # a drawn mark no bigger than this is a dot, em
DOT_THIN = 0.08     # ... and one thinner than this is a piece of a dotted line, em
DOT_REACH = 0.35    # ... and this far above a digit it still belongs to it, em
RATE_TOPS = set("mgLlskNJWV") | {"mL"} | {u for u in UNITS if len(u) == 2}
RATE_BOTTOMS = set("smhLlgdkNJCA") | {"mL"} | {u for u in UNITS if len(u) == 2} | {"min", "sec"}
ALWAYS_RATES = {("m", "s"), ("km", "h"), ("mi", "h"), ("g", "L"), ("mg", "L")}      # with or without a space before them


def _check_dots_over(page: PageContent, glyph_list: list[int]) -> list[tuple[str, str]]:
    """A dot drawn (not typed) over a digit means the digit repeats: 7.5716 with a dot on the 6 is not 7.5716."""
    small = [(f"line {k}", ln) for k, ln in enumerate(page.lines)] + \
        [(f"part {k} of a bigger drawing", ln) for k, ln in enumerate(page.pieces)]
    over: dict[int, list[str]] = {}
    for name, ln in small:
        w, h = ln.bbox[2] - ln.bbox[0], ln.bbox[3] - ln.bbox[1]
        if not ln.visible or max(w, h) > DOT_WIDE * 72:           # no letter here is over 72 points
            continue
        for g in (page.glyphs[i] for i in glyph_list):
            b = vbox(g)
            if (g.ch or "").isdigit() and max(w, h) <= DOT_WIDE * g.size and min(w, h) >= DOT_THIN * g.size \
                    and b.x0 <= ln.bbox[0] + w / 2 <= b.x1 and -0.1 * g.size <= ln.bbox[1] - b.y1 <= DOT_REACH * g.size:
                over.setdefault(g.i, []).append(name)
    # several over one digit are a dotted line or a plotted curve
    return [("glyph_unused", f"{names[0]} is a dot drawn over {page.glyphs[i].ch!r}, like a repeating digit")
            for i, names in over.items() if len(names) == 1]


def _check_unit_rates(page: PageContent, tree: dict) -> list[tuple[str, str]]:
    """"3 m/s" is three meters per second, not "three m divided by s"."""
    out = []
    for kids in _sequences(tree):
        for k, c in enumerate(kids):
            if c["t"] == "frac":
                top, bottom, at = c["n"], c["d"], k
            elif 0 < k < len(kids) - 1 and c["t"] == "op" and c["v"] in ("/", "\u00f7"):
                top, bottom, at = kids[k - 1], kids[k + 1], k - 1
            else:
                continue
            if bottom["t"] == "sup":
                bottom = bottom["b"]
            pair = (top.get("v"), bottom.get("v"))
            if top["t"] not in ("id", "text") or bottom["t"] not in ("id", "text") or pair[0] not in RATE_TOPS or \
                    pair[1] not in RATE_BOTTOMS or pair[0] == pair[1]:
                continue
            before = kids[at - 1] if at else None
            if before is not None and (before["t"] != "op" or before["v"] == ")") and \
                    (pair in ALWAYS_RATES or _gap(page, before, kids[at]) >= 0.15 * _size(page, kids[at])):
                out.append(("low_confidence", f"{pair[0]}/{pair[1]} after a number is a unit, not a division"))
    return out


HYPHENS = {"-", "\u2010", "\u2011", "\u2013"}      # not U+2212, the real minus sign


def _check_codes(page: PageContent, tree: dict) -> list[tuple[str, str]]:
    """"2-A", with a plain hyphen set tight, is the name of a section or a page, not "two minus A", as long as nothing in
    the math says otherwise (an equals sign or the like). "1-A 2-B" and "2-A 3/4" are names too."""
    kids = tree["c"] if tree["t"] == "row" else []
    if any(c["t"] == "op" and c["v"] in RELATIONS for c in kids[:-1]):      # an "=" at the end waits for an answer: it says nothing
        return []
    for a, dash, b in zip(kids, kids[1:], kids[2:]):
        if a["t"] == "num" and dash["t"] == "op" and b["t"] in ("id", "text") and len(b["v"]) == 1 and b["v"].isupper() and \
                all(page.glyphs[i].ch in HYPHENS for i in glyph_ids(dash)) and \
                max(_gap(page, a, dash), _gap(page, dash, b)) < 0.15 * _size(page, dash):
            return [("low_confidence", "a number, a hyphen and a capital letter may be a name, as in section 2-A")]
    return []


def _sequences(tree: dict):
    """Every run of side-by-side parts: each row's items, and each part that stands alone (a numerator "5!")."""
    if tree["t"] != "row":
        yield [tree]
    for n in _walk(tree):
        if n["t"] == "row":
            yield n["c"]
        else:
            yield from ([c] for c in children(n) if c["t"] != "row")


def _is_op(node: dict, v: str) -> bool:
    return node["t"] == "op" and node["v"] == v


def _gap(page: PageContent, a: dict, b: dict) -> float:
    ga, gb = glyph_ids(a), glyph_ids(b)
    if not ga or not gb:
        return 0.0
    return min(vbox(page.glyphs[i]).x0 for i in gb) - max(vbox(page.glyphs[i]).x1 for i in ga)


def _size(page: PageContent, node: dict) -> float:
    return max((page.glyphs[i].size for i in glyph_ids(node)), default=12.0)


def _check_after_roots(tree: dict) -> list[str]:
    """A number right after a root ("square root of sixteen" then "4") is almost never real math: more likely the
    top line is just too short. A typed top line (dashes) is never exact, so nothing may follow it but a sign."""
    out = []
    for n in _walk(tree):
        kids = n.get("c") if n["t"] == "row" else None
        for a, b in zip(kids or [], (kids or [])[1:]):
            if a["t"] != "root" or (b["t"] == "op" and b["v"] not in "([{|"):
                continue
            if b["t"] == "num" or len(a["g"]) > 1:
                out.append("something sits right after a root; its top line may be too short")
    return out


def _is_point(node: dict) -> bool:
    """A bracketed run with a comma inside, "(0, 4)"."""
    c = node.get("c") or []
    return node["t"] == "row" and _parenthesised(node) and any(_is_op(k, ",") for k in c[1:-1])


def _check_points(tree: dict) -> list[str]:
    """A point never takes a power or a small number below it: on a graph that is a tick label sitting beside a
    point's label, "(0, 4)" with the 5 of the axis."""
    out = []
    for n in _walk(tree):
        base = n.get("b") if n["t"] in ("sup", "sub") else None
        if base is not None and (_is_point(base) or base["t"] == "op" and base["v"] in ")]}"):
            out.append("a point or bracket with a raised or lowered mark is probably a label beside it")
    return out


def _typed_root_rules(tree: dict) -> set[int]:
    return {i for n in _walk(tree) if n["t"] == "root" for i in n["g"][1:]}


def _walk(node: dict):
    yield node
    for c in children(node):
        yield from _walk(c)


# ------------------------------------------------------------------ 2. layout

class Layout:
    """Derive where each node should be from its parent's rule and report every place it is not."""

    def __init__(self, page: PageContent):
        self.page = page

    def box(self, node: dict) -> Box:
        ids = glyph_ids(node)
        boxes = [vbox(self.page.glyphs[i]) for i in ids]
        if node["t"] == "frac" and node.get("bar"):
            boxes.append(Box(*node["bar"]))
        if node["t"] == "root" and node.get("bar"):
            boxes.append(Box(*node["bar"]))
        boxes += [Box(*self.page.lines[k].bbox) for k in blank_lines(node)]
        if not boxes:
            return Box(0, 0, 0, 0)
        out = boxes[0]
        for b in boxes[1:]:
            out = out.union(b)
        return out

    def size(self, node: dict) -> float:
        ids = glyph_ids(node)
        ids = [i for i in ids if self.page.glyphs[i].ch != RADICAL] or ids      # a root sign grows with what it covers
        return max(self.page.glyphs[i].size for i in ids) if ids else 0.0 if is_blank_line(node) else 12.0

    def baseline(self, node: dict) -> float:
        """Baseline of the node's main line (for a fraction: the math axis minus a little)."""
        if is_blank_line(node):
            return self.page.lines[node["line"]].bbox[1]
        if node["t"] in LEAF_TYPES:
            return statistics.median(self.page.glyphs[i].origin[1] for i in node["g"])
        if node["t"] == "frac":
            return Box(*node["bar"]).cy - 0.3 * self.size(node) if node.get("bar") else self.baseline(node["n"])
        if node["t"] in ("sup", "sub"):
            return self.baseline(node["b"])
        if node["t"] == "mixed":
            return self.baseline(node["w"])
        if node["t"] == "root":
            return self.baseline(node["c"])
        main = [c for c in node["c"] if c["t"] not in ("frac",) and not is_blank_line(c)] or node["c"]
        return statistics.median(self.baseline(c) for c in main)

    def problems(self, node: dict) -> list[str]:
        t = node["t"]
        out: list[str] = []
        if t in ("num", "id", "text") and len(node["g"]) > 1:
            out += self._leaf_run(node)
        elif t == "frac":
            out += self._frac(node)
        elif t == "sup":
            out += self._script(node, node["e"], up=True)
        elif t == "sub":
            out += self._script(node, node["s"], up=False)
        elif t == "mixed":
            out += self._mixed(node)
        elif t == "root":
            out += self._root(node)
        elif t == "row":
            out += self._row(node)
        for c in children(node):
            out += self.problems(c)
        return out

    def _leaf_run(self, node: dict) -> list[str]:
        out = []
        gs = [self.page.glyphs[i] for i in node["g"]]
        size = max(g.size for g in gs)
        for a, b in zip(gs, gs[1:]):
            if abs(a.origin[1] - b.origin[1]) > TOL_V * size:
                out.append(f"{node['v']!r}: characters not on one baseline")
            gap = vbox(b).x0 - vbox(a).x1
            if not -TOL_OVERLAP * size <= gap <= TOL_H * size:
                out.append(f"{node['v']!r}: characters not side by side (gap {gap:.1f} pt)")
        return out

    def _frac(self, node: dict) -> list[str]:
        if not node.get("bar"):
            return self._typed(node, "fraction", node["n"], node["d"]) if node.get("g") else ["fraction without a bar"]
        bar = Box(*node["bar"])
        out = []
        for part, side in ((node["n"], "top"), (node["d"], "bottom")):
            pb, size = self.box(part), self.size(part)
            if side == "top":
                gap = pb.y0 - bar.y1
            else:
                gap = bar.y0 - pb.y1
            if not -TOL_V * size * 0.5 <= gap <= (0.6 + TOL_V) * size:
                out.append(f"fraction {side} is not right {'above' if side == 'top' else 'below'} its bar "
                           f"(gap {gap:.1f} pt)")
            if pb.x0 < bar.x0 - TOL_H * size or pb.x1 > bar.x1 + TOL_H * size:
                out.append(f"fraction {side} sticks out past its bar")
            if abs(pb.cx - bar.cx) > TOL_H * size + 0.25 * bar.w:
                out.append(f"fraction {side} is not centred on its bar")
        return out

    def _typed(self, node: dict, name: str, first: dict, last: dict) -> list[str]:
        """A power typed with a caret, "x^2", or a fraction typed with a slash, "3/4": three marks on one line."""
        parts = [self.box(first), vbox(self.page.glyphs[node["g"][0]]), self.box(last)]
        size = self.size(first)
        out = []
        for a, b in zip(parts, parts[1:]):
            if not -TOL_OVERLAP * size <= b.x0 - a.x1 <= (0.55 if name == "fraction" else 0.3) * size:
                out.append(f"a typed {name} is not written side by side")
        if abs(self.baseline(last) - self.baseline(first)) > TOL_ROW * size:
            out.append(f"a typed {name} is not on one line")
        return out

    def _script(self, node: dict, script: dict, up: bool) -> list[str]:
        if up and node.get("g"):
            return self._typed(node, "power", node["b"], node["e"])
        base = node["b"]
        raised = "".join(self.page.glyphs[i].ch or "" for i in glyph_ids(script)).lower()
        if up and base["t"] == "num" and raised in ("o", "th", "st", "nd", "rd"):
            return ["a small raised letter after a number is a degree sign or an ending like 5th, not a power"]
        if up and raised[:1] and raised[0] in RELATIONS | {"+", "\u00d7", "\u00f7"}:
            return [f"a power that starts with {raised[0]!r} is more likely the next part of the line"]
        if base["t"] == "op":
            return [f"a power or subscript hangs on the sign {base['v']!r}"]
        bsize, ssize = self.size(base), self.size(script)
        out = []
        if ssize > SUP_RATIO * bsize + 0.01:
            out.append(f"{'power' if up else 'subscript'} is not smaller than its base")
        shift = self.baseline(script) - self.baseline(base)
        lo, hi = (SUP_RAISE[0] - TOL_V / 2) * bsize, (SUP_RAISE[1] + TOL_V) * bsize
        if up and not lo <= shift <= hi:
            out.append(f"power is not raised the right amount (shift {shift:.1f} pt)")
        if not up and not -hi <= shift <= -0.1 * bsize:
            out.append(f"subscript is not lowered the right amount (shift {shift:.1f} pt)")
        if up and script["t"] == "frac" and base["t"] == "num" and self.box(script).y0 - self.baseline(base) < POWER_HIGH * bsize:
            out.append("a small fraction this low may be part of a mixed number, not a power")
        gap = self.box(script).x0 - self.box(base).x1
        if not -TOL_OVERLAP * bsize <= gap <= TOL_H * bsize:
            out.append(f"{'power' if up else 'subscript'} is not right after its base (gap {gap:.1f} pt)")
        return out

    def _mixed(self, node: dict) -> list[str]:
        w, f = self.box(node["w"]), self.box(node["f"])
        size = self.size(node["w"])
        out = []
        gap = f.x0 - w.x1
        if not -TOL_OVERLAP * size <= gap <= (0.8 + TOL_H) * size:
            out.append(f"whole number is not right before its fraction (gap {gap:.1f} pt)")
        if not f.y0 - TOL_V * size <= w.cy <= f.y1 + TOL_V * size:
            out.append("whole number is not level with its fraction")
        if f.y0 - self.baseline(node["w"]) > MIXED_LOW * size:
            out.append("a fraction raised this high may be a power, not part of a mixed number")
        return out

    def _root(self, node: dict) -> list[str]:
        rad = vbox(self.page.glyphs[node["g"][0]]) if node.get("g") else None
        c = self.box(node["c"])
        size = self.size(node["c"])
        out = []
        if rad is not None and c.x0 < rad.x1 - TOL_H * size:
            out.append("root contents start before the root sign")
        if node.get("bar"):
            bar = Box(*node["bar"])
            if c.y1 > bar.y1 + TOL_V * size or c.x1 > bar.x1 + TOL_H * size:
                out.append("root contents are not under the root's bar")
        return out

    def _row(self, node: dict) -> list[str]:
        if node.get("lines"):
            return self._under_each_other(node) + [p for part in printed_lines(node) if part["t"] == "row" for p in self._row(part)]
        out = []
        items = node["c"]
        if not items:
            return ["empty row"]
        size = max(self.size(c) for c in items)
        base = self.baseline(node)
        for a, b in zip(items, items[1:]):
            ab, bb = self.box(a), self.box(b)
            if bb.x0 < ab.x1 - TOL_OVERLAP * size:
                out.append("row items overlap or are out of left-to-right order")
            if bb.x0 - ab.x1 > 2.0 * size:
                out.append(f"row items far apart (gap {bb.x0 - ab.x1:.1f} pt)")
        for c in items:
            if c["t"] == "frac":
                cb = self.box(c)
                if not cb.y0 - TOL_V * size <= base + 0.3 * size <= cb.y1 + TOL_V * size:
                    out.append("fraction is not level with the rest of its line")
            elif is_blank_line(c):
                if not FOOT[0] * size <= self.baseline(c) - base <= FOOT[1] * size:
                    out.append("an answer line that is not at the foot of its row")
            elif abs(self.baseline(c) - base) > (TOL_ROW if c["t"] in LEAF_TYPES else TOL_V) * size:
                out.append(f"row item not on the line's baseline (off by {self.baseline(c) - base:.1f} pt)")
            if c["t"] in ("num", "id") and self.size(c) < SMALL * size:
                out.append(f"{c['v']!r} is smaller than the rest of its line, so it may be a power or a small lowered mark")
        return out

    def _under_each_other(self, node: dict) -> list[str]:
        """Lines of one working: each new line starts with "=", under an "=" of the line above. When the line above
        has none it starts right over the first mark after the "=", and nothing but words may stand over it: in
        "12", "5", "= 17" the 5 is the end of a column, not a line."""
        out = []
        parts = [p["c"] if p["t"] == "row" else [p] for p in printed_lines(node)]
        for up, low in zip(parts, parts[1:]):
            size = max(self.size(c) for c in up + low)
            ub, lb = _around([self.box(c) for c in up]), _around([self.box(c) for c in low])
            if not (_is_op(low[0], "=") and len(low) > 1):
                out.append("a line of the working does not start with an equals sign")
                continue
            if not -0.2 * size <= ub.y0 - lb.y1 <= 2.0 * size:
                out.append("the lines of the working are not one under the other")
            signs = [self.box(c) for c in up if _is_op(c, "=")]
            if signs:
                if min(abs(s.x0 - self.box(low[0]).x0) for s in signs) > 0.3 * size:
                    out.append("an equals sign that is not under the one above")
                continue
            if abs(self.box(low[1]).x0 - ub.x0) > 0.3 * size:
                out.append("a line that does not start under the line above")
            if up[0]["t"] == "op" and up[0]["v"] not in "([":
                out.append("the line above starts with a sign, like the last number of a column sum")
            used = set(glyph_ids(node))
            for g in self.page.glyphs:
                b = vbox(g)
                if g.i not in used and g.visible and (g.ch or "0").isdigit() and b.x1 >= ub.x0 and b.x0 <= ub.x1 \
                        and 0 <= b.y0 - ub.y1 <= 1.5 * size and not own_line_above(self.page, g, ub, size):
                    out.append("a number stands over the first line, like a column of numbers")
                    break
        return out


def _around(boxes: list[Box]) -> Box:
    out = boxes[0]
    for b in boxes[1:]:
        out = out.union(b)
    return out
