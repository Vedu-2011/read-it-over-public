"""Page layouts that look like math but often are not, found by trying hard to make the engine say something wrong.
Each one only lowers a reading to cant_tell; none of them changes what is read.

- A word space inside a number: "5 + 2 3" in a font whose space is narrower than the join limit reads "twenty three".
- Two numbers side by side with nothing between them: "2 3/4" typed as a mixed number.
- A number just before a fraction but left out of the reading: "2 3/4" with a wide gap reads "three fourths".
- Text turned, upside down or mirrored: the marks come out in reverse order ("x = 15" upside down reads "51 = x").
- Text squashed to a hairline, or with a shape or picture painted over it: the reader may not see it.
- A number right above a fraction's top: a column sum (47 over +15 over a rule over 62), not a fraction.
- A fraction bar that runs straight on into another line: one cell of a table border, not a fraction bar.
- Digits of different sizes or heights joined into one number: "101" with a small "2" below is base two, not 1012.
- Math that starts or ends a printed line next to a sign on the line above or below: "Solve 3x +" / "7 = 22" wraps,
  so "7 = 22" alone is not what the page says.
- A unit typed in math letters ("5𝑘𝑚 + 3𝑘𝑚"): in an equation the letters may be variables multiplied together.
- An answer blank that touches a number or letter: "2__" is a missing digit, "x_1" is a typed index.
- Digits of one number that were placed apart, each by its own text command, with a gap between them, or with a table
  rule (an upright piece of a grid or of a box drawn around a cell) between them: the cells of a table
  ("−4 −2 0" read "minus four minus twenty").
"""
from __future__ import annotations

import re

from .answers import blank_lines
from .around import around
from .beside import beside
from .glyphs import PageContent
from .lookalikes import lookalikes
from .rules import DIGITS, Box, vbox
from .tree import BLANK, children, glyph_ids, printed_lines

NUMBER_SPACE = 0.2    # digits of one number this far apart (em) may be two numbers split by a word space (Times 0.25,
                      # Helvetica 0.278; real digits in DEV and TRAIN sit at most 0.146 apart)
ROW_REACH = 0.65      # marks this close (em) on one baseline are one printed piece of text
COLUMN_REACH = 1.0    # a digit this close above a fraction's top (em) stacks it into a column sum
DENOMINATOR_GAP = 0.6  # a bar this close above a digit (em) makes the digit the bottom of a fraction
COLUMN_SIDE = 0.2     # how far past the bar's ends the column may reach, em
WHOLE_REACH = 1.0     # a digit this close before a fraction's bar (em), outside the reading, may be its whole number
TURN = 0.1            # text turned more than this (sine of the angle) is not read: answer keys printed upside down
SQUASH = 0.3          # text this much flatter or thinner than normal is a speck or a sliver, not a readable mark
SLANT = 0.35          # a slant up to this is italic, not turned
SEGMENT_TOUCH = 0.25  # another line this close to a bar's end (em), on the same height, makes the bar a table rule
SEGMENT_HEIGHT = 1.0  # same height means centres within this many points (or the line's thickness)
BLANK_TOUCH = 0.12    # a typed blank this close to a number or letter (em) is part of it, not an answer line
NUMBER_SIZE = 0.15    # digits of one number differ in size by more than this share: a small raised or lowered digit
NUMBER_RISE = 0.1     # digits of one number sit on baselines this far apart (em): one of them is raised or lowered
INK_FLOOR = 0.15      # a digit whose real ink starts this far above its baseline (em) is drawn raised
INK_TOP = 0.4         # a digit whose real ink ends below this height (em) is drawn small or lowered
LINE_GAP = 1.5        # marks closer than this (em) on one baseline belong to the same printed line
LOOSE_SIGN = 0.15     # a minus with at least this much room after it (em) takes away; closer, it may be the sign of a number
PHRASE_GAP = 0.8      # words of one sentence stand no further apart than this, em
WORD_SPACE = 0.17     # letters closer than this (em) are one word
LINE_ABOVE = (0.8, 2.5)  # the next printed line up or down has its baseline this far away (em)
AMBIGUOUS = frozenset("+-\u2212\u2013")   # at the start of a line these may be a sign, not a join
RELATION_MARKS = frozenset("=<>\u2264\u2265\u2260")
# A font's width for a mark decides where the next one is printed, and the reader's box for the mark spans that width.
# Outside these ranges (em) the box is not where the ink is: the next digit may be printed on top or far away.
DIGIT_WIDTH = (0.3, 1.0)
MARK_WIDTH = (0.1, 1.2)
PLACED_GAP = 0.07     # digits of one number placed by separate text commands this much further apart (em) than the
                      # font's own width puts them may be two cells (LaTeX's small exponents sit about 0.05 em apart)
