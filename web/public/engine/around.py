"""What stands right around the math: signs the reader does not know, small marks above or below the line, a bigger fraction,
a long division, a column of sums, and number pairs that are no subtraction. (job 060, reviewer rounds 9 and 11)

The other checks look for signs they know. A page can hold any sign, so these tests ask it the other way round: a mark right
beside the math that nobody has used and nobody can explain makes the reading "can't tell". None of them changes what is read.
"""
from __future__ import annotations

import re
import unicodedata
from fractions import Fraction

from .glyphs import PageContent
from .school_text import LEADS as SETS_A_SUM, school_row
from .tree import BLANK, OP_CANON, children, glyph_ids, printed_lines

BESIDE = 0.5          # a small raised or lowered mark this close to the end of the math belongs to it, em
TIMES = {"\u00d7", "\u00b7", "\u22c5", "*"}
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
EQUAL_ROOM = 0.15     # the room on both sides of a sign is the same, give or take this much, em
LETTERS_APART = 0.1   # letters of one word stand closer than this, em
ROW_ON = 4.0          # the second column of a brace ("if x > 0") starts at most this far after the first, em
OVER_OR_UNDER = 0.95  # a mark over a letter (arrow, bar, dot) stands at most this far above the letter's own level, em
CHOICES = set("ABCDEFGHJK")
WORD_ROOM = 0.2       # a space between words is at least this wide, em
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
ENDS = set(".,;:!()[]{}\"'\u2018\u2019\u201c\u201d\u2026/\u00b7#_\u25a1") | set("\u2019")          # signs of a sentence; other tests look at these
DIVISION_SIGNS = {")", "\u27cc", "\u27ef", "|", "\u2320"}
ODD_DASHES = set("\u2012\u2015\ufe63\uff0d")          # other dashes that may stand for a minus
_NAMES_IN_A_ROW = re.compile(r"[a-z]{0,2}((sin|cos|tan|sec|csc|cot|log|ln)[a-z]{0,2})+")
WORDS_LIKE_NAMES = set("sec csc cot cost costs sing sink sins using basin raisin tank tang tans logs logo login blog slog second sect cots scot".split())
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
        out += _bigger_fraction(page, part, used, lines) + _limits(page, part, used) + _marks_over_letters(page, part, used)
        items = part["c"] if part["t"] == "row" else [part]
        out += _choice_letter(page, items) + _numbers_in_a_row(page, items) + _raised_marks(items)
    for node in _walk(tree):
        if node["t"] == "frac" and node["bar"]:
            out += _bigger_fraction(page, node, used, lines) + _long_division(page, node)
        elif node["t"] == "mixed":
            out += _high_fraction(page, node) if node["f"]["bar"] else []
            if not (_true_mixed(node) or _regrouped(node, printed)):
                out.append("a number right before this fraction may multiply it, or the fraction is a unit such as miles over hours")
        elif node["t"] == "id" and any(unicodedata.category(c) == "Lm" for c in node["v"]):
            out.append(f"{node['v']!r} is a letter that is drawn small and raised or lowered")
        elif node["t"] == "sup" and node["e"]["t"] == "row" and node["e"]["c"][0].get("v") == "[" and node["e"]["c"][-1].get("v") == "]":
            out.append("a raised number in square brackets is the mark of a footnote")
        elif node["t"] == "sup" and (reason := _no_power(node)):
            out.append(reason)
        elif node["t"] == "row":
            if any(a.get("v") == "$" and b["t"] == "frac" for a, b in zip(node["c"], node["c"][1:])):
                out.append("an amount of money that is divided, like $20 / 5")
            out += _hyphen_fraction(page, node) + _arrow_or_slash(node) + _phone_number(node) + school_row(node, node is tree)
    if printed:
        out += _column_of_sums(page, printed[-1], used)
    out += _shapes_of_math(page, tree) + _marks_over_signs(page, tree, used)
    if printed:
        out += _lines_of_a_brace(page, printed[0], used)
    if any(n["t"] == "row" and n["c"][-1]["t"] == "op" and OP_CANON.get(n["c"][-1]["v"], n["c"][-1]["v"]) in JOINS
           and not (n is tree and _open_sign(page, n["c"][-1])) for n in [*printed, *_walk(tree)]):
        out.append("the math ends on a sign with nothing after it, so the rest is missing or the sign is no math")
    return out


def _open_sign(page: PageContent, node: dict) -> bool:
    """"8 + 11 =" with blank paper after the "=": a place to write the answer (engine/answers.py empty_room)."""
    return node.get("v") == "=" and len(node.get("g", ())) == 1 and node["g"][0] in page.open_signs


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


def _marks_over_letters(page: PageContent, part: dict, used: set[int]) -> list[str]:
    """The arrow of a vector, the bar of a mean, the dot of 0.3 repeating, a wavy line under a letter: marks printed right over or
    under a letter or digit that the reading leaves out."""
    from .rules import vbox
    for i in glyph_ids(part):
        own = page.glyphs[i]
        if own.size <= 0 or not (own.ch or "").strip() or not own.ch[0].isalnum():
            continue
        b = vbox(own)
        for g in page.marks_near(own.origin[1] - OVER_OR_UNDER * own.size, own.origin[1] + OVER_OR_UNDER * own.size):
            if g.i in used or not (g.ch or "").strip() or g.ch in ENDS or g.size > SMALLER * own.size:
                continue
            off = (g.origin[1] - own.origin[1]) / own.size
            if g.ch.isalnum() and not (own.ch.isalpha() and -0.6 <= off <= -0.3):
                continue                                   # a small letter counts only right under a letter: "max" with x below
            if b.x0 - 0.1 * own.size <= vbox(g).cx <= b.x1 + 0.1 * own.size and OFF_LINE <= abs(off) and -0.6 <= off <= OVER_OR_UNDER:
                return [f"a small {g.ch!r} is printed over or under {own.ch!r} and was left out"]
    return []


