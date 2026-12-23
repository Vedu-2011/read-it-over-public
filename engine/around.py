"""What stands right around the math: signs the reader does not know, small marks above or below the line, a bigger fraction,
a long division, a column of sums, and number pairs that are no subtraction. (job 060, reviewer round 9)

The other checks look for signs they know. A page can hold any sign, so these tests ask it the other way round: a mark right
beside the math that nobody has used and nobody can explain makes the reading "can't tell". None of them changes what is read.
"""
from __future__ import annotations

import re
import unicodedata

from .glyphs import PageContent
from .tree import OP_CANON, children, glyph_ids, printed_lines

BESIDE = 0.5          # a small raised or lowered mark this close to the end of the math belongs to it, em
SMALLER = 0.93        # ... when it is at most this large next to the math
OFF_LINE = 0.12       # ... and stands at least this far off the writing line, em
FAR_SIDE = 0.7        # the other half of a bigger fraction stands at most this far from its bar, em
NEAR_SIDE = 1.0       # ... and the fraction that was read at most this far, em
WORK_BELOW = 14.0     # the working of a long division runs at most this far below its line, em
OVERHANG = 1.2        # a fraction bar is at most this much longer than its longer half, em
CENTRED = 0.6         # both halves of a fraction stand in the middle of the bar, give or take this much, em
TOUCHES = 0.2         # the ")" of a long division stands this close to the end of its bar, em
TIGHT = 0.15          # a hyphen with no more room than this around it is typed without spaces, em
MIXED_RISE = 0.5      # the bar of "2 1/2" is no higher than this above the writing line, em
NEAR_WORD = 1.3       # the next word on the line is at most this far away, em
MINUS = set("-\u2010\u2011\u2212\u2013")
RELATIONS = set("=<>\u2264\u2265\u2260\u2248")
SUM_SIGNS = set("+-\u2212\u2013\u00d7")
# Signs that lead into a sum or list and are never part of one: bullets, arrows, ticks, "therefore".
LEADS = set("\u2022\u25cf\u25cb\u25e6\u25aa\u25ab\u25a0\u25a1\u25fb\u25fc\u2610\u2611\u25ef\u27a2\u27a4\u25ba\u25b6\u2713\u2714\u21d2\u27f9\u21d4\u2234\u2235"
            "\u2605\u2606\u2756\u25c6\u25c7\u279c\u2794\u2192\u00a9\u00ae\u00a7\u00b6$%\u00b0")
JOINS = set("+-\u2212\u00d7\u00f7=<>\u2264\u2265\u2260\u2248")          # signs that need something on their right
# beside.py and check.py already know what to do when one of these is left over next to the math.
KNOWN = set("+-\u2212\u00d7\u00f7=<>\u2264\u2265\u2260\u2248\u221a|~\u22c5\u2219")
OPERATIONS = {"lim", "log", "ln", "lg", "lb", "max", "min", "mod", "gcd", "lcm", "gcf", "hcf", "exp", "det", "sgn", "sign", "arg", "re", "im", "deg",
              "dim", "ker", "sup", "inf", "cis", "erf", "tr", "abs", "sqrt", "cbrt", "floor", "ceil", "round", "trunc", "tg", "ctg", "sen", "nabla"}
_TRIG = re.compile(r"(arc|ar|a)?(sin|cos|tan|sec|csc|cot|cosec|cotan|sinus|cosinus)h?")
GREEK_NAMES = set("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi omega".split())
RAISES = set("\u2211\u220f\u03a3\u03a0\u222b\u22c3\u22c2")      # a sum or product sign: what stands right under or over it is its limit
SHAPES = set("\u25cb\u25ef\u25a1\u25fb\u2610\u25e6\u2022\u25cf\u25aa\u25ab\u25a0\u25fc\u25c7\u25c6\u2606\u2605")      # between two numbers these are a sign, or room for one
DIVISION_SIGNS = {")", "\u27cc", "\u27ef", "|", "\u2320"}
ODD_DASHES = set("\u2012\u2015\ufe63\uff0d")          # other dashes that may stand for a minus
DATES = {"date", "due", "dated", "born", "updated", "revised"}