SEPARATORS = frozenset(",.")   # LaTeX puts a thin space after a comma in math, so "3,150" has a gap after the comma
RULE_SIDE = 0.1       # a table rule this close past a mark's edge (em) still stands between it and the next mark
RULE_LOW, RULE_HIGH = 0.25, 0.45   # a table rule reaches at least from this height to this one over the baseline (em)
CARRY_SIGNS = frozenset("+-\u2212\u2013\u00d7\u00f7=<>\u2264\u2265\u00b7*/")


def doubts(page: PageContent, tree: dict) -> list[str]:
    used = set(glyph_ids(tree))
    out: list[str] = []
    out += _whole_number_before(page, tree, used)
    out += _turned_text(page, used)
    out += _painted_over(page, used)
    out += _line_wrap(page, used, [set(glyph_ids(t)) for t in printed_lines(tree)])
    out += _odd_widths(page, used)
    out += sorted({why for i, why in page.maybe_labels.items() if i in used})
    out += beside(page, tree)
    out += around(page, tree)
    out += lookalikes(page, tree, used)
    in_a_sum = _in_a_sum(tree)
    for node in _walk(tree):
        if node["t"] == "num":
            out += _number_gaps(page, node)
            out += _placed_apart(page, node)
        elif node["t"] == "row":
            out += _numbers_side_by_side(node)
            out += _blank_touches(page, node)
        elif node["t"] == "frac" and node["bar"]:
            out += _column_above(page, node, used, id(node) in in_a_sum)
            out += _segmented_bar(page, node)
        elif node["t"] == "text":
            out += _math_letter_word(page, node)
    return out


def _math_letter_word(page: PageContent, node: dict) -> list[str]:
    """A unit or word with a letter typed in math letters ("5𝑘𝑚 + 3𝑘𝑚", "5𝑘m", "5𝑚𝑖/ℎ𝑟"): in an equation those are
    variables too."""
    if len(node["g"]) > 1 and any(page.glyphs[i].math_letter for i in node["g"]):
        return [f"{node['v']} is typed in math letters, so it may be letters multiplied together, not a unit"]
    return []


def _odd_widths(page: PageContent, used: set[int]) -> list[str]:
    for i in sorted(used):
        g = page.glyphs[i]
        if g.tight or g.ch is None or not g.ch.strip() or g.size <= 0:
            continue
        lo, hi = DIGIT_WIDTH if g.ch.isdigit() else MARK_WIDTH
        if not lo <= g.advance / g.size <= hi:
            return [f"the font gives {g.ch!r} a width of {g.advance / g.size:.2f} em, so the next mark may be printed "
                    "on top of it or far from it"]
    return []


def _walk(node: dict):
    yield node
    for c in children(node):
        yield from _walk(c)