def _room(page: PageContent, a: dict, b: dict) -> float:
    """The space between two parts that stand beside each other, em."""
    left, right = _extent(page, a), _extent(page, b)
    return (right[0].x0 - left[0].x1) / max(left[1], right[1]) if left and right and max(left[1], right[1]) > 0 else 0.0


def _choice_letter(page: PageContent, items: list[dict]) -> list[str]:
    """"A  1/2", "F  root 16", "B  x = -5" and "D  -x" in a list of answers: the letter is the name of the answer."""
    if len(items) > 3 and items[0].get("v") == "(" and items[2].get("v") == ")" and str(items[1].get("v")).upper() in CHOICES and \
            _room(page, items[2], items[3]) >= TIGHT and (items[3]["t"] != "op" or items[3]["v"] in "([|"):
        return [f"({items[1]['v']}) may be the name of an answer to pick"]
    if len(items) < 2 or items[0]["t"] != "id" or items[0]["v"] not in CHOICES or (room := _room(page, items[0], items[1])) < TIGHT:
        return []
    if items[1]["t"] != "op" or items[1]["v"] in MINUS and len(items) > 2 and room - _room(page, items[1], items[2]) >= 0.7 * TIGHT:
        return [f"the letter {items[0]['v']!r} may be the name of an answer to pick"]
    return []


def _numbers_in_a_row(page: PageContent, items: list[dict]) -> list[str]:
    """"-2 -1 +1": numbers with their own signs, room before each sign and none after it. That is a list, no sum."""
    if not all(n["t"] in ("num", "mixed", "frac") or n["t"] == "op" and n["v"] in MINUS | {"+"} for n in items):
        return []
    for a, sign, b in zip(items, items[1:], items[2:]):
        if a["t"] != "op" and sign["t"] == "op" and b["t"] != "op" and _room(page, a, sign) >= TIGHT and _room(page, sign, b) <= 0.5 * TIGHT:
            return ["numbers with their own signs stand in a row; this may be a list and no sum"]
    return []


def _no_power(node: dict) -> str | None:
    """A raised mark that says something else: (n + 1)th, x with a small o for degrees, the c of "not A", the T of a turned matrix."""
    base, e = node["b"], node["e"]
    raised = "".join(n.get("v", "") for n in (e["c"] if e["t"] == "row" else [e]))
    if raised.lower() in ("th", "st", "nd", "rd"):
        return "the raised letters say which one in a row, no power"
    if raised in ("o", "O"):
        return "a raised o may be the sign for degrees"
    if base["t"] == "id" and base["v"].isupper() and raised in ("c", "C", "T"):
        return f"a raised {raised!r} on a capital letter may be a name for something else than a power"
    return None


def _true_mixed(node: dict) -> bool:
    """A whole number with a fraction smaller than one, all plain digits: "2 1/2"."""
    whole, top, bottom = node["w"].get("v", ""), node["f"]["n"].get("v", ""), node["f"]["d"].get("v", "")
    return whole.replace(",", "").isdigit() and top.isdigit() and bottom.isdigit() and int(top) < int(bottom)


def _regrouped(node: dict, printed: list[dict]) -> bool:
    """"3 1/4 = 2 5/4" and "5 = 4 3/3": one whole was turned into parts. Only when all sides are equal that way, and when "2 times 5/4" would
    come to something else."""
    whole, top, bottom = node["w"].get("v", ""), node["f"]["n"].get("v", ""), node["f"]["d"].get("v", "")
    if not (whole.isdigit() and top.isdigit() and bottom.isdigit() and 0 < int(bottom) <= int(top) < 2 * int(bottom)):
        return False
    items = [n for part in printed for n in (part["c"] if part["t"] == "row" else [part])]
    values = [_worth(side) for side in _sides(items)]
    if len(values) < 2 or values[0] is None or any(v != values[0] for v in values):
        return False
    times = [_worth([part for n in side for part in ((n["w"], {"t": "op", "v": "*"}, n["f"]) if n["t"] == "mixed" and not _true_mixed(n) else (n,))])
             for side in _sides(items)]
    return any(v != times[0] for v in times)               # "2 3/2 + 4 3/2 = 9" is true with "times" too


def _sides(items: list[dict]) -> list[list[dict]]:
    sides: list[list[dict]] = [[]]
    for n in items:
        if n.get("v") == "=":
            sides.append([])
        else:
            sides[-1].append(n)
    return sides


def _powers_of_ten(items: list[dict]) -> bool:
    """10 with a small 0 is the power, and not 10 degrees, when another power of 10 or a "10" with a real power stands with it."""
    return any(n["t"] == "sup" and n["b"].get("v") == "10" and n["e"].get("v") != "0" for item in items for n in _walk(item))


def _degrees_inside(node: dict, tens: bool) -> bool:
    """90 with a small 0 over 360 with a small 0: the part of a circle, in a fraction or under a root."""
    return node["t"] in ("frac", "root") and any(
        n["t"] == "sup" and n["e"].get("v") == "0" and n["b"].get("v", "").isdigit() and len(n["b"]["v"]) > 1 and not (tens and n["b"]["v"] == "10")
        for n in _walk(node))


