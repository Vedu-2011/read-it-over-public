"""List labels: the "4)" in "4) y = 3x - 7" and the "Problem 1 -" in "Problem 1 - 6378 / 1737 = 3.7" are not math.

Real worksheets number their problems, and a number printed right before the math reads like part of it: "10  y(x) = ..."
came out as "ten y of x". This file finds those labels by position only. There are two answers:

- sure: the label is taken out before any math is put together, so the problem itself can be read.
- maybe: it could be a label or a real number ("2  (x + 3)"). It is still read, but the reading becomes "can't tell".

A label is only ever looked for at the start of a printed line or column: nothing within LINE_GAP to its left.
"""
from __future__ import annotations

import re

LINE_GAP = 1.5      # nothing printed this close to the left (em): the start of a line or a column
TOUCH = 0.15        # a bracket or point this close to the number belongs to it (em)
NEAR_LINE = 0.35    # how far above and below its own box a number is looked at for a fraction bar or a neighbour (em)
NEAR_BAR = 0.7      # the same for a fraction bar over or under it, when the bar is at most LONG_BAR long (em)
LONG_BAR = 10.0
ROW_GAP = 0.5       # space before the second and later labels along one line (em)
WIDE = 0.25         # a gap wider than a normal word space before a letter or bracket (em)
UNEVEN = 0.2        # space before a dash and after it differ by more than this (em): not a minus between two numbers
SAME_LEFT = 0.6     # labels of one list start or end within this of each other (em)
LINE_ABOVE = (0.8, 2.6)
LAST_LETTER = 12    # labels a) to l)
DOT_GAP = 0.18      # the space after "19." (em); a decimal point has none
APART = 0.6         # a gap this wide (em) is no longer the space inside a product like "2 (x + 3)"
LABEL_WORDS = {"problem", "problems", "question", "exercise", "example", "step", "part", "task", "activity", "item", "q",
               "ex", "case", "page", "figure", "table", "section", "chapter", "lesson", "unit", "grade", "day"}
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}
DASHES = {"-", "\u2013", "\u2014", "\u2212", "\u2010"}
JOINS = set("+=<>\u2264\u2265\u2260\u00d7\u00f7*/\u00b7\u22c5^!%,.:")
OPEN, CLOSE = "([{", ")]}"


def find_labels(pt) -> tuple[set[int], dict[int, str]]:
    """(token numbers that are surely list labels, token number -> why it may be one)."""
    toks = pt.tokens
    on_roots = {i for r in pt.pm.atoms if pt.pm.g(r).ch == "\u221a" for i in pt.pm.root_index(r)}
    starts = [k for k in range(len(toks)) if _starts_line(pt, k) and toks[k].glyphs[0] not in on_roots]     # the 3 of a cube root
    seen = {k: v for k in starts if (v := _value(toks[k].text)) is not None}
    seen.update({pt.right[k][0]: v for k in starts if toks[k].text == "(" and pt.right[k]
                 and (v := _value(toks[pt.right[k][0]].text)) is not None})
    sure: set[int] = set()
    maybe: dict[int, str] = {}
    for k in starts:
        _bracket_label(pt, k, seen, sure, maybe)
        _dot_label(pt, k, seen, sure)
        _bare_label(pt, k, seen, sure, maybe)
        _dash_bullet(pt, k, maybe)
    for k in starts:
        _before_a_plus(pt, k, seen, sure)
    sure |= _labels_in_a_row(pt)
    for k, t in enumerate(toks):
        if t.text.lower() in LABEL_WORDS and t.text[0].isupper():
            _word_label(pt, k, sure, maybe)
    return sure, {k: why for k, why in maybe.items() if k not in sure}


def take_out(pt, sure: set[int]) -> None:
    """Cut the rows at the labels, so nothing grows over them."""
    for chains in (pt.left, pt.right):
        for k, chain in enumerate(chains):
            at = next((q for q, j in enumerate(chain) if j in sure), None)
            if at is not None:
                chains[k] = chain[:at]


def _gap(a, b) -> float:
    return (b.box.x0 - a.box.x1) / max(a.size, 0.1)


def _level(a, b) -> bool:
    return abs(a.base - b.base) <= 0.15 * max(a.size, b.size)