def unknown_sign(ch: str | None) -> bool:
    """A maths sign, money sign, ready-made fraction or drawing that the reader has no words for."""
    return bool(ch) and ch not in LEADS and ch not in KNOWN and (unicodedata.category(ch[0]) in ("Sm", "Sc", "So", "No") or ch in ODD_DASHES)


def does_something(word: str) -> bool:
    """The name of a function or of a Greek letter, typed as a word: it belongs to the math beside it."""
    low = word.lower()
    return low in OPERATIONS or low in GREEK_NAMES or _TRIG.fullmatch(low) is not None


def around(page: PageContent, tree: dict) -> list[str]:
    used = set(glyph_ids(tree))
    lines = {n["line"] for n in _walk(tree) if "line" in n}
    out: list[str] = []
    printed = printed_lines(tree)
    for part in printed:
        out += _small_marks(page, part, used)
        out += _bigger_fraction(page, part, used, lines) + _limits(page, part, used)
    for node in _walk(tree):
        if node["t"] == "frac" and node["bar"]:
            out += _bigger_fraction(page, node, used, lines) + _long_division(page, node)
        elif node["t"] == "mixed" and node["f"]["bar"]:
            out += _high_fraction(page, node)
        elif node["t"] == "id" and any(unicodedata.category(c) == "Lm" for c in node["v"]):
            out.append(f"{node['v']!r} is a letter that is drawn small and raised or lowered")
        elif node["t"] == "sup" and node["e"]["t"] == "row" and node["e"]["c"][0].get("v") == "[" and node["e"]["c"][-1].get("v") == "]":
            out.append("a raised number in square brackets is the mark of a footnote")
        elif node["t"] == "row":
            out += _hyphen_fraction(page, node)
    if printed:
        out += _column_of_sums(page, printed[-1], used)
    if any(n["t"] == "row" and n["c"][-1]["t"] == "op" and OP_CANON.get(n["c"][-1]["v"], n["c"][-1]["v"]) in JOINS for n in [*printed, *_walk(tree)]):
        out.append("the math ends on a sign with nothing after it, so the rest is missing or the sign is no math")
    return out


def _walk(node: dict):
    yield node
    for c in children(node):
        yield from _walk(c)


def _extent(page: PageContent, node: dict):
    """The box of a part, the size of its largest mark and the level it is written on."""
    from .rules import RADICAL, Box, vbox
    ids = [i for i in glyph_ids(node) if (page.glyphs[i].ch or "").strip()]
    if not ids:
        return None
    boxes = [vbox(page.glyphs[i]) for i in ids]
    size = max([page.glyphs[i].size for i in ids if page.glyphs[i].ch != RADICAL] or [page.glyphs[i].size for i in ids])
    return Box(min(b.x0 for b in boxes), min(b.y0 for b in boxes), max(b.x1 for b in boxes), max(b.y1 for b in boxes)), size


def _small_marks(page: PageContent, part: dict, used: set[int]) -> list[str]:
    """The base of a logarithm, what stands under "lim", the 1 of "y1" in front of a minus: small marks off the line, right beside it."""
    from .beside import writing_level
    from .rules import vbox
    ext = _extent(page, part)
    if ext is None:
        return []
    box, size = ext
    level = writing_level(page, part, size)
    for g in page.marks_near(level - 0.9 * size, level + size):
        if g.i in used or g.i in page.labels or not (g.ch or "").strip() or g.size > SMALLER * size:
            continue
        b, off = vbox(g), g.origin[1] - level
        gap = max(box.x0 - b.x1, b.x0 - box.x1)
        if -0.1 * size <= gap <= BESIDE * size and OFF_LINE * size <= abs(off) and -0.66 * size <= off <= 0.75 * size and (g.ch.isalnum() or unknown_sign(g.ch) or g.ch in MINUS):
            return [f"a small {g.ch!r} above or below the line touches the math and was left out"]
    return []