def _raised_marks(items: list[dict]) -> list[str]:
    """Footnote numbers, degrees typed as a raised zero, cents typed small: "= 12" with a small 1, "30" with a small 0, "$5" with a small 99."""
    tens = _powers_of_ten(items)
    if any(_degrees_inside(n, tens) for n in items):
        return ["a raised zero may be the sign for degrees"]
    for k, n in enumerate(items):
        if n["t"] != "sup" or n["b"]["t"] != "num" or n["e"]["t"] != "num":
            continue
        base, e, before, after = n["b"]["v"], n["e"]["v"], items[k - 1] if k else {}, items[k + 1:k + 3]
        if before.get("v") == "$":
            return ["small raised numbers after an amount of money may be cents"]
        power = base == "10" and (tens or len(items) == 1 or before.get("v") in TIMES | {"\u00f7"} or bool(after) and (       # "10^3 + 10^0"
            after[0].get("v") in TIMES | {"\u00f7"} or [x.get("v") for x in after] == ["=", BLANK]))                      # "7 x 10^0", "10^0 = __"
        if e == "0" and len(base) > 1 and not power and [x.get("v") for x in after] != ["=", "1"] and \
                [x.get("v") for x in items[max(k - 2, 0):k]] != ["1", "="]:
            return ["a raised zero may be the sign for degrees"]
        if k == len(items) - 1 and k > 1 and before.get("v") in RELATIONS:
            side = _sides(items[:k - 1])[-1]                 # "x = 6 - 5 = 1" with a small 2
            same = base in ("0", "1") and e in ("2", "3") and all(x.get("v") in {base} | TIMES for x in side) and \
                sum(x.get("v") == base for x in side) == int(e)                             # "1 x 1 = 1 squared", not "1 x 1 = 1" with a small 3
            if e == "1" or before["v"] == "=" and not same and (value := _worth(side)) is not None and value == _number(base):
                return ["the small raised number at the end may be the mark of a footnote"]
    return []


def _number(text: str) -> Fraction | None:
    text = text.replace(",", "")
    return Fraction(text) if re.fullmatch(r"\d+(\.\d+)?|\.\d+", text) else None


def _value(node: dict) -> Fraction | None:
    if node["t"] == "num":
        return _number(node["v"])
    if node["t"] == "frac":
        top, bottom = _value(node["n"]), _value(node["d"])
        return top / bottom if top is not None and bottom else None
    if node["t"] == "mixed":
        whole, part = _value(node["w"]), _value(node["f"])
        return whole + part if whole is not None and part is not None else None
    return None


def _worth(items: list[dict]) -> Fraction | None:
    """What a plain sum of numbers comes to ("5 x 4"), or None for anything else. Exact, never with rounding."""
    if len(items) % 2 == 0:
        return None
    total, term = Fraction(0), None
    sign = "+"
    for k in range(0, len(items), 2):
        value = _value(items[k])
        op = OP_CANON.get(items[k - 1].get("v"), items[k - 1].get("v")) if k else "+"
        if value is None:
            return None
        if op in ("\u00d7", "\u00b7", "\u22c5", "*"):
            term *= value
        elif op in ("\u00f7", "/") and value:
            term /= value
        elif op == "+" or op in MINUS:
            total += 0 if term is None else term if sign == "+" else -term
            term, sign = value, "+" if op == "+" else "-"
        else:
            return None
    return total + (term if sign == "+" else -term)


def _digits(node: dict, count: int) -> bool:
    return node["t"] == "num" and len(node["v"]) == count and node["v"].isdigit()


def _phone_number(row: dict) -> list[str]:
    """"(555) 123-4567", "[555] 123 - 4567", "(555)-123-4567", "555 - 123 - 4567": three digits (in brackets, or with a
    dash after them), three digits, a dash and four digits are a phone number wherever they stand, never a sum (fh4 job 070)."""
    kids = row["c"]
    for k in range(len(kids)):
        rest = kids[k:]
        if len(rest) >= 6 and rest[0]["t"] == "op" and rest[2]["t"] == "op" and (rest[0]["v"], rest[2]["v"]) in (("(", ")"), ("[", "]")) and \
                _digits(rest[1], 3):
            tail = rest[4:] if rest[3]["t"] == "op" and rest[3]["v"] in MINUS | {"."} else rest[3:]
        elif len(rest) >= 5 and _digits(rest[0], 3) and rest[1]["t"] == "op" and rest[1]["v"] in MINUS:
            tail = rest[2:]
        else:
            continue
        if len(tail) >= 3 and _digits(tail[0], 3) and tail[1]["t"] == "op" and tail[1]["v"] in MINUS | {"."} and _digits(tail[2], 4):
            return ["three digits, three more, a dash and four digits: this is a phone number, not a sum"]
    return []