def _starts_line(pt, k: int) -> bool:
    """Nothing is printed just left of token k, not even higher or lower (the parts of a fraction are no line starts),
    and no fraction bar runs over it, under it or into it."""
    t = pt.tokens[k]
    chain = pt.left[k]
    if chain and _gap(pt.tokens[chain[0]], t) <= LINE_GAP:
        return False
    lo, hi, far = t.box.y0 - NEAR_LINE * t.size, t.box.y1 + NEAR_LINE * t.size, t.box.x0 - LINE_GAP * t.size
    for j in pt._window(lo - t.size, hi + t.size):
        o = pt.tokens[j]
        if j != k and o.box.y0 < hi and o.box.y1 > lo and far < o.box.x1 <= t.box.x0 + 0.12 * t.size and \
                o.box.x0 < t.box.x0 - 0.12 * t.size:
            return False
    lo, hi = t.box.y0 - NEAR_BAR * t.size, t.box.y1 + NEAR_BAR * t.size
    return not any(b.y0 < hi and b.y1 > lo and b.x0 < t.box.x1 and b.x1 > far and b.x1 - b.x0 <= LONG_BAR * t.size
                   for b in pt.bars)


def _value(text: str) -> tuple[str, int] | None:
    """What a label counts: ("n", 12), ("a", 3) for c. A lone i, v or x counts as a letter."""
    if text.isdigit() and text.isascii() and len(text) <= 3:
        return "n", int(text)
    if len(text) == 1 and text.isascii() and text.isalpha():
        return "a" if text.islower() else "A", ord(text.lower()) - 96
    if text in ROMAN:
        return "r", ROMAN[text]
    return None


def _in_a_list(pt, k: int, seen: dict[int, tuple[str, int]], bracketed: bool = False) -> bool:
    """The page has the next or the previous label of the same list in the same column. bracketed: that label must be
    typed with its bracket ("8)"), which nothing but a label is; two or three columns of problems may then skip some."""
    t, (kind, n) = pt.tokens[k], seen[k]
    if kind in "aA" and n > LAST_LETTER:
        return False                                              # x and y in a column are more likely variables
    for j, (other, m) in seen.items():
        o = pt.tokens[j]
        if j == k or other != kind or not 1 <= abs(m - n) <= (3 if bracketed else 1) or \
                abs(o.size - t.size) > 0.1 * t.size or _level(o, t):
            continue
        if bracketed and not (pt.right[j] and pt.tokens[pt.right[j][0]].text == ")" and
                              _gap(o, pt.tokens[pt.right[j][0]]) <= TOUCH):
            continue
        if min(abs(o.box.x0 - t.box.x0), abs(o.box.x1 - t.box.x1)) <= SAME_LEFT * t.size and (m < n) == (o.base > t.base):
            return True
    return False


def _bracket_left_open(pt, k: int) -> bool:
    """An open bracket earlier on this line or on the line above is still waiting, so ")" may be its partner."""
    toks, t = pt.tokens, pt.tokens[k]
    marks = [j for j in range(len(toks)) if toks[j].text in OPEN or toks[j].text in CLOSE]
    here = [j for j in marks if _level(toks[j], t) and toks[j].box.x1 <= t.box.x0]
    above = [j for j in marks if LINE_ABOVE[0] * t.size <= toks[j].base - t.base <= LINE_ABOVE[1] * t.size]
    for line in (here, above):
        depth = 0
        for j in sorted(line, key=lambda j: toks[j].box.x0):
            text = toks[j].text
            depth = depth + 1 if text in OPEN else max(0, depth - 1) if text in CLOSE else depth
        if depth:
            return True
    return False


def _bracket_label(pt, k: int, seen, sure: set[int], maybe: dict[int, str]) -> None:
    """"4)", "b)", "iv)" and "(2)" at the start of a line."""
    toks, chain = pt.tokens, pt.right[k]
    if toks[k].text == "(":
        if len(chain) < 3 or chain[0] not in seen or toks[chain[1]].text != ")":
            return
        _open, number, close, then = k, *chain[:3]
        if _gap(toks[number], toks[close]) > TOUCH or _gap(toks[_open], toks[number]) > TOUCH:
            return
        if toks[then].text in JOINS or _gap(toks[close], toks[then]) < TOUCH and not _in_a_list(pt, number, seen):
            return                                                # "(2)(3) = 6" and "(2)x" are products
        if _in_a_list(pt, number, seen) and _gap(toks[close], toks[then]) >= WIDE:
            sure.update((_open, number, close))
        else:
            maybe[number] = "the number in brackets at the start of the line may be a list label"
        return
    if k not in seen or not chain or toks[chain[0]].text != ")" or _gap(toks[k], toks[chain[0]]) > TOUCH:
        return
    if len(chain) > 1 and toks[chain[1]].text in JOINS or _bracket_left_open(pt, k):
        return
    sure.update((k, chain[0]))