def _number_gaps(page: PageContent, node: dict) -> list[str]:
    for i in node["g"]:
        g = page.glyphs[i]
        if g.tight and g.size > 0 and (g.ch or "").isdigit():
            rise = (g.bbox[1] - g.origin[1]) / g.size
            top = (g.bbox[3] - g.origin[1]) / g.size
            if rise > INK_FLOOR or top < INK_TOP:
                return [f"a digit of {node['v']} is drawn raised, lowered or small, so it may be a power or an index"]
    for a, b in zip(node["g"], node["g"][1:]):
        ga, gb = page.glyphs[a], page.glyphs[b]
        big = max(ga.size, gb.size)
        if vbox(gb).x0 - vbox(ga).x1 > NUMBER_SPACE * big or 1 < b - a <= 3 and any((page.glyphs[k].ch or "x").isspace() for k in range(a + 1, b)):
            return [f"a gap inside {node['v']} may be a space between two numbers"]
        if abs(ga.size - gb.size) > NUMBER_SIZE * big or abs(ga.origin[1] - gb.origin[1]) > NUMBER_RISE * big:
            return [f"the digits of {node['v']} are not all the same size and height, so one may be raised or lowered"]
    return []


def _placed_apart(page: PageContent, node: dict) -> list[str]:
    """Each cell of a table is placed on its own: a number whose digits were put down by separate text commands further
    apart than the font's widths put them, or with a table rule between them, may be two numbers in two cells."""
    rules = [u for ln in (*page.drawn, *page.lines) for u in ln.uprights]
    for a, b in zip(node["g"], node["g"][1:]):
        ga, gb = page.glyphs[a], page.glyphs[b]
        size = max(ga.size, gb.size)
        same_string = (ga.op.stream, ga.op.index, ga.op.item) == (gb.op.stream, gb.op.index, gb.op.item)
        if not same_string and ga.ch not in SEPARATORS and _pen_gap(ga, gb) > PLACED_GAP * size:
            return [f"the marks of {node['v']} were placed apart, so they may be two numbers in two cells of a table"]
        if rules and _rule_between(ga, gb, rules):
            return [f"a drawn line stands inside {node['v']}, so it may be two numbers in two cells of a table"]
    return []


def _pen_gap(ga, gb) -> float:
    """How much further on b starts than where a's own width ends, along a's line."""
    m = ga.matrix
    norm = (m[0] * m[0] + m[1] * m[1]) ** 0.5
    if norm <= 0:
        return 0.0
    dx, dy = gb.origin[0] - ga.origin[0], gb.origin[1] - ga.origin[1]
    return (dx * m[0] + dy * m[1]) / norm - ga.advance


def _rule_between(ga, gb, rules) -> bool:
    """An upright piece of a grid or of a box drawn around a cell stands between two marks of one line."""
    size = max(ga.size, gb.size)
    left, right = (vbox(ga), vbox(gb)) if vbox(ga).cx <= vbox(gb).cx else (vbox(gb), vbox(ga))
    base = max(ga.origin[1], gb.origin[1])
    return size > 0 and any(left.x1 - RULE_SIDE * size <= x <= right.x0 + RULE_SIDE * size and left.cx < x < right.cx
                            and y0 <= base + RULE_LOW * size and y1 >= base + RULE_HIGH * size for x, y0, y1 in rules)


def _numbers_side_by_side(node: dict) -> list[str]:
    kids = node["c"]
    for a, b in zip(kids, kids[1:]):
        if a["t"] in ("num", "mixed") and _leftmost(b)["t"] in ("num", "mixed", "frac"):
            return ["two numbers sit side by side with no sign between them"]
    return []


def _blank_touches(page: PageContent, node: dict) -> list[str]:
    for a, b in zip(node["c"], node["c"][1:]):
        if (a["t"], b["t"]).count("text") == 0 or BLANK not in (a.get("v"), b.get("v")) or "op" in (a["t"], b["t"]):
            continue
        ends = [Box(*page.lines[k].bbox).x1 for k in blank_lines(a)] + [vbox(page.glyphs[i]).x1 for i in glyph_ids(a)]
        starts = [Box(*page.lines[k].bbox).x0 for k in blank_lines(b)] + [vbox(page.glyphs[i]).x0 for i in glyph_ids(b)]
        size = max((page.glyphs[i].size for i in glyph_ids(a) + glyph_ids(b)), default=0)
        if ends and starts:
            if min(starts) - max(ends) <= BLANK_TOUCH * size:
                return ["a blank touches the mark beside it, so it may be a missing digit or an index"]
    return []