def _arrow_or_slash(row: dict) -> list[str]:
    """"x = 5 -> y = 3" says "so", never "maps to". "6 / 1 / 2" after a division sign may be a half."""
    marks = [n.get("v") if n["t"] == "op" else None for n in row["c"]]
    if any(m in ("\u2192", "\u21d2", "\u27f6") for m in marks) and any(m in RELATIONS for m in marks):
        return ["an arrow between two sums may mean 'so' or 'then'"]
    if any(a == "\u00f7" and b in ("/", "\u2044", "\u2215") for a, b in zip(marks, marks[2:])):
        return ["a slash right after a division sign may be the bar of a fraction"]
    if any((a["t"] in ("sup", "sub", "root", "mixed", "frac") or a.get("v") == BLANK) and b["t"] == "num" and c in ("/", "\u2044", "\u2215")
           for a, b, c in zip(row["c"], row["c"][1:], marks[2:])):
        return ["a typed fraction right after a power may be a fraction of its own"]        # "10 to the 8 1/2"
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
    """i = 1 under a sum sign, or beside its foot."""
    from .beside import writing_level
    from .rules import vbox
    ext = _extent(page, part)
    if ext is None:
        return []
    box, size = ext
    for g in page.marks_near(box.y0 - 3 * size, box.y1 + 3 * size):
        if g.i in used or not (g.ch or "").strip():
            continue
        if g.size >= 1.1 * size and (g.ch in RAISES or g.ch.isalnum() and not _ends_a_word(page, g)):
            b = vbox(g)                                    # "i = 1" printed small to the right of the sum sign, or a power on its own
            if -0.1 * size <= box.x0 - b.x1 <= (0.3 if g.ch in RAISES else 0.12) * size and min(b.y1, box.y1) > max(b.y0, box.y0) - 0.3 * size and \
                    abs(g.origin[1] - writing_level(page, part, size)) >= OFF_LINE * g.size:
                return [f"this is printed small beside a {g.ch!r}, so it belongs to that"]
        if g.ch in RAISES and g.size >= 1.1 * size:
            b = vbox(g)
            if min(b.x1, box.x1) - max(b.x0, box.x0) > 0.3 * min(b.w, box.w) and max(b.y0 - box.y1, box.y0 - b.y1) <= 0.6 * g.size and not b.y0 < box.cy < b.y1:
                return [f"this stands under or over a {g.ch!r}, so it is only a part of that"]
    return []


def _ends_a_word(page: PageContent, g) -> bool:
    """The d of "and": small math after it is a small fraction in a sentence, never its power."""
    from .rules import vbox
    b = vbox(g)
    return g.ch.isalpha() and any(o.i != g.i and (o.ch or "").isalpha() and abs(o.origin[1] - g.origin[1]) <= 0.1 * g.size and
                                  -0.1 * g.size <= b.x0 - vbox(o).x1 <= 0.12 * g.size for o in page.marks_near(b.y0, b.y1))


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
    if near.text not in ENDS and near.text not in KNOWN and near.text not in LEADS and second is not None and gap <= NEAR_WORD and \
            (second.kind == "num" or second.kind == "word" and len(second.text) == 1) and (near.text != "?" or abs(away - gap) <= EQUAL_ROOM):
        return [f"{near.text!r} stands between the math and a number or letter; it may be a made-up sign"]
    if near.text in SHAPES and second is not None and gap <= NEAR_WORD and (second.kind == "num" or second.kind == "word" and len(second.text) == 1 or second.text in ("(", ")")):
        return [f"{near.text!r} stands between the math and something else; it may be a sign, or room for one"]
    return []


def not_a_subtraction(page: PageContent, items: list[dict], before: list, after: list, size: float, safe) -> list[str]:
    """"pp. 12-15", "2026-2027", "5-3-2026", "Topic 5-2": numbers with hyphens that are pages, years, dates and names."""
    for k in range(len(items) - 4):
        if _bracket_range(page, items[k:k + 5], size):
            return ["numbers with a hyphen in brackets, like a range of problems or the faces of a number cube"]
    if _letter_code(page, items, size):
        return ["a capital letter pressed to a hyphen and a number, like grades K-2 or task card A-1"]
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
    if tight and typed and len(values) == 2 and _name_follows(after, safe):
        return ["a word or a colon right after two numbers pressed to a hyphen makes them a name, like lesson 4-1"]
    if tight and typed and len(values) == 2 and _in_a_sentence(before, after):
        return ["two numbers pressed to a hyphen inside a sentence may be a score or a name, like 3-2"]
    if unit and typed and up:
        return ["the unit after these two numbers makes them a range"]
    follow = after[0] if after and after[0].kind == "word" else None
    if follow is not None and typed and (tight and follow.text[0].isupper() and len(follow.text) > 1 or up and follow.text.lower() not in safe):
        return ["the word after these two numbers makes them a name or a range"]
    if named and typed and up:
        return ["the word before these two numbers makes them a range"]
    right_before = named and word.text.lower() not in SETS_A_SUM and (word is before[0] or before[0].text == ":" and word is before[1])
    if typed and len(values) == 2 and not unit and (right_before or _word_and_letter(before, safe)):
        return ["a word right before two numbers with a dash and no other sign: a range or a score, like Hours 9 - 5"]
    return []