def _before_a_plus(pt, k: int, seen, sure: set[int]) -> None:
    """"e)  + 2 - 3": "e)" and then a plus could be the end of "(a + e) + 2", so two more labels of the same column
    ("a)", "b)") have to stand right above or below it."""
    toks, chain = pt.tokens, pt.right[k]
    if k in sure or k not in seen or len(chain) < 2 or toks[chain[0]].text != ")" or toks[chain[1]].text != "+" or \
            _gap(toks[k], toks[chain[0]]) > TOUCH or _gap(toks[chain[0]], toks[chain[1]]) < APART or _bracket_left_open(pt, k):
        return
    t = toks[k]
    column = [j for j in seen if j != k and pt.right[j] and toks[pt.right[j][0]].text == ")" and
              _gap(toks[j], toks[pt.right[j][0]]) <= TOUCH and abs(toks[j].size - t.size) <= 0.1 * t.size and
              min(abs(toks[j].box.x0 - t.box.x0), abs(toks[j].box.x1 - t.box.x1)) <= SAME_LEFT * t.size]
    if len(column) >= 2:
        sure.update((k, chain[0]))


def _dot_label(pt, k: int, seen, sure: set[int]) -> None:
    """"19. r + t" and "b. 3x": a number or letter, a point, then a space. A point with a digit behind it could be a
    decimal typed with a loose space ("92. 875"), so that one also needs its list ("18." or "20." in the column)."""
    toks, chain = pt.tokens, pt.right[k]
    if k not in seen or len(chain) < 1 or toks[chain[0]].text != "." or _gap(toks[k], toks[chain[0]]) > TOUCH:
        return
    then = toks[chain[1]] if len(chain) > 1 else None
    if then is not None and (_gap(toks[chain[0]], then) < DOT_GAP or then.text in JOINS or
                             then.text[0].isdigit() and not _in_a_list(pt, k, seen)):
        return
    sure.update((k, chain[0]))


def _bare_label(pt, k: int, seen, sure: set[int], maybe: dict[int, str]) -> None:
    """"10  y(x) = ..." and "4  -3x = 12": a number or a letter alone at the start of a line, then a wide gap."""
    toks, chain = pt.tokens, pt.right[k]
    if k not in seen or not chain:
        return
    t, then = toks[k], toks[chain[0]]
    gap = _gap(t, then)
    if gap < WIDE or then.text in JOINS:
        return
    beside = _fraction_beside(pt, k)
    if beside is not None or not _level(t, then):                 # "5 3/4": a mixed number, or number 5 and then 3/4 + 1/2
        if (gap if beside is None else beside) >= APART:
            maybe[k] = f"{t.text!r} stands apart at the start of the line, so it may be a list label"
        return
    if then.text in DASHES:
        after = _gap(then, toks[chain[1]]) if len(chain) > 1 else 0.0
        if abs(gap - after) <= UNEVEN:
            return
    elif not t.text.isdigit() and then.text.isalpha() and len(then.text) > 1:
        return                                                    # "a cat": a word, not a label
    if gap >= APART and _in_a_list(pt, k, seen) or _in_a_list(pt, k, seen, bracketed=True):
        sure.add(k)
    elif not (t.text.isdigit() and then.text.isalpha() and len(then.text) > 1):       # "12 cm", "3 apples"
        maybe[k] = f"{t.text!r} stands apart at the start of the line, so it may be a list label"


def _fraction_beside(pt, k: int) -> float | None:
    """The gap (em) to a fraction bar that comes right after token k, before anything else on its line."""
    t, chain = pt.tokens[k], pt.right[k]
    lo, hi = t.box.y0 - NEAR_LINE * t.size, t.box.y1 + NEAR_LINE * t.size
    first = min((b.x0 for b in pt.bars if b.y0 < hi and b.y1 > lo and b.x0 >= t.box.x1 - 0.12 * t.size), default=None)
    if first is None or chain and pt.tokens[chain[0]].box.x1 <= first:
        return None
    return (first - t.box.x1) / max(t.size, 0.1)