def _bigger_fraction(page: PageContent, node: dict, used: set[int], lines: set[int]) -> list[str]:
    """A bar over or under this part that no fraction uses, with something in the middle of its other side: only half was read."""
    from .rules import vbox
    ext = _extent(page, node)
    if ext is None:
        return []
    box, size = ext
    reach = (NEAR_SIDE if node["t"] == "frac" else 0.45) * size
    for k, ln in enumerate(page.lines):
        x0, y0, x1, y1 = ln.bbox
        if k in lines or not ln.visible or not _flat(ln) or min(x1, box.x1) - max(x0, box.x0) < 0.5 * min(x1 - x0, box.x1 - box.x0):
            continue
        if node["t"] != "frac" and (x1 - x0 < 0.8 * box.w or _in_a_table(page, ln, size)):
            continue                                       # the bar of a problem next to it, or the border of a table cell
        under = (y0 + y1) / 2 < box.cy
        near = box.y0 - y1 if under else y0 - box.y1
        if not -0.15 * size <= near <= reach:
            continue
        gap = (y1, box.y0) if under else (box.y1, y0)
        if any(g.i not in used and (g.ch or "").strip() and gap[0] < b.cy < gap[1] and x0 <= b.cx <= x1 for g in page.marks_near(*gap) for b in (vbox(g),)):
            continue                                       # another line of writing stands between them
        other = [b for g in page.marks_near(y0 - 1.5 * size, y1 + 1.5 * size) if g.i not in used and (g.ch or "").strip()
                 for b in (vbox(g),) if x0 - 0.1 * size <= b.cx <= x1 + 0.1 * size
                 and -0.15 * size <= (y0 - b.y1 if under else b.y0 - y1) <= FAR_SIDE * size]
        if not other:
            continue
        a, z = min(b.x0 for b in other), max(b.x1 for b in other)
        if x1 - x0 <= max(z - a, box.x1 - box.x0) + OVERHANG * size and abs((a + z) / 2 - (x0 + x1) / 2) <= CENTRED * size \
                and abs(box.cx - (x0 + x1) / 2) <= CENTRED * size:
            return ["another line with something on its other side makes this only half of a bigger fraction"]
    return []


def _limits(page: PageContent, part: dict, used: set[int]) -> list[str]:
    """i = 1 under a sum sign."""
    from .rules import vbox
    ext = _extent(page, part)
    if ext is None:
        return []
    box, size = ext
    for g in page.marks_near(box.y0 - 3 * size, box.y1 + 3 * size):
        if g.ch in RAISES and g.i not in used and g.size >= 1.1 * size:
            b = vbox(g)
            if min(b.x1, box.x1) - max(b.x0, box.x0) > 0.3 * min(b.w, box.w) and max(b.y0 - box.y1, box.y0 - b.y1) <= 0.6 * g.size and not b.y0 < box.cy < b.y1:
                return [f"this stands under or over a {g.ch!r}, so it is only a part of that"]
    return []


def _hyphen_fraction(page: PageContent, row: dict) -> list[str]:
    """"2-1/2" typed without spaces is how many people write two and a half."""
    for a, sign, b in zip(row["c"], row["c"][1:], row["c"][2:]):
        if a["t"] == "num" and a["v"].isdigit() and sign.get("v") in MINUS - {"\u2212"} and b["t"] == "frac" and not b["bar"] and \
                b["n"].get("v", "").isdigit() and b["d"].get("v", "").isdigit() and len(b["n"]["v"]) <= len(b["d"]["v"]) and int(b["n"]["v"]) < int(b["d"]["v"]) \
                and _tight(page, [a, sign, b["n"]], max(page.glyphs[i].size for i in a["g"])):
            return ["a whole number, a hyphen and a fraction with no spaces may be a mixed number"]
    return []