def number_then_dash(page: PageContent, items: list[dict], before: list, size: float, safe) -> list[str]:
    """"1-  8 + 11 =", "Card 7 - 3 + 4 =": the first number or letter names the problem and its hyphen is no minus."""
    dash = next((k for k in (0, 1) if len(items) > k + 2 and items[k]["t"] == "op" and items[k]["v"] in MINUS - {"\u2212"}), None)
    if dash is None:
        return []
    items = _without_blank(items)
    asks = items[-1].get("v") == "=" and items[-1]["t"] == "op"
    if dash == 0:
        named = _left_of(page, items[0], size, any_height=True)                # "1   - 8 + 11 =", "1.  - 8 + 11 =": a minus of a number is typed against it
        apart = _apart(page, items[0], items[1])
        return ["something stands before this dash, so the dash may come after the name of the problem"] if asks and named and apart > TIGHT * size else []
    first = items[0]
    if not (first["t"] == "num" and first["v"].isdigit() and len(first["v"]) <= 3 or first["t"] == "id" and len(first["v"]) == 1):
        return []
    room_before, room_after = _apart(page, first, items[1]), _apart(page, items[1], items[2])
    if room_after - room_before > EQUAL_ROOM * size:
        return ["more room after the hyphen than before it: the number of a problem, like 1-  8 + 11"]
    if not asks:
        return []
    if first["t"] == "num" and re.fullmatch(r"\(?\d{1,3}[.)]", _left_of(page, first, size)) and \
            not _counts_on(page, first, size, {i for n in items for i in glyph_ids(n)}):
        return []                                            # "1) 9 - 4 + 2 =": the problem has its number already
    word = before[1] if len(before) > 1 and before[0].text in (":", "#") else before[0] if before else None
    if word is not None and word.kind == "word" and word.text.lower() not in safe:
        return [f"{word.text!r} stands before a number and a hyphen, so the number may be its name"]
    third = items[2]
    spaced = third["t"] == "frac" and not third["bar"] and _apart(page, third["n"], third["d"]) > SPACED_SLASH * size      # "1 - 24 / 3 ="
    if len(items) > 4 or spaced or third["t"] not in ("num", "frac", "mixed"):
        return ["a number or a letter and a hyphen before a sum with no answer may be the name of the problem"]
    return []


def open_sum(page: PageContent, items: list[dict], size: float) -> list[str]:
    """"1b 9 - 4 =", "1.8 + 11 =" above "2.9 - 4 =": the number of a problem typed close to its sum. There is no answer
    on the page to compare with, so a start that can be a name is never sure."""
    items = _without_blank(items)
    if len(items) < 3 or items[-1]["t"] != "op" or items[-1]["v"] != "=":
        return []
    first = items[0]
    if any(n["t"] == "op" and n["v"] == ":" for n in items) and any(n["t"] == "op" and n["v"] not in (":", "=") for n in items):
        return ["a colon in a sum with no answer may end the number of the problem, or mean divided by"]      # "1 : 8 + 11 ="
    if len(items) > 4 and first["t"] == "num" and first["v"].isdigit() and len(first["v"]) <= 3 and items[1]["t"] == "op" \
            and _apart(page, items[1], items[2]) - _apart(page, first, items[1]) > EQUAL_ROOM * size:
        return ["more room after the first sign than before it, so it may belong to the number of the problem"]      # "1* 8 + 11 ="
    head = first["c"] if first["t"] == "row" else items
    if len(head) > 1 and head[0]["t"] == "num" and head[0]["v"].isdigit() and len(head[0]["v"]) <= 2 and head[1]["t"] == "id" \
            and len(items) > 3 and items[2]["t"] != "op" and _apart(page, items[1], items[2]) > TIGHT * size:
        return ["a number and a letter, then room, before a sum with no answer may be the name of the problem"]
    if first["t"] == "num" and re.fullmatch(r"\d{1,2}\.\d+", first["v"]) and _counts_on(page, first, size, {i for n in items for i in glyph_ids(n)}):
        return ["the sums beside, above or below start with the next number and a point, so these may number the problems"]
    return []


def _without_blank(items: list[dict]) -> list[dict]:
    """The sum without the drawn line for its answer: "1 - 8 + 11 = ____" asks the same as "1 - 8 + 11 ="."""
    end = len(items)
    while end > 1 and items[end - 1]["t"] == "text" and items[end - 1]["v"] == BLANK:
        end -= 1
    return items[:end] if items[end - 1]["t"] == "op" and items[end - 1]["v"] == "=" else items


def _left_of(page: PageContent, node: dict, size: float, any_height: bool = False) -> str:
    return _left_of_mark(page, page.glyphs[glyph_ids(node)[0]], size, any_height)


def _left_of_mark(page: PageContent, g, size: float, any_height: bool = False) -> str:
    """The marks on the line left of this one, up to a tab away: "1.", "101", "= 7". any_height also takes marks that only
    reach into the line, such as a small stacked fraction or a big number; the row below may come along where lines are tight."""
    from .rules import vbox
    row = [h for h in page.marks_near(g.origin[1] - 0.3 * size, g.origin[1] + 0.3 * size)
           if (h.ch or "").strip() and (any_height or abs(h.origin[1] - g.origin[1]) <= 0.3 * size) and vbox(h).x1 <= vbox(g).x0]
    text, edge = "", vbox(g).x0
    for h in sorted(row, key=lambda h: -vbox(h).x1):
        if edge - vbox(h).x1 > A_TAB * size or len(text) > 9:
            break
        text, edge = h.ch + text, vbox(h).x0
    return text


def _apart(page: PageContent, a: dict, b: dict) -> float:
    from .rules import vbox
    ga, gb = glyph_ids(a), glyph_ids(b)
    return min(vbox(page.glyphs[i]).x0 for i in gb) - max(vbox(page.glyphs[i]).x1 for i in ga) if ga and gb else 0.0