def _leftmost(node: dict) -> dict:
    """The part read first: the base of a power or a small number below, the first item of a row."""
    while node["t"] in ("sup", "sub", "row") and (node["t"] != "row" or node["c"]):
        node = node["b"] if node["t"] != "row" else node["c"][0]
    return node


def _top(page: PageContent, node: dict) -> float | None:
    ids = glyph_ids(node)
    return max((vbox(page.glyphs[i]).y1 for i in ids), default=None)


def own_line_above(page: PageContent, g, bbox: Box, size: float) -> bool:
    """The number above stands in a printed line with words, "a denominator of 100", or in a point, "(0, 30)": that is
    the line before, not the top of a column sum ("47" over "+15") or of a fraction whose bar cannot be seen."""
    row = [h for h in page.marks_near(g.origin[1] - g.size, g.origin[1] + g.size) if h.ch and abs(h.origin[1] - g.origin[1]) <= 0.1 * g.size]
    row.sort(key=lambda h: vbox(h).x0)
    at = next(k for k, h in enumerate(row) if h.i == g.i)
    run = [g]
    for step in (-1, 1):
        k = at + step
        while 0 <= k < len(row):
            a, b = (row[k], run[0]) if step < 0 else (run[-1], row[k])
            if vbox(b).x0 - vbox(a).x1 > ROW_REACH * size:
                break
            run = [row[k]] + run if step < 0 else run + [row[k]]
            k += step
    text = "".join(h.ch or "\ufffd" for h in run)
    return re.search(r"[^\W\d_]{2}", text) is not None or \
        re.fullmatch(r"\([-\u2212\u2013]?[\d.]+,[-\u2212\u2013]?[\d.]+\)", text) is not None


def _in_a_sum(tree: dict) -> set[int]:
    """Fractions with a sign right beside them on the bar's height: "y = 3/4 x". A column of numbers has none there."""
    out = set()
    for node in _walk(tree):
        kids = node.get("c", []) if node["t"] == "row" else []
        for a, b in zip(kids, kids[1:]):
            if "op" in (a["t"], b["t"]):
                out |= {id(a), id(b)}
    return out


def _column_above(page: PageContent, node: dict, used: set[int], in_a_sum: bool) -> list[str]:
    bar = Box(*node["bar"])
    ids = glyph_ids(node)
    if not ids:
        return []
    size = max(page.glyphs[i].size for i in ids)
    top = _top(page, node["n"])
    if top is None:
        return []
    lo, hi = bar.x0 - COLUMN_SIDE * size, bar.x1 + COLUMN_SIDE * size
    for g in page.marks_near(top, top + COLUMN_REACH * size):
        if g.i in used or g.ch not in DIGITS:
            continue
        b = vbox(g)
        if lo <= b.cx <= hi and 0 <= b.y0 - top <= COLUMN_REACH * size and not _under_a_bar(page, b, size) and \
                not (in_a_sum and own_line_above(page, g, bar, max(size, g.size))):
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
    ids = glyph_ids(first)
    size = max((page.glyphs[i].size for i in ids), default=12.0)
    if first["bar"]:
        bar = Box(*first["bar"])
    else:                                              # typed with a slash: the numbers themselves are the line
        bar = vbox(page.glyphs[ids[0]])
        for i in ids[1:]:
            bar = bar.union(vbox(page.glyphs[i]))
    near = page.marks_near(bar.cy - 0.3 * size, bar.cy)
    for g in near:
        if g.i in used or g.i in page.labels or g.ch not in DIGITS:
            continue
        b = vbox(g)
        if b.y0 <= bar.cy <= b.y1 + 0.3 * size and 0 <= bar.x0 - b.x1 <= WHOLE_REACH * size and \
                not _stop_between(near, g, b, bar, size):
            return ["a number just before the fraction may be its whole number (a mixed number)"]
    return []