def _labels_in_a_row(pt) -> set[int]:
    """"1. 5 + 3 =    2. 6 - 2 =    3. 7 + 1 =" and "(a) x = 3   (b) x = 4": labels that count up along one line.
    The first one starts the line, the others have a space of ROW_GAP before them, and each has something after it."""
    toks, sure = pt.tokens, set()
    found: dict[int, tuple[str, str, int, list[int], int]] = {}       # first token -> mark, kind, value, tokens, next token
    for k, t in enumerate(toks):
        chain = pt.right[k]
        if t.text == "(" and len(chain) > 2 and toks[chain[1]].text == ")" and _gap(t, toks[chain[0]]) <= TOUCH:
            number, close, then, mark = chain[0], chain[1], chain[2], "()"
        elif len(chain) > 1 and toks[chain[0]].text in (")", "."):
            number, close, then, mark = k, chain[0], chain[1], toks[chain[0]].text
        else:
            continue
        value = _value(toks[number].text)
        if value is None or value[0] in "aA" and value[1] > LAST_LETTER or _gap(toks[number], toks[close]) > TOUCH or \
                _gap(toks[close], toks[then]) < DOT_GAP or toks[then].text in JOINS or mark == ")" and _bracket_left_open(pt, k):
            continue
        if pt.left[k] and _gap(toks[pt.left[k][0]], t) < ROW_GAP:
            continue
        found[k] = (mark, *value, [k, number, close] if mark == "()" else [k, close], then)
    for k, (mark, kind, n, own, then) in found.items():
        if not _starts_line(pt, k):
            continue
        row, last = list(own), then
        for j in sorted((j for j in found if toks[j].box.x0 > toks[k].box.x1 and _level(toks[j], toks[k])), key=lambda j: toks[j].box.x0):
            if found[j][:3] != (mark, kind, n + 1) or j == last:
                break
            n, last = n + 1, found[j][4]
            row += found[j][3]
        if len(row) > len(own):
            sure.update(row)
    return sure


def _dash_bullet(pt, k: int, maybe: dict[int, str]) -> None:
    """"- 3x + 2" at the start of a line: a minus sign touches its number, a bullet does not."""
    toks, chain = pt.tokens, pt.right[k]
    if toks[k].text in DASHES and chain and _gap(toks[k], toks[chain[0]]) >= UNEVEN:
        maybe[k] = "the dash at the start of the line stands apart, so it may be a bullet"


def _word_label(pt, k: int, sure: set[int], maybe: dict[int, str]) -> None:
    """"Problem 1 -", "Example 3:" and "Step 2" in front of the math."""
    toks, chain = pt.tokens, list(pt.right[k])
    if chain and toks[chain[0]].text in (".", "#"):
        chain.pop(0)                                              # "Ex. 3"
    if not chain or not re.fullmatch(r"\d{1,3}[a-z]?|[A-Za-z]", toks[chain[0]].text) or \
            _gap(toks[k], toks[chain[0]]) > 1.0:
        return
    word, small = toks[k], toks[chain[0]]
    if len(word.text) == 1 and small.size <= 0.8 * word.size and small.base < word.base - 0.05 * word.size:
        return                                                    # a small lowered number: the first quartile, not question 1
    number, rest = chain[0], chain[1:]
    if not rest:
        sure.add(number)
        return
    mark, gap = toks[rest[0]], _gap(toks[number], toks[rest[0]])
    if mark.text in DASHES:
        after = _gap(mark, toks[rest[1]]) if len(rest) > 1 else 9.0
        if after - gap > UNEVEN:
            sure.update((number, rest[0]))
        else:
            maybe[number] = "the number after a word like Problem may be its label"
    elif mark.text in (")", ".", ":"):
        sure.update((number, rest[0]))
    elif mark.text in JOINS:
        maybe[number] = "the number after a word like Problem may be its label"
    elif gap >= APART:
        sure.add(number)
    elif gap >= 0.15:
        maybe[number] = "the number after a word like Problem may be its label"