def _counts_on(page: PageContent, first: dict, size: float, own: set[int]) -> bool:
    """Does another sum on the same line, or one starting at the same place above or below, start with the next number,
    and a point or a hyphen after it as in this one? "1.8 + 11 =" above "2.9 - 4 =", "1 - 8 + 11 =" above "2 - 9 + 4 =".
    With a printed label before both, as in "1) 3.5 + 2.4 =" above "2) 4.2 + 1.3 =", the numbers after the labels name nothing."""
    from .rules import vbox
    g = page.glyphs[glyph_ids(first)[0]]
    x0, whole = vbox(g).x0, int(first["v"].split(".")[0])
    point = x0 + (vbox(page.glyphs[glyph_ids(first)[-1]]).x1 - x0) * len(str(whole)) / len(first["v"])
    label = _left_of_mark(page, g, size)
    label = label if NAMED.fullmatch(label) else ""
    rows: dict[float, list] = {}
    for h in page.marks_near(g.origin[1] - COUNT_FAR * size, g.origin[1] + COUNT_FAR * size):
        if (h.ch or "").strip():
            rows.setdefault(round(h.origin[1], 1), []).append(h)
    for level, row in rows.items():
        row.sort(key=lambda h: vbox(h).x0)
        beside = abs(level - g.origin[1]) <= SAME_ROW * size
        for k, h in enumerate(row):
            if k and vbox(h).x0 - vbox(row[k - 1]).x1 < WORD_ROOM * size:
                continue                                                # not the start of a number
            if h.i in own or k > 1 and row[k - 1].ch in SUM_SIGNS and vbox(h).x0 - vbox(row[k - 1]).x1 < NEAR_WORD * size \
                    and vbox(row[k - 1]).x0 - vbox(row[k - 2]).x1 < NEAR_WORD * size:
                continue                                                # "+ 2.9": a number inside a sum starts no problem
            m = re.match(r"(\d{1,3})\.[^\s.]" if "." in first["v"] else r"(\d{1,3})[-\u2010\u2011\u2013][^\s]", "".join(x.ch[:1] for x in row[k:k + 5]))
            if m and "." in first["v"] and (re.fullmatch(r"\d+\.", label) and label != m[1] + "." or not row[k + len(m[1]) + 1].ch[:1].isdigit()) and \
                    vbox(row[k + len(m[1]) + 1]).x0 - vbox(row[k + len(m[1])]).x1 >= WORD_ROOM * size:
                continue                                                # "2. Find", or "2. 9.5 - 4 =" when this one has a label too
            other = _left_of_mark(page, h, size) if m and label else ""
            if NAMED.fullmatch(other) and other != label:               # "(5)" before both is what each one is worth
                continue
            if m and abs(int(m[1]) - whole) == 1 and (beside or abs(vbox(h).x0 - x0) <= 0.5 * size
                                                      or abs(vbox(row[k + len(m[1]) - 1]).x1 - point) <= 0.5 * size):
                return True
    return False


A_TAB = 3.5           # the name of a problem stands at most this far before the dash after it, em
SPACED_SLASH = 0.55   # the two numbers of "24 / 3" stand further apart than this, those of "24/3" closer, em
NAMED = re.compile(r"\(?(\d{1,3}|[A-Za-z])[.)]")      # a printed label: "1)", "(a)", "12."
COUNT_FAR = 16.0      # the next problem of a list starts at most this far away up or down (room to work in between), em
SAME_ROW = 0.8        # sums side by side stand at most this much higher or lower than each other, em


def _word_and_letter(before: list, safe) -> bool:
    """"Test A 7 - 4": one letter right before the numbers, and a word before that letter. A letter alone may be a choice."""
    return len(before) > 1 and before[0].kind == "word" and len(before[0].text) == 1 and before[1].kind == "word" and \
        len(before[1].text) > 1 and before[1].text.lower() not in safe and before[1].text.lower() not in SETS_A_SUM


def _name_follows(after: list, safe) -> bool:
    """"4-1: Adding Fractions", "3-1, 3-2 Quiz", "3-1 to 3-4": a colon, a comma or a word right after."""
    if not after:
        return False
    nxt = after[0]
    if nxt.text in (":", ","):
        return True
    if nxt.kind != "word":
        return False
    low = nxt.text.lower()
    if low in ("to", "through", "thru", "and"):
        return len(after) > 1 and after[1].kind == "num"
    return low not in safe


def _in_a_sentence(before: list, after: list) -> bool:
    """"The score is 3-2 in the ninth": words on both sides; or "3-1, 3-2": the one before it in a list."""
    if before and before[0].text == "," and len(before) > 1 and before[1].kind == "num":
        return True
    return bool(before and after) and before[0].kind == "word" and after[0].kind == "word"


def _letter_code(page: PageContent, items: list[dict], size: float) -> bool:
    """"K-2", "k-2", "(A-1)", "T-1": the whole reading is one capital letter (or k, for grades), a typed hyphen and a whole number, pressed."""
    core = items[1:-1] if len(items) == 5 and items[0]["t"] == "op" and items[0]["v"] in "([" else items
    if len(core) != 3 or [n["t"] for n in core] != ["id", "op", "num"]:
        return False
    letter, sign, number = core
    return len(letter["v"]) == 1 and (letter["v"].isupper() or letter["v"] == "k") and sign["v"] in MINUS - {"\u2212"} and \
        number["v"].isdigit() and _tight(page, core, size)


def _bracket_range(page: PageContent, five: list[dict], size: float) -> bool:
    """"(1-6)", "(1-12)": a typed hyphen pressed between two numbers, the smaller first, and nothing else in the brackets."""
    opening, a, sign, b, closing = five
    if [n["t"] for n in five] != ["op", "num", "op", "num", "op"] or (opening["v"], closing["v"]) not in (("(", ")"), ("[", "]")):
        return False
    if sign["v"] not in MINUS - {"\u2212"} or not _tight(page, [a, sign, b], size):
        return False
    try:
        return float(a["v"].replace(",", "")) < float(b["v"].replace(",", ""))
    except ValueError:
        return False