def _stop_between(near: list, g, b: Box, bar: Box, size: float) -> bool:
    """A full stop between the number and the fraction: "5. 3/7 + 5" is problem 5, never five and three sevenths."""
    for d in near:
        if d.ch != "." or d.i == g.i:
            continue
        c = vbox(d)
        if b.x1 - 0.05 * size <= c.x0 and c.x1 <= bar.x0 + 0.05 * size and abs(d.origin[1] - g.origin[1]) <= 0.1 * size:
            return True
    return False


def _turned_text(page: PageContent, used: set[int]) -> list[str]:
    for i in used:
        a, b, c, d = page.glyphs[i].matrix[:4]
        if not (a > 0 and d > 0 and abs(b) <= TURN * a and abs(c) <= SLANT * d):
            return ["some of this text is turned, upside down or mirrored"]
        if not SQUASH <= d / a <= 1 / SQUASH:
            return ["some of this text is squashed flat or stretched thin, so it may not be readable"]
    return []


UNSURE_WHY = {
    "faint": "some of this text is so pale or see-through that it may not show",
    "cut": "some of this text is cut off by a clip or the page edge, so part of it may not show",
    "layer": "some of this text is in a layer that may be turned off",
    "note": "a note drawn on top of the page sits over some of this text",
    "colour": "some of this text is painted in a colour the reader cannot work out, so it may not show",
    "mask": "some of this text is drawn through a mask or a colour change that may hide it",
    "drawn": "a letter here is drawn by a small picture inside the font that the reader cannot follow",
    "dash": "some of this text is drawn as a dashed outline, so parts of it may not show",
    "band": "some of this text is the same colour as the paint under it, so it may not show",
    "turned": "this font turns or mirrors its letters, so a 6 may show as a 9",
}


def _painted_over(page: PageContent, used: set[int]) -> list[str]:
    out = []
    if used & page.covered:
        out.append("a shape or picture is painted over part of this, so some of it may be hidden")
    whys = sorted({page.unsure[i] for i in used if i in page.unsure})
    return out + [UNSURE_WHY[w] for w in whys]


def _line_wrap(page: PageContent, used: set[int], printed: list[set[int]]) -> list[str]:
    """printed: the marks of each printed line; more than one only for "=" lines put under each other."""
    if len(printed) > 1:
        return _wraps(page, used, printed[0], down=False) + _wraps(page, used, printed[-1], up=False)
    return _wraps(page, used, used)


def _wraps(page: PageContent, used: set[int], own: set[int], up: bool = True, down: bool = True) -> list[str]:
    marks = [page.glyphs[i] for i in own if (page.glyphs[i].ch or "").strip()]
    if not marks:
        return []
    size = max(g.size for g in marks)
    row = _main_row(marks, size)
    first, last = min(marks, key=lambda g: vbox(g).x0), max(marks, key=lambda g: vbox(g).x1)
    first_ch = _end_char(min(row, key=lambda g: vbox(g).x0), first, marks, size, left=True)
    last_ch = _end_char(max(row, key=lambda g: vbox(g).x1), last, marks, size, left=False)
    start = _line_start(page, first, used, size)
    if up and start is not None:
        above = _next_line(page, start, size, up=True, used=used)
        end = _walk_right(page, above, size) if above is not None else None
        if end is not None and (_joins(end.ch, first_ch, marks, _line_marks(page, end, size, used)) or
                                _sentence_goes_on(page, end, start, size)) and \
                not (_room_after(page, end) and _own_problem(page, start, size, set())):
            return ["the math may start on the line above, so this part alone may not be what the page says"]
    if down and _walk_right(page, last, size, skip=used) is last:
        line_start = start if start is not None else _walk_left(page, first, size)
        below = _next_line(page, line_start, size, up=False, used=used)
        if below is not None and (_joins(last_ch, below.ch, marks, _line_marks(page, below, size, used)) or
                                  _sentence_goes_on(page, last, below, size)) and \
                not (_room_after(page, last) and _own_problem(page, below, size, used)):
            return ["the math may go on to the next line, so this part alone may not be what the page says"]
    return []


