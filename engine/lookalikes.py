"""Marks typed for something other than math that the reader would still read as sure math. Found by building pages the
way Word, Google Docs and LaTeX store them. Each check only lowers a reading to cant_tell; none changes what is read.

- A point or a pair in brackets with a space after its comma: "(2, 500)" in LaTeX is not "two thousand five hundred".
- A raised dot typed tight between two whole numbers on the main line: "0\u00b75" is a decimal point in British books,
  not "0 times 5". (Inside a fraction or a power LaTeX sets its times dot tight, and "0.03\u00b77" has its point.)
- An en dash typed tight between two numbers: "3\u20135" is a range ("3 to 5"), not "3 minus 5".
- A small raised 1 right after a number ("In 2019\u00b9", "365\u00b9 days") is a footnote mark, not a power; so is a raised
  digit on a number of three or more digits with a sentence going on right after it. "10\u00b9" in a table of powers of
  ten and "3\u00b2 means" stay sure.
- Long division set in a table with no bracket: the divisor stands left of the line, on the dividend's baseline, so
  "21" over a line over "84" is not the fraction 21/84.
- An answer choice's letter glued onto the math before it: "A. 3 + 4 B. 5 + 3" is not "three plus four b", and
  "3 + 4 (B) 5 + 3" is not one product. The letter stands a space after a number, then its own "." or ")" or the
  next choice's number comes.
- A number left out as a maybe problem number right before a reading that starts with a blank or a sign: in
  "8 ___ 2 = 4" the 8 may be part of the problem ("8 divided by 2"), so "blank two equals four" is not sure.
"""
from __future__ import annotations

from .glyphs import PageContent
from .rules import DIGITS, vbox
from .tree import children, glyph_ids

COMMA_SPACE = 0.08    # a gap after a comma wider than this (em) beyond the comma's own width is a typed space
TIGHT = 0.1           # a sign this close (em) to the marks on both sides was typed with no spaces around it
RAISED_DOTS = frozenset("\u00b7\u2219")
EN_DASH = "\u2013"
WORD_AFTER = 0.5      # a word starting this close (em) after a raised digit carries the sentence on past it
DIVISOR_REACH = 2.5   # a divisor stands this close (em) left of a long division line
BASELINE = 0.3        # marks on one baseline sit this close (em) in height
OPEN, CLOSE = frozenset("(["), frozenset(")]")
MINUS = frozenset("-\u2212\u2013")
SPACE = 0.15         # a gap this wide (em) between two marks is a typed space
LABEL_MARKS = frozenset(".):")
LABEL_REACH = 4.0     # a maybe problem number this close (em) before the reading may belong to it
NEEDS_LEFT = frozenset("=+\u00d7\u00f7\u00b7*/<>\u2264\u2265")   # signs that need a number on their left


def lookalikes(page: PageContent, tree: dict, used: set[int]) -> list[str]:
    out: list[str] = []
    for node in _main_rows(tree):
        out += _tight_sign(page, node["c"])
        out += _choice_letter(page, node["c"], used)
    for node in _walk(tree):
        if node["t"] == "row":
            out += _pair_as_number(page, node["c"])
        elif node["t"] == "frac" and node["bar"]:
            out += _long_division(page, node, used)
    out += _footnote_mark(page, tree, used)
    out += _label_left_out(page, tree, used)
    return sorted(set(out), key=out.index)


def _walk(node: dict):
    yield node
    for c in children(node):
        yield from _walk(c)


def _main_rows(node: dict):
    """The rows on the printed line itself, not inside a fraction, power, index or root."""
    if node["t"] == "row":
        yield node
        for c in node["c"]:
            if c["t"] == "row":
                yield from _main_rows(c)


def _size(page: PageContent, ids: list[int]) -> float:
    return max((page.glyphs[i].size for i in ids), default=0.0)


def _gap(page: PageContent, a: int, b: int) -> float:
    return vbox(page.glyphs[b]).x0 - vbox(page.glyphs[a]).x1