def _tight(page: PageContent, items: list[dict], size: float) -> bool:
    from .rules import vbox
    for a, b in zip(items, items[1:]):
        if not a["g"] or not b["g"]:
            return False
        if vbox(page.glyphs[b["g"][0]]).x0 - vbox(page.glyphs[a["g"][-1]]).x1 > TIGHT * size:
            return False
    return True


def times_dot(dot, near_gap: float, second, far_gap: float) -> bool:
    """"x . y = 6" and "a.b = 5": a full stop with the same room on both sides, next to a number, a letter or a bracket."""
    if dot.text != "." or second is None or max(near_gap, far_gap) > NEAR_WORD or abs(near_gap - far_gap) > EQUAL_ROOM or \
            (near_gap <= TIGHT) != (far_gap <= TIGHT):
        return False
    return second.kind == "num" or second.text in ("(", ")") or second.kind == "word" and (len(second.text) == 1 or len(second.text) == 2 and second.text.isupper())


# ------------------------------------------------------------------ inside the math (reviewer round 11)

def leftmost(node: dict) -> dict:
    """The part that is printed first: the base of a power, the top of a fraction typed with a slash."""
    while True:
        if node["t"] in ("sup", "sub"):
            node = node["b"]
        elif node["t"] == "row" and node["c"]:
            node = node["c"][0]
        elif node["t"] == "frac" and not node["bar"]:
            node = node["n"]
        else:
            return node


def _last(node: dict) -> dict:
    return node["c"][-1] if node["t"] == "row" and node["c"] else node


def _shapes_of_math(page: PageContent, tree: dict) -> list[str]:
    """Things inside the math that have a second meaning."""
    from .beside import _gap
    from .rules import FUNCTION_NAMES
    out: list[str] = []
    letters = {n["v"] for n in _walk(tree) if n["t"] == "id"}
    if any(v != v.lower() and v.lower() in letters for v in letters):
        out.append("a capital and a small letter with the same name are said the same way")
    if letters & {"\u03a3", "\u03a0", "\u2211", "\u220f", "\u0394", "\u2206"}:
        out.append("a capital sigma, pi or delta is a sum, a product or a change, not a letter")
    for node in _walk(tree):
        if node["t"] == "text" and _run_together(page, node, FUNCTION_NAMES):
            out.append(f"{node['v']!r} may be several letters or names printed close together")
        elif node["t"] == "text" and node["v"].lower() in FUNCTION_NAMES and node is _last(tree):
            out.append(f"nothing stands after {node['v']!r}, so a letter was left out")
        elif node["t"] == "root" and not node["bar"] and node["c"]["t"] == "frac" and not node["c"]["bar"]:
            out.append("a typed root sign with no line over it: it may not reach over the whole fraction")
        elif node["t"] == "sup" and node["e"]["t"] == "op":
            out.append("a bare sign is raised like a power; it may be a mark for a note")
        elif node["t"] == "frac" and not node["bar"]:
            top = _last(node["n"])
            if top["t"] == "root" and not top["bar"]:
                out.append("a typed root sign with no line over it: it may reach over the whole fraction")
            size = max(page.glyphs[i].size for i in glyph_ids(node))
            slash = {"t": "op", "v": "/", "g": node.get("g") or []}
            a, b = (_gap(page, node["n"], slash), _gap(page, slash, node["d"])) if slash["g"] else (None, None)
            if a is not None and b is not None and abs(a - b) > EQUAL_ROOM * size:
                out.append("the slash stands closer to one side, so it may not be a fraction")
        elif node["t"] == "row":
            out += _row_shapes(page, node, FUNCTION_NAMES)
    return out


def _run_together(page: PageContent, node: dict, names) -> bool:
    from .rules import vbox
    word, marks = node["v"], [page.glyphs[i] for i in node["g"]]
    if not word.isalpha() or len(word) < 2:
        return False
    if len(marks) == len(word) and any(vbox(b).x0 - vbox(a).x1 > LETTERS_APART * a.size for a, b in zip(marks, marks[1:])):
        return True
    return word.lower() not in names and word.lower() not in WORDS_LIKE_NAMES and _NAMES_IN_A_ROW.fullmatch(word.lower()) is not None