def _own_problem(page: PageContent, start, size: float, used: set[int]) -> bool:
    """After "6 - 15 =" with room to write (blank paper or a drawn answer line), the next line is the next problem when it
    starts with a problem number ("2) Complete the table") or has room to write after an "=" of its own ("-6 - 15 =",
    "F0 + F1 + F2 = ____"). A line with no "=" ("5") or a
    plain "c + d = 4" may be the rest of the math."""
    if start.ch == "=":
        return False
    if start.i in page.labels:
        return True
    return any(_room_after(page, h) for h in _line_marks(page, start, size, used) if h is not start and h.ch == "=")


def _room_after(page: PageContent, g) -> bool:
    """An "=" with a place to write after it: blank paper ("8 + 11 =") or a drawn answer line ("F0 + F1 = ____")."""
    return g.i in page.open_signs or g.i in page.answer_signs


def _end_char(on_row, outer, marks: list, size: float, left: bool) -> str:
    """The sign or letter at one end of the math, or "a" when that end is a fraction or other stacked part."""
    gap = vbox(on_row).x0 - vbox(outer).x0 if left else vbox(outer).x1 - vbox(on_row).x1
    b = vbox(on_row)
    stacked = any(g is not on_row and min(b.x1, vbox(g).x1) - max(b.x0, vbox(g).x0) > 0.2 * size
                  and abs(g.origin[1] - on_row.origin[1]) > 0.3 * size for g in marks)
    return (on_row.ch or "a") if gap <= 0.3 * size and not stacked else "a"


def _main_row(marks: list, size: float) -> list:
    """The marks on the baseline most of them share: a fraction's top and bottom and a power are left out."""
    def on(y):
        return [g for g in marks if abs(g.origin[1] - y) <= 0.1 * size]
    return max((on(g.origin[1]) for g in marks), key=len)


def _line_marks(page: PageContent, g, size: float, used: set[int]) -> list:
    return [h for h in _ink(page, g, size) if h.i not in used and _same_line(g, h, size)]


def _sentence_goes_on(page: PageContent, end, start, size: float) -> bool:
    """"they said the value is n + 5" and "- 3 here" below it: a sentence broken in the middle of its math. end is the last mark of the
    upper line, start the first one of the lower line. Without words on either line they are two sums under each other."""
    upper, lower = _phrase(page, end, size, -1), _phrase(page, start, size, 1)      # an explanation in a second column is no sentence
    if not (_has_word(upper, size) or _has_word(lower, size)) or len(lower) < 2 or not upper:
        return False
    if not (end.ch or "").isalnum() and end.ch not in (")", "]") or (end.ch or "").isalpha() and _in_a_word(upper, end, size):
        return False
    if abs(vbox(upper[0]).x0 - vbox(lower[0]).x0) > 2 * size:
        return False                                       # the upper line's words begin somewhere else
    rest = [h for h in lower if vbox(h).x0 > vbox(start).x0]
    if not rest:
        return False
    if start.ch in AMBIGUOUS:
        loose = vbox(rest[0]).x0 - vbox(start).x1 >= LOOSE_SIGN * size
        return (start.ch == "+" or loose) and (rest[0].ch in "([$." or rest[0].ch.isdigit() or rest[0].ch.isalpha() and not _in_a_word(lower, rest[0], size))
    if start.ch in ("(", "["):
        inside = []
        for h in rest:
            if h.ch in (")", "]"):
                break
            inside.append(h)
        return any(h.ch in CARRY_SIGNS for h in inside[1:]) and not _has_word(inside, size)
    return False


def _phrase(page: PageContent, g, size: float, way: int) -> list:
    """The marks printed on from g to one side with no wide space, from left to right."""
    row = sorted((h for h in _ink(page, g, size) if _same_line(g, h, size) and h.ch.strip() and way * (vbox(h).cx - vbox(g).cx) >= 0),
                 key=lambda h: way * vbox(h).cx)
    out = row[:1]
    for h in row[1:]:
        if (vbox(h).x0 - vbox(out[-1]).x1 if way > 0 else vbox(out[-1]).x0 - vbox(h).x1) > PHRASE_GAP * size:
            break
        out.append(h)
    return out[::way]