def _pair_as_number(page: PageContent, kids: list[dict]) -> list[str]:
    """"(2, 500)": the whole inside of a bracket pair is one number whose comma has a typed space after it."""
    for k, node in enumerate(kids):
        if node["t"] != "num" or "," not in node["v"] or k == 0 or k + 1 >= len(kids):
            continue
        before = k - 1 - (kids[k - 1]["t"] == "op" and kids[k - 1]["v"] in MINUS)
        if before < 0 or not (kids[before]["t"] == "op" and kids[before]["v"] in OPEN):
            continue
        if not (kids[k + 1]["t"] == "op" and kids[k + 1]["v"] in CLOSE):
            continue
        g = node["g"]
        for a, b in zip(g, g[1:]):
            ga = page.glyphs[a]
            if ga.ch == "," and ga.size > 0 and _gap(page, a, b) > COMMA_SPACE * ga.size:
                return [f"{node['v']} in brackets has a space after its comma, so it may be a point or a pair of numbers"]
    return []


def _tight_sign(page: PageContent, kids: list[dict]) -> list[str]:
    """A raised dot or an en dash between two numbers with no space on either side."""
    for a, op, b in zip(kids, kids[1:], kids[2:]):
        if a["t"] != "num" or b["t"] != "num" or op["t"] != "op" or len(op["g"]) != 1:
            continue
        if page.glyphs[op["g"][0]].ch in RAISED_DOTS and "." in a["v"] + b["v"]:
            continue                                   # "0.03\u00b77": the decimal point is already there
        i = op["g"][0]
        ch = page.glyphs[i].ch
        if ch not in RAISED_DOTS and ch != EN_DASH:
            continue
        size = _size(page, a["g"] + op["g"] + b["g"])
        left, right = a["g"][-1], b["g"][0]
        if size <= 0 or not (left + 1 == i == right - 1):
            continue
        if _gap(page, left, i) <= TIGHT * size and _gap(page, i, right) <= TIGHT * size:
            if ch == EN_DASH:
                return [f"the dash in {a['v']}\u2013{b['v']} has no space around it, so it may mean a range, not minus"]
            return [f"the raised dot in {a['v']}\u00b7{b['v']} has no space around it, so it may be a decimal point"]
    return []


def _footnote_mark(page: PageContent, tree: dict, used: set[int]) -> list[str]:
    """A number with one small raised digit, alone in the reading, in a sentence that goes on right after it."""
    node = tree["c"][0] if tree["t"] == "row" and len(tree["c"]) == 1 else tree
    if node["t"] != "sup" or node["b"]["t"] != "num" or node["e"]["t"] != "num" or len(node["e"]["g"]) != 1:
        return []
    mark = page.glyphs[node["e"]["g"][0]]
    base = page.glyphs[node["b"]["g"][-1]]
    plain = node["b"]["v"].replace(",", "")
    if plain.strip("0") == "1":
        return []                                      # 10, 100, 1000: a table of powers of ten
    if mark.ch == "1":
        return ["a small raised 1 after a number is more often a footnote mark than a power of one"]
    if len(plain) < 3:
        return []
    size = base.size
    after = sorted((h for h in page.marks_near(base.origin[1], base.origin[1] + size)
                    if h.i not in used and h.ch and h.ch.strip() and abs(h.origin[1] - base.origin[1]) <= BASELINE * size
                    and vbox(h).x0 >= vbox(mark).x1 - 0.05 * size), key=lambda h: vbox(h).x0)
    if len(after) >= 2 and after[0].ch.isalpha() and after[1].ch.isalpha() and \
            vbox(after[0]).x0 - vbox(mark).x1 <= WORD_AFTER * size and vbox(after[1]).x0 - vbox(after[0]).x1 <= 0.2 * size:
        return ["a sentence goes on right after the small raised digit, so it may be a footnote mark, not a power"]
    return []