def _in_a_table(page: PageContent, ln, size: float) -> bool:
    """An upright line meets this one: it is a border, not a fraction bar."""
    x0, y0, x1, y1 = ln.bbox
    return any(o.visible and o.kind == "vbar" and x0 - 2 <= (o.bbox[0] + o.bbox[2]) / 2 <= x1 + 2 and o.bbox[1] <= y1 + 2 and o.bbox[3] >= y0 - 2
               for o in page.lines)


def _flat(ln) -> bool:
    """A bar, also the very short one of a tiny fraction, which the reader calls a shape."""
    x0, y0, x1, y1 = ln.bbox
    return ln.kind == "hbar" or ln.kind == "shape" and x1 - x0 >= 2.5 * (y1 - y0)


def _long_division(page: PageContent, node: dict) -> list[str]:
    """4)48 with 12 over the line is a long division: a ")" on the line of the lower number touches the bar's left end."""
    from .rules import Box, vbox
    low = [page.glyphs[i] for i in glyph_ids(node["d"]) if (page.glyphs[i].ch or "").strip()]
    if not low:
        return []
    bar, size = Box(*node["bar"]), max(g.size for g in low)
    level = min(low, key=lambda g: vbox(g).x0).origin[1]
    if _division_sign(page, bar, level, size):
        return ["a ) touches the line from the left, like a long division"]
    for ln in page.lines:                                  # a row of the working: "x - 1", a line, "3x"
        x0, y0, x1, _ = ln.bbox
        if ln.visible and ln.kind == "hbar" and x0 <= bar.cx <= x1 and size <= y0 - bar.y1 <= WORK_BELOW * size and \
                _division_sign(page, Box(*ln.bbox), None, size):
            return ["this stands under a long division, so it may be part of the working"]
    return []


def _division_sign(page: PageContent, bar, level: float | None, size: float) -> bool:
    """A ")" right under the left end of the bar, on the given writing line (or anywhere close under the bar)."""
    from .rules import vbox
    for g in page.marks_near(bar.y0 - 1.6 * size, bar.y1 + 0.3 * size):
        if g.ch in DIVISION_SIGNS and -0.3 * size <= bar.x0 - vbox(g).x1 <= TOUCHES * size and \
                (abs(g.origin[1] - level) <= 0.2 * size if level is not None else 0.5 * size <= bar.y0 - g.origin[1] <= 1.3 * size):
            return True
    return False


def _high_fraction(page: PageContent, node: dict) -> list[str]:
    """In "2 1/2" the bar is level with the middle of the 2. A stacked power stands higher."""
    from .rules import Box
    whole = [page.glyphs[i] for i in glyph_ids(node["w"])]
    size = max(g.size for g in whole)
    if Box(*node["f"]["bar"]).cy - whole[0].origin[1] > MIXED_RISE * size:
        return ["the fraction stands too high beside the number to be sure it is not a power"]
    return []


def _column_of_sums(page: PageContent, part: dict, used: set[int]) -> list[str]:
    """x + 3 with "+ 2x + 1" and a line under it: the first row of a sum written as a column."""
    from .rules import vbox
    ext = _extent(page, part)
    if ext is None or any(n["t"] in ("frac", "mixed") or n["t"] == "op" and n["v"] in RELATIONS for n in (part["c"] if part["t"] == "row" else [part])):
        return []                                          # "4x - 20 = -8" with "+20 +20" under it is an equation being solved
    box, size = ext
    for g in page.marks_near(box.y0 - 2.4 * size, box.y0 - 0.4 * size):
        if g.i in used or g.ch not in SUM_SIGNS:
            continue
        b, level = vbox(g), g.origin[1]
        if not (box.x0 - 3 * size <= b.x0 <= box.x1 and 0.8 * size <= box.y0 - level <= 1.7 * size):
            continue
        row = [vbox(o) for o in page.marks_near(level - 0.2 * size, level + size) if o.i != g.i and abs(o.origin[1] - level) <= OFF_LINE * size and (o.ch or "").strip()]
        if any(-0.1 * size <= b.x0 - o.x1 <= size for o in row) or not any(0 <= o.x0 - b.x1 <= 3 * size for o in row):
            continue                                       # the sign stands in the middle of its row, or alone
        end = b.x1
        for o in sorted(row, key=lambda o: o.x0):          # the row ends under the end of the math; the top of "-1/4" does not
            end = max(end, o.x1) if o.x0 - end <= size else end
        if abs(end - box.x1) > 0.8 * size:
            continue
        for ln in page.lines:
            x0, y0, x1, y1 = ln.bbox
            if ln.visible and ln.kind == "hbar" and -0.8 * size <= (y0 + y1) / 2 - level <= -0.05 * size and x0 <= b.x0 + 0.2 * size and x1 >= box.x1 - 0.5 * size:
                return ["a row that starts with a sign and a line stand under the math, so it is the first row of a column"]
    return []