def _in_a_word(row: list, g, size: float) -> bool:
    """A letter with another letter right beside it."""
    return any(h is not g and h.ch.isalpha() and -0.3 * size <= max(vbox(h).x0 - vbox(g).x1, vbox(g).x0 - vbox(h).x1) <= WORD_SPACE * size for h in row)


def _has_word(row: list, size: float) -> bool:
    """Three letters in a row."""
    run = 0
    for a, b in zip([None, *row], row):
        run = 0 if not b.ch.isalpha() else run + 1 if a is not None and vbox(b).x0 - vbox(a).x1 <= WORD_SPACE * size else 1
        if run >= 3:
            return True
    return False


def _joins(end: str | None, start: str | None, expr: list, other: list) -> bool:
    """Does a line ending in end run on into a line starting with start? A plus or minus at the start may just be a
    sign ("-2x + y = -6" under "x + 2y = 8"), so then it counts only if the two parts make one equation together."""
    end, start = end or "a", start or "a"
    if end in CARRY_SIGNS:
        return True
    if start in AMBIGUOUS and (end.isalnum() or end in ")]"):
        return sum((g.ch or "") in RELATION_MARKS for g in expr + other) == 1
    return start in CARRY_SIGNS and start not in AMBIGUOUS


def _ink(page: PageContent, near, up: float, down: float | None = None) -> list:
    """The readable marks from down below mark near to up above it (points; the same both ways when not given)."""
    y = near.origin[1]
    return [g for g in page.marks_near(y - (up if down is None else down), y + up) if g.ch]


def _same_line(g, h, size: float) -> bool:
    return abs(g.origin[1] - h.origin[1]) <= 0.3 * size


def _walk_left(page: PageContent, g, size: float):
    """The first mark of g's printed line: step left while the next mark is closer than LINE_GAP."""
    line = sorted((h for h in _ink(page, g, size) if _same_line(g, h, size) and vbox(h).x1 <= vbox(g).x1), key=lambda h: -vbox(h).x0)
    cur = g
    for h in line:
        if h is cur:
            continue
        if vbox(cur).x0 - vbox(h).x1 > LINE_GAP * size:
            break
        if vbox(h).x0 < vbox(cur).x0:
            cur = h
    return cur


def _walk_right(page: PageContent, g, size: float, skip: set[int] = frozenset()):
    """The last mark of g's printed line (marks in skip are passed over but still join the line)."""
    line = sorted((h for h in _ink(page, g, size) if _same_line(g, h, size) and vbox(h).x0 >= vbox(g).x0), key=lambda h: vbox(h).x0)
    cur = g
    for h in line:
        if h is cur or vbox(h).x1 <= vbox(cur).x1:
            continue
        if vbox(h).x0 - vbox(cur).x1 > LINE_GAP * size:
            break
        cur = h
    return cur


def _line_start(page: PageContent, first, used: set[int], size: float):
    """first itself when nothing printed sits to its left on the same line, else None."""
    start = _walk_left(page, first, size)
    return first if start is first or start.i in used else None


def _next_line(page: PageContent, start, size: float, up: bool, used: set[int]):
    """The first mark of the printed line just above or below, if it begins near the same left edge."""
    lo, hi = LINE_ABOVE
    y = start.origin[1]
    near = [h for h in _ink(page, start, hi * size) if h.i not in used and lo * size <= ((h.origin[1] - y) if up else (y - h.origin[1])) <= hi * size
            and abs(vbox(h).x0 - vbox(start).x0) <= 2 * size]
    if not near:
        return None
    row_y = min(near, key=lambda h: abs(h.origin[1] - y)).origin[1]
    row = [h for h in near if abs(h.origin[1] - row_y) <= 0.3 * size]
    return _walk_left(page, min(row, key=lambda h: vbox(h).x0), size)