def _long_division(page: PageContent, node: dict, used: set[int]) -> list[str]:
    """A digit outside the reading on the bottom number's baseline, just left of the line, with nothing between."""
    bar = node["bar"]
    bottom = node["d"]
    ids = [i for i in glyph_ids(bottom) if (page.glyphs[i].ch or "") in DIGITS]
    if not ids:
        return []
    size = _size(page, ids)
    y = page.glyphs[ids[0]].origin[1]
    left = min(vbox(page.glyphs[i]).x0 for i in ids)
    edge = min(bar[0], left)
    row = [h for h in page.marks_near(y, y + size) if h.ch and h.ch.strip() and abs(h.origin[1] - y) <= BASELINE * size
           and vbox(h).x1 <= edge + 0.05 * size and edge - vbox(h).x1 <= DIVISOR_REACH * size]
    if not row:
        return []
    near = max(row, key=lambda h: vbox(h).x1)
    if near.i in used or near.i in page.labels or near.ch not in DIGITS or _under_a_line(page, near, size):
        return []
    return ["a number stands just left of the line on the bottom number's baseline, so this may be long division"]


def _under_a_line(page: PageContent, g, size: float) -> bool:
    """The digit is the bottom of another fraction drawn beside this one."""
    b = vbox(g)
    return any(ln.visible and ln.kind == "hbar" and ln.bbox[0] <= b.cx <= ln.bbox[2] and 0 <= ln.bbox[1] - b.y1 <= 0.6 * size
               for ln in page.lines)


def _first(node: dict) -> dict:
    while node["t"] == "row" and node["c"]:
        node = node["c"][0]
    return node


def _label_left_out(page: PageContent, tree: dict, used: set[int]) -> list[str]:
    """A maybe problem number just before a reading that starts with a blank or a sign that needs a left side."""
    first = _first(tree)
    starts = (first["t"] == "text" and first["v"] == "blank") or (first["t"] == "op" and first["v"] in NEEDS_LEFT)
    if not starts or not first.get("g") or not page.maybe_labels:
        return []
    g = page.glyphs[first["g"][0]]
    size = g.size
    if size <= 0:
        return []
    x0 = vbox(g).x0
    for i in page.maybe_labels:
        if i in used:
            continue
        h = page.glyphs[i]
        if abs(h.origin[1] - g.origin[1]) <= BASELINE * size and 0 <= x0 - vbox(h).x1 <= LABEL_REACH * size:
            return ["a number that may be a problem number stands right before this, so it may belong to the problem"]
    return []


def _spaced(page: PageContent, a: int, b: int) -> bool:
    size = max(page.glyphs[a].size, page.glyphs[b].size)
    return size > 0 and _gap(page, a, b) >= SPACE * size


def _finished(node: dict) -> bool:
    """A term that can end an answer choice: anything but a sign, or a closing bracket."""
    return node["t"] != "op" or node["v"] in CLOSE


def _letter(node: dict) -> bool:
    return node["t"] == "id" and len(node["v"]) == 1 and node["v"].isalpha() and len(node.get("g", ())) == 1


def _ends(page: PageContent, node: dict) -> tuple[int, int] | None:
    """The leftmost and rightmost marks of a part of the reading."""
    ids = list(glyph_ids(node))
    if not ids:
        return None
    return min(ids, key=lambda i: vbox(page.glyphs[i]).x0), max(ids, key=lambda i: vbox(page.glyphs[i]).x1)


def _apart(page: PageContent, left: dict, right: dict) -> bool:
    a, b = _ends(page, left), _ends(page, right)
    return a is not None and b is not None and _spaced(page, a[1], b[0])


def _is_op(node: dict, signs) -> bool:
    return node["t"] == "op" and node["v"] in signs