# ------------------------------------------------------------------ on the printed line itself (called by beside.py)

def signs_beside(near, away: float, second, gap: float) -> list[str]:
    """near: the word next to the math; second: the one after it. An unknown sign right there is part of the math."""
    if near.kind != "other" or away > NEAR_WORD:
        return []
    if unknown_sign(near.text) or near.text in ("\u2192", "\u25a0", "\u25fc", "\u25aa") and second is not None and second.kind == "num" and gap <= NEAR_WORD:
        return [f"the sign {near.text!r} beside the math is one I do not know"]
    if near.text in SHAPES and second is not None and gap <= NEAR_WORD and (second.kind == "num" or second.kind == "word" and len(second.text) == 1 or second.text in ("(", ")")):
        return [f"{near.text!r} stands between the math and something else; it may be a sign, or room for one"]
    return []


def not_a_subtraction(page: PageContent, items: list[dict], before: list, after: list, size: float, safe) -> list[str]:
    """"pp. 12-15", "2026-2027", "5-3-2026", "Topic 5-2": numbers with hyphens that are pages, years, dates and names."""
    unit = items[-1]["v"] if len(items) > 3 and items[-1]["t"] == "text" and items[-1]["g"] else None      # "5-10 cm"
    if unit:
        items = items[:-1]
    if len(items) < 3 or any(n["t"] != ("num" if k % 2 == 0 else "op") for k, n in enumerate(items)):
        return []
    signs = {n["v"] for n in items[1::2]}
    word = next((w for w in before[:3] if w.kind == "word"), None) if not before or before[0].kind == "word" or before[0].text in ".:#" else None
    named = word is not None and word.text.lower() not in safe and (len(word.text) > 1 or word is before[0] and word.text not in "abcdefghABCDEFGH")
    if signs == {"/"}:
        return ["numbers with slashes, like a date"] if len(items) > 3 or word is not None and word.text.lower() in DATES else []
    if not signs <= MINUS:
        return []
    typed = signs <= MINUS - {"\u2212"}
    tight = _tight(page, items, size)
    try:
        values = [float(n["v"].replace(",", "")) for n in items[::2]]
    except ValueError:
        return []
    up = values[0] <= values[1]
    if tight and typed and (len(values) > 2 or up):
        return ["numbers with hyphens between them, like pages, years or a date"]
    if tight and named:
        return [f"{word.text!r} stands before two numbers with a hyphen, so they may be a name or pages"]
    if unit and typed and up:
        return ["the unit after these two numbers makes them a range"]
    follow = after[0] if after and after[0].kind == "word" else None
    if follow is not None and typed and (tight and follow.text[0].isupper() and len(follow.text) > 1 or up and follow.text.lower() not in safe):
        return ["the word after these two numbers makes them a name or a range"]
    if named and typed and up:
        return ["the word before these two numbers makes them a range"]
    return []


def _tight(page: PageContent, items: list[dict], size: float) -> bool:
    from .rules import vbox
    for a, b in zip(items, items[1:]):
        if not a["g"] or not b["g"]:
            return False
        if vbox(page.glyphs[b["g"][0]]).x0 - vbox(page.glyphs[a["g"][-1]]).x1 > TIGHT * size:
            return False
    return True