def _row_shapes(page: PageContent, row: dict, names) -> list[str]:
    from .beside import _gap
    kids, out = row["c"], []
    size = max((page.glyphs[i].size for i in glyph_ids(row)), default=12.0)
    signs = [n["v"] if n["t"] == "op" else None for n in kids]
    room = [_gap(page, a, b) for a, b in zip(kids, kids[1:])]
    tight = [g is not None and g <= TIGHT * size for g in room]
    if any(s in ("<", ">") for s in signs) and "=" in signs:
        out.append("a < or > and an = in one line: the < may be typed for an angle")
    depth = 0
    for k, a in enumerate(kids):
        b, c = (kids[k + 1] if k + 1 < len(kids) else None), (kids[k + 2] if k + 2 < len(kids) else None)
        if signs[k] in ("(", "[", "{"):
            depth += 1
        elif signs[k] in (")", "]", "}"):
            depth -= 1
        if a.get("v") == "m" and a["t"] == "id" and b is not None and signs[k + 1] in ("<", "\u2220") and c is not None and \
                (c["t"] == "id" and c["v"].isupper() or any(s in RELATIONS for s in signs[k + 2:])):
            out.append("m< before a name may be the measure of an angle")
        if a["t"] == "text" and a["v"].lower() in names and b is not None and signs[k + 1] is not None and (signs[k + 1] in RELATIONS or signs[k + 1] in SUM_SIGNS - {"-", "\u2212", "\u2013"} or
                                                                                                   signs[k + 1] in (")", "]", ",")):
            out.append(f"nothing stands after {a['v']!r}, so a letter was left out")
        if a["t"] == "root" and not a["bar"] and b is not None and b["t"] != "op" and tight[k]:
            out.append("a typed root sign with no line over it: it may reach over what comes next")
        if b is not None and signs[k] in SUM_SIGNS | {"\u00f7", "\u22c5", "\u00b7", "*"} and signs[k + 1] in RELATIONS:
            out.append("a sign and an equals sign with nothing between them leave something out")
        if a["t"] == "num" and b is not None and c is not None and tight[k] and b["t"] == "id" and b["v"] in ("e", "E") and tight[k + 1] and \
                (c["t"] == "num" or signs[k + 2] in SUM_SIGNS and k + 3 < len(kids) and tight[k + 2] and kids[k + 3]["t"] == "num"):
            out.append("an e right between two numbers may be the way computers write a power of ten")
        if a["t"] == "num" and signs[k + 1:k + 2] == [","] and c is not None and leftmost(c)["t"] == "num" and tight[k] and tight[k + 1] and depth == 0:
            out.append("a comma with digits right on both sides may be inside one number")
        if signs[k] in ("(", "[") and b is not None and b["t"] == "num" and b["v"].isdigit() and signs[k + 2:k + 3] in ([")"], ["]"]) and any(s in RELATIONS for s in signs):
            before, after = (room[k - 1] if k else None), (room[k + 2] if k + 3 < len(kids) else None)
            if k + 3 == len(kids) and k and kids[k - 1]["t"] != "op" and before is not None and before >= WORD_ROOM * size or \
                    k == 0 and after is not None and after >= WORD_ROOM * size and kids[3]["t"] != "op":
                out.append("a number in brackets set off by a space may be a problem number or points")
    return out


def _marks_over_signs(page: PageContent, tree: dict, used: set[int]) -> list[str]:
    """A small ? printed over an equals sign asks if it is true; "def" over it says it is the meaning."""
    from .rules import vbox
    for node in _walk(tree):
        if node["t"] != "op" or OP_CANON.get(node["v"], node["v"]) not in JOINS or len(node["g"]) != 1:
            continue
        sign = page.glyphs[node["g"][0]]
        b = vbox(sign)
        for g in page.marks_near(sign.origin[1] + 0.3 * sign.size, sign.origin[1] + 1.1 * sign.size):
            if g.i not in used and (g.ch or "").strip() and g.ch not in LEADS and g.size <= SMALLER * sign.size and b.x0 <= vbox(g).cx <= b.x1 and \
                    0.3 * sign.size <= g.origin[1] - sign.origin[1] <= 0.9 * sign.size:
                return [f"a small {g.ch!r} is printed over the sign {node['v']!r}"]
    return []


def _lines_of_a_brace(page: PageContent, part: dict, used: set[int]) -> list[str]:
    """{ with two or more lines on its right: "x > 0" at the end of one of them is only when that line counts. A line that holds
    nothing but the math is one equation of a system, and right on its own."""
    from .beside import writing_level
    from .rules import vbox
    ext = _extent(page, part)
    if ext is None:
        return []
    box, size = ext
    level = writing_level(page, part, size)
    for g in page.marks_near(level - 2.5 * size, level + 2.5 * size):
        if g.ch != "{" or g.i in used or vbox(g).x1 > box.x0 + 0.3 * size:
            continue
        b, mid = vbox(g), g.origin[1]
        near = [o for o in page.marks_near(mid - 2.5 * g.size, mid + 2.5 * g.size) if (o.ch or "").strip() and vbox(o).x0 >= b.x1 - 0.1 * size]
        if any(o.ch == "}" and abs(o.origin[1] - mid) <= 0.3 * size for o in near):
            continue                                       # a set, {1, 2, 3}, inside a sentence
        rows = [o.origin[1] - mid for o in near if vbox(o).x0 - b.x1 <= 2.5 * size and o.size >= 0.9 * size]
        up, down = any(r >= 0.35 * size for r in rows), any(r <= -0.35 * size for r in rows)
        tall = sorted(r for o, r in ((o, o.origin[1] - mid) for o in near) if g.size >= 1.5 * size and vbox(o).x0 - b.x1 <= 2.5 * size and
                      o.size >= 0.9 * size and b.y0 - 0.3 * size <= o.origin[1] <= b.y1)
        if tall and tall[-1] - tall[0] >= 0.8 * size:
            up = down = True                               # one big brace that holds two lines
        row = sorted((vbox(o) for o in page.marks_near(level - 0.4 * size, level + 0.4 * size) if o.i not in used and (o.ch or "").strip() and o.ch != "{"
                      and abs(o.origin[1] - level) <= 0.3 * size and vbox(o).x0 >= b.x1 - 0.1 * size), key=lambda o: o.x0)
        first = [o for o in row if o.x0 < box.x0]
        steps = [b, *first, box]                           # from the brace to the math without a jump to the next problem on the page
        if any(z.x0 - a.x1 > ROW_ON * size for a, z in zip(steps, steps[1:])) or \
                any(o.ch == "{" and b.x1 < vbox(o).x0 and vbox(o).x1 <= box.x0 + 0.3 * size for o in page.marks_near(level - 1.5 * size, level + 1.5 * size)):
            continue
        alone = not first and not any(-0.1 * size <= o.x0 - box.x1 <= ROW_ON * size for o in row)
        if up and down and not alone:
            return ["a brace with several lines stands before the math, so this may be only one of its lines"]
    return []