def _choice_letter(page: PageContent, kids: list[dict], used: set[int]) -> list[str]:
    """A single letter, bare or in brackets, a space after a finished term: the next choice's label ("B." or "(B)"), an
    answer key's letter ("= 56 (D)"), "T F" or "Y N", or a label like "Q2."."""
    why = ["a letter after a space here may be a label, like the next answer choice B. or (B), or T and F"]
    for k, node in enumerate(kids):
        if node["t"] == "frac" and 2 <= k and k + 1 < len(kids) and _pair_fraction(node) and _is_op(kids[k - 1], OPEN) \
                and _is_op(kids[k + 1], CLOSE) and _finished(kids[k - 2]):
            return why                                       # "= 42 (T/F)" read as t over f
        if not _letter(node) or k == 0:
            continue
        prev, i = kids[k - 1], node["g"][0]
        if _is_op(prev, OPEN):
            if k >= 2 and _finished(kids[k - 2]) and not _function_name(kids, k - 2) and _apart(page, kids[k - 2], prev) and \
                    (_bracket_label(kids, k) or _choice_pair(kids, k)):
                return why                                   # "(B)", "= 42 (T/F)"
            continue
        if not _finished(prev) or not _apart(page, prev, node):
            continue
        rest = kids[k + 1:]
        if not rest:
            if _label_mark_after(page, i, used):
                return why
            continue
        nxt = rest[0]
        if nxt["t"] == "num" and len(rest) == 1 and nxt.get("g") and nxt["g"][0] == i + 1 and \
                _label_mark_after(page, nxt["g"][-1], used):
            return why                                       # "P2." after an equation
        if _finished(nxt) or _is_op(nxt, OPEN) or _is_op(nxt, {"$"}):
            if _apart(page, node, nxt):
                return why
            continue
        if _choice_pair(kids, k):
            return why                                       # "T / F"
    return []


def _pair_fraction(node: dict) -> bool:
    n, d = node["n"], node["d"]
    return _letter(n) and _letter(d) and (n["v"] + d["v"]).upper() in ("TF", "YN")


def _function_name(kids: list[dict], j: int) -> bool:
    """"g (x)", "= e (b)": a lone letter before the bracket is a function or a product; "4n (B)" ends a term."""
    return _letter(kids[j]) and (j == 0 or kids[j - 1]["t"] == "op")


def _bracket_label(kids: list[dict], k: int) -> bool:
    """"(B)" then the next choice or nothing; a sign after it ("1/10 (x) + 3") means the math goes on."""
    if k + 1 >= len(kids) or not _is_op(kids[k + 1], CLOSE):
        return False
    after = kids[k + 2:]
    return not after or _finished(after[0]) or _is_op(after[0], OPEN) or _is_op(after[0], {"$"})


def _choice_pair(kids: list[dict], k: int) -> bool:
    """T/F or Y/N: the letter, a slash, its partner letter, then nothing or a closing bracket."""
    pair = kids[k:k + 3]
    if len(pair) < 3 or not (_letter(pair[0]) and _is_op(pair[1], {"/"}) and _letter(pair[2])):
        return False
    after = kids[k + 3:]
    if after and not (len(after) == 1 and _is_op(after[0], CLOSE)):
        return False
    return (pair[0]["v"] + pair[2]["v"]).upper() in ("TF", "YN")


def _label_mark_after(page: PageContent, i: int, used: set[int]) -> bool:
    """Right after the letter, outside the reading: ".", ")" or ":" (after digits pressed to it, as in "Q2."), then more."""
    g = page.glyphs[i]
    size, y, right = g.size, g.origin[1], vbox(g).x1
    after = sorted((h for h in page.marks_near(y, y + size) if h.i not in used and h.ch and h.ch.strip()
                    and abs(h.origin[1] - y) <= BASELINE * size and vbox(h).x0 >= right - 0.05 * size),
                   key=lambda h: vbox(h).x0)
    k = 0
    while k < len(after) and after[k].ch in DIGITS and vbox(after[k]).x0 - right <= SPACE * size:
        right, k = vbox(after[k]).x1, k + 1
    more = k > 0 or k < len(after) - 1                 # "Q2." is a label even at the end of the line
    return more and k < len(after) and after[k].ch in LABEL_MARKS and vbox(after[k]).x0 - right <= SPACE * size
