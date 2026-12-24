"""What stands beside the math on its printed line. (job 050, reviewer round 6)

A sum can be read right mark by mark and still be wrong, because the page says more: "20 divided by 4 = 5" is not "four
equals five", "5 feet 6 inches = 66 inches" is not "six inches equals sixty six inches", and in "a. x = 3    b. x = 4"
the "b" is not part of the first answer. Every test here only lowers a reading to "can't tell"; none changes what is read.

- a word operation, or a number with its word, just before the math ("divided by", "5 feet")
- a word and then a number, a blank or a sign just after it ("= 4 tens 7 ones", "3/4 cup + ...")
- parts of one line that stand far apart ("x = 3    y = 4", "= 7    T   F")
- a line under a sign ("<" underlined is a typed "less than or equal to")
- a word right after a full sum that I do not know to be harmless ("60 = 6 tens", "y = 2 times x"), a list of answers ("x = 3 or -3")
- a sign that stands off by a wide space ("3 +      4 = 7"), a short line for a missing digit, a sentence that goes on from the line above
- a colon after a value ("When x = 3: 2x + 1"), signs typed as "+/-", a word cut in front of a power
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .answers import blank_lines
from .around import does_something, leftmost, not_a_subtraction, number_then_dash, open_sum, signs_beside, times_dot
from .glyphs import PageContent
from .school_text import range_in_words
from .units import KNOWN
from .tree import BLANK, children, glyph_ids, printed_lines

WORD_GAP = 0.17       # letters closer than this (em) are one word
NEXT = 1.3            # the next word on the line is at most this far away, em
APART = 0.75          # a space this wide (em) inside the math is no word space
ANSWER = 1.0          # ... after an "=" people leave room for the answer, so it takes this much there
PRODUCT_GAP = 0.45    # two parts with no sign between them stand closer than this, em
SMALL_GAP = 0.2       # ... and this close when both sides of the space have their own "="
EVEN = 1.6            # a wide space is fine when the other spaces on the line are nearly as wide (this many times)
SHORT_UNITS = {"in", "inch", "ft", "yd", "mi", "oz", "lb", "lbs", "pt", "qt", "gal", "tsp", "tbsp", "cm", "mm", "km", "hr", "hrs", "min", "sec", "sq", "cu",
               "m", "g", "kg", "mg", "l", "ml", "c", "cup", "cups", "yard", "yards", "mile", "miles", "foot", "feet", "inches", "pound", "pounds",
               "ounce", "ounces", "gallon", "gallons", "pint", "pints", "quart", "quarts", "meter", "meters", "liter", "liters", "hour", "hours"}
WHOLE = {"sum", "difference", "product", "quotient"}
TOUCH = 0.1
WALK = 5              # how many words are looked at on each side
RELATIONS = set("=<>\u2264\u2265\u2260\u2248")
JOINING = set("+\u00d7\u00f7*/\u00b7\u22c5=<>\u2264\u2265\u2260\u2248")
MINUS = set("-\u2212\u2013")
ELLIPSIS = "\u2026"
DOTS = set("\u2219\u00b7\u22c5\u2022")
# Words that do something to the number after them. The first group always does; the second only when the math has an "=".
ALWAYS = {"quantity", "negative", "minus", "plus", "times", "sqrt", "squared", "cubed", "divided", "multiplied"}
WITH_EQUALS = {"by", "than", "over", "from", "per", "less", "more", "of", "root", "half", "twice", "double", "triple", "to", "added",
               "subtracted"}
# Words that start something new, so what stands on the other side of them is its own sum.
NEW = {"and", "or", "so", "then", "if", "when", "where", "while", "because", "since", "but", "thus", "therefore", "hence", "with", "in",
       "into", "find", "solve", "is", "are", "was", "means", "gives", "let", "given", "that", "for", "at", "on", "as", "has", "have",
       "the", "a", "an", "we", "you", "it", "to", "using", "which"}


# After a full sum ("... = 6") the next word must be one of these, a capital letter, or a phrase typed with no spaces. Anything else may
# be the size or the thing the last number counts ("6 tens", "3 halves", "2 rectangles"), or go on with the sum ("times x").
SAFE_AFTER = NEW | set("""is are was were has had have may might must can cannot could will would shall should does do did not
    gives gave giving represents represent means mean makes make shows show tells says models describes becomes holds works fails
    which who whose what why how there here this these those they we our you your he she his her their its my i be been
    true false correct incorrect right wrong yes no both only also again too first next now still always never sometimes
    above below out after before during under between about without through until unless whenever although though
    add subtract multiply divide distribute combine reduce simplify factor cancel solve check plug replace substitute start begin review rewrite
    write find graph evaluate use using apply move collect isolate set take get divide
    equation inequality expression formula""".split())
# Words that do something to what stands before them.
OPS_AFTER = {"times", "over", "plus", "minus", "divided", "multiplied", "increased", "decreased", "more", "less", "fewer", "greater", "than",
             "squared", "cubed", "doubled", "tripled", "halved", "raised", "percent", "per", "dozen", "off", "each", "apiece", "of", "by"}
OPS_ALWAYS = {"quantity", "choose", "factorial", "plus", "minus", "divided", "multiplied", "squared", "cubed", "doubled", "tripled", "halved", "increased",
              "decreased", "dozen"}
PLACES = re.compile(r"(ten|hundred|thousand|million|billion|dozen|percent|half|halve|one|two|three|third|four|fourth|quarter|five|fif|six|seven|"
                    r"eight|nine|nin|twel|eleven)(s|es|th|ths|h|hs)?")
VALUE_WORDS = {"sum", "difference", "product", "quotient", "square", "cube", "number", "value", "root", "same", "quantity", "length", "width"}
REMAINDER = {"r", "rem", "remainder", "leftover", "left"}
# Before a sum that starts with a number, the word must be one of these (or one letter, or start with a capital).
SAFE_BEFORE = (SAFE_AFTER | set("""example sentence statement statements write writes solve simplify compute calculate check draw graph shade like as such
    form problem solution solutions answer identity proportion ratio rule function line interval fact law either length area volume perimeter height
    width cost price total sum difference product quotient try number numbers value case step equations inequalities expressions formulas model
    then that saying""".split())) - {"not", "under", "after", "before", "between", "without", "through", "times", "each"}
NOT_BEFORE = {"not", "opposite", "off", "goes", "into"}
NUMBER_WORDS = set("""zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty
    thirty forty fifty sixty seventy eighty ninety hundred thousand""".split())
NUMBERED = {"problem", "problems", "question", "questions", "exercise", "exercises", "number", "numbers", "example", "part", "step", "page", "pages", "item", "items"}
SIGN_AWAY = 6.0       # a sum never ends or starts with a sign like +, so one this far away (em) still counts
EQUALS_AWAY = 2.0     # "3 + 4 =      5 + 2 =" are two problems, so an equals sign before the math counts only this close
CHOICE_AWAY = 0.6     # the letter of a choice ("A   x > 5") stands further away than this; closer, it may be part of the math (em)
SUM_SIGNS = set("+-\u2212\u2013\u00d7")
COLUMN_WIDE, COLUMN_TALL = 9.0, 4.0      # the line under a column of fractions is at most this long; the next one is at most this far (em)
BRACE_PARTS = set("\u23a7\u23a8\u23a9\u23aa\uf8f1\uf8f2\uf8f3\uf8f4")
SPLIT = 0.45          # "45 000": two groups of digits this close may be one number, em
DIGITS_APART = 0.24   # some fonts stand the digits of one number this far apart, em
ROOM_FOR_SIGN = 2.5   # "5      3 = 8": a gap up to this wide between two numbers may be room for a sign, em
SHORT_LINE = 1.25     # a drawn line shorter than this (em) stands for a missing digit or sign
# The end of a line that must go on in the next one, and the start of a line that goes on from the one above.
GOES_ON = {"than", "times", "by", "plus", "minus", "over", "negative", "twice", "divided", "multiplied"}
WENT_ON = {"times", "plus", "minus", "over", "more", "less", "fewer", "than", "divided", "multiplied", "squared", "cubed", "remainder", "percent", "increased",
           "decreased"}


# With no "=" there is still something done to the sum: "half of 6 + 8", "double 3 + 4", "2 more than 3 + 1".
ACTS_ON = {"half", "double", "twice", "triple", "than", "quadruple"}
ACTS_WITH_OF = {"half", "third", "thirds", "fourth", "fourths", "quarter", "quarters", "fifth", "fifths", "tenth", "tenths", "reciprocal", "opposite",
                "inverse", "square", "cube", "root", "multiple", "power", "percent", "logarithm", "negative", "double", "triple"}
# Names of a thing that is counted; a dash or minus after one of these takes something away from it ("Total - 20 = 80").
COUNTED = {"cost", "price", "total", "sum", "difference", "product", "quotient", "value", "length", "area", "volume", "perimeter", "height", "width",
           "number", "numbers"}
SAFE_BEFORE_DASH = SAFE_BEFORE - COUNTED
STEPS = {"add", "subtract", "multiply", "divide", "take", "combine", "reduce"}      # "y = 2x add 3" and "2x = 8   divide by 2" look the same
UNIT_NAMES = KNOWN | {"square", "cubic", "sq", "cu", "units", "unit"}
INCH_MARKS = {'"', "\u2033", "\u201d", "'", "\u2032", "\u2019"}      # 5/8" and 3' are inches and feet
CLOSING = (")", "]")


@dataclass
class Word:
    kind: str           # num, word, blank, other
    text: str
    ids: list[int]
    x0: float
    x1: float


def beside(page: PageContent, tree: dict) -> list[str]:
    out: list[str] = []
    printed = printed_lines(tree)
    used = set(glyph_ids(tree))
    if any(page.glyphs[i].size <= 0 for i in used):
        return ["a letter here is printed with no size at all"]
    for k, part in enumerate(printed):
        line = _line(page, part)
        if line is None:
            continue
        words, first, last, size = line
        if k == 0:
            out += _before(page, words[:first][::-1], words[first:last + 1], part, size)
            out += not_a_subtraction(page, _items(part), words[:first][::-1], words[last + 1:], size, SAFE_BEFORE - NUMBERED)
            out += number_then_dash(page, _items(part), words[:first][::-1], size, SAFE_BEFORE - NUMBERED)
            out += open_sum(page, _items(part), size)
            out += range_in_words(_items(part), words[:first][::-1], words[last + 1:])
        if k == len(printed) - 1:
            out += _after(words[last + 1:], words[last], part, size)
        out += _far_apart(page, part, size) + _short_lines(page, part, size)
    if printed:
        out += _wrapped(page, printed[0], printed[-1])
        out += _fraction_column(page, printed, used) + _tall_brace(page, printed, used)
    out += _line_under_a_sign(page, tree, used)
    for row in _rows(tree):
        out += _colons(page, row) + _split_thousands(page, row) + _signs_in_a_row(row) + _cut_word(page, row) + _letter_or_times(page, row) + _ordinals(row)
    return out


def _walk(node: dict):
    yield node
    for c in children(node):
        yield from _walk(c)


def _rows(tree: dict):
    return (n for n in _walk(tree) if n["t"] == "row")


# ------------------------------------------------------------------ the printed line

def _usual(levels: list[float]) -> float:
    """The level most letters stand on; the first one when two are equally common. Never the first of a set: the order inside a set
    is not the same in the browser (32-bit Python) and on a desktop, and the two must read a page the same way."""
    return max(levels, key=levels.count)


def _standing(node: dict) -> list[int]:
    """The marks that stand on the writing line itself: not the parts of a stacked fraction, not a raised or lowered part, not the
    root sign (its own height says nothing about the line)."""
    if node["t"] == "row":
        return [i for c in node["c"] for i in _standing(c)]
    if node["t"] == "frac":
        return []
    if node["t"] in ("sup", "sub", "mixed", "root"):
        return _standing(node[{"mixed": "w", "root": "c"}.get(node["t"], "b")])
    return glyph_ids(node)


def writing_level(page: PageContent, part: dict, size: float) -> float:
    """The height the text of this part is written on."""
    ids = [i for i in glyph_ids(part) if (page.glyphs[i].ch or "").strip()]
    standing = [page.glyphs[i].origin[1] for i in _standing(part) if (page.glyphs[i].ch or "").strip() and page.glyphs[i].size >= 0.9 * size]
    bar = None if standing else next((n["bar"] for n in _walk(part) if n["t"] == "frac" and n["bar"]), None)
    if bar:
        level = _level_beside(page, bar, set(ids), size)       # only a stacked fraction: the text beside it is level with its bar
    else:
        level = _usual(standing or [page.glyphs[i].origin[1] for i in ids if page.glyphs[i].size >= 0.9 * size] or [page.glyphs[ids[0]].origin[1]])
    return level


def _level_beside(page: PageContent, bar, own: set[int], size: float) -> float:
    """The level of the writing next to a stacked fraction. The bar stands about a quarter of a letter above it, but the letters beside
    a fraction are often larger than the ones in it, so the nearest mark at a fitting height settles it."""
    from .rules import vbox
    middle = (bar[1] + bar[3]) / 2
    near = []
    for g in page.marks_near(middle - 0.45 * 1.6 * size, middle):
        gap = max(bar[0] - vbox(g).x1, vbox(g).x0 - bar[2])
        if g.i not in own and g.i not in page.labels and (g.ch or "").strip() and 0.9 * size <= g.size <= 1.6 * size and \
                0.12 * g.size <= middle - g.origin[1] <= 0.4 * g.size and -0.1 * size <= gap <= NEXT * size:
            near.append((round(gap, 2), g.i, g.origin[1]))
    return min(near)[2] if near else middle - 0.25 * size


def _line(page: PageContent, part: dict) -> tuple[list[Word], int, int, float] | None:
    """The printed line of this part of the math as words, and where the math starts and ends in it."""
    from .rules import RADICAL, Box, vbox
    ids = [i for i in glyph_ids(part) if (page.glyphs[i].ch or "").strip()]
    if not ids:
        return None
    size = max([page.glyphs[i].size for i in ids if page.glyphs[i].ch != RADICAL] or [page.glyphs[i].size for i in ids])
    level = writing_level(page, part, size)
    own = set(ids)
    x0, x1 = min(vbox(page.glyphs[i]).x0 for i in ids), max(vbox(page.glyphs[i]).x1 for i in ids)
    for k in blank_lines(part):
        x0, x1 = min(x0, page.lines[k].bbox[0]), max(x1, page.lines[k].bbox[2])
    row = [g for g in page.marks_near(level - size, level + size)
           if g.i not in own and g.i not in page.labels and abs(g.origin[1] - level) <= 0.12 * size and (g.ch or "").strip()]
    words: list[Word] = []
    items = [(vbox(g).x0, vbox(g).x1, g) for g in row]
    items += [(ln.bbox[0], ln.bbox[2], None) for ln in page.lines
              if ln.visible and ln.kind == "hbar" and -0.35 * size <= (ln.bbox[1] + ln.bbox[3]) / 2 - level <= 0.1 * size
              and (1.2 * size <= ln.bbox[2] - ln.bbox[0] <= 25 * size or _bare(page, ln, level, size)) and (ln.bbox[2] <= x0 + 0.5 or ln.bbox[0] >= x1 - 0.5)]
    items += [(b.x0, b.x1, "frac") for b in (Box(*ln.bbox) for ln in page.lines if ln.visible and ln.kind == "hbar")
              if 0.12 * size <= b.cy - level <= 0.45 * size and 0.3 * size <= b.w <= 4 * size and (b.x1 <= x0 + 0.5 or b.x0 >= x1 - 0.5)
              and any(b.x0 - 1 <= vbox(g).cx <= b.x1 + 1 and 0 < b.cy - vbox(g).cy <= size for g in page.marks_near(b.cy - size, b.cy))]
    items.append((x0, x1, "math"))
    for a, b, g in sorted(items, key=lambda t: t[0]):
        if g == "math":
            words.append(Word("math", "", [], a, b))
            continue
        if g is None or g == "frac" or g.ch in ("_", "\u25a1"):
            if g not in (None, "frac") and words and words[-1].kind == "blank" and a - words[-1].x1 <= WORD_GAP * size:
                words[-1].x1 = b
            else:
                words.append(Word("num" if g == "frac" else "blank", "", [], a, b))
            continue
        kind = "num" if g.ch.isdigit() else "word" if g.ch.isalpha() else "other"
        if words and kind != "other" and words[-1].kind == kind and a - words[-1].x1 <= WORD_GAP * size:
            words[-1].text += g.ch
            words[-1].ids.append(g.i)
            words[-1].x1 = b
        else:
            words.append(Word(kind, g.ch, [g.i], a, b))
    at = next(k for k, w in enumerate(words) if w.kind == "math")
    return words, at, at, size


def _has_relation(part: dict) -> bool:
    return any(n["t"] == "op" and n["v"] in RELATIONS for n in (part["c"] if part["t"] == "row" else [part]))


def _items(part: dict) -> list[dict]:
    return part["c"] if part["t"] == "row" else [part]


def _own_sum(words: list[Word], size: float) -> bool:
    """These words (from a number on) are a sum of their own, or the number is the label of the next problem ("28. Evaluate")."""
    edge = words[0].x0
    for k, w in enumerate(words[:6]):
        if w.x0 - edge > NEXT * size:
            return False
        if w.text in JOINING or k and w.text in MINUS:
            return True
        if k == 1 and w.text == "." and len(words) > 2 and words[2].x0 - w.x1 <= NEXT * size and words[2].kind in ("word", "num") \
                and words[2].x0 - w.x1 >= WORD_GAP * size:
            return True
        edge = w.x1
    return False


def _before(page: PageContent, left: list[Word], math: list[Word], part: dict, size: float) -> list[str]:
    """left: the words before the math, nearest first."""
    edge, related = math[0].x0, _has_relation(part)
    items = _items(part)
    start = items[0]
    value = len(items) > 1 and items[1].get("v") in RELATIONS and start["t"] in ("id", "sub")      # "x = 4" gives a value
    counted = start["t"] in ("num", "mixed", "frac") or start.get("v") in MINUS | {"$"}
    if not left:
        return []
    away = (edge - left[0].x1) / size
    second = left[1] if len(left) > 1 else None
    if (strange := signs_beside(left[0], away, second, (left[0].x0 - second.x1) / size if second else 0)):
        return strange
    if left[0].kind == "word" and does_something(left[0].text) and away <= NEXT:
        return [f"{left[0].text!r} stands before the math and does something to it"]
    if times_dot(left[0], away, second, (left[0].x0 - second.x1) / size if second else 0):
        return ["a dot stands before the math with the same room on both sides; it may be a times sign"]
    if left[0].text in DOTS and second is not None and away <= NEXT and left[0].x0 - second.x1 <= NEXT * size and \
            (second.kind == "num" or second.kind == "word" and len(second.text) == 1 or second.text == ")"):
        return ["a dot stands before the math; it may be a times sign"]
    lead = leftmost(start)["t"]                            # the 5 of "3.5 squared" is the end of a longer number too
    if left[0].kind == "num" and lead in ("num", "mixed") and away <= SPLIT or left[0].text in (".", ",") and second is not None and \
            second.kind == "num" and lead == "num" and _one_number(left[0].x0 - second.x1, away * size, size):
        return ["more digits stand right before the first number"]
    if left[0].text == "," and away <= 0.5 and second is not None and second.kind == "word" and len(second.text) == 1 and related and start["t"] in ("id", "sub") \
            and left[0].x0 - second.x1 <= NEXT * size and not (len(left) > 2 and (left[2].text in JOINING | MINUS or left[2].kind == "num")):
        return ["the math is about more letters than the last one"]                         # "x, y > 5"
    if away <= NEXT and (left[0].text == ELLIPSIS or 2 <= _dots_in_a_row(left, size) <= 3):
        return ["dots stand right before the math, so something may be left out"]
    if left[0].text in JOINING and away <= (EQUALS_AWAY if left[0].text in RELATIONS else SIGN_AWAY):
        return [f"the sign {left[0].text!r} stands before the math, so this may be only its last part"]
    if left[0].text in MINUS and second is not None and away <= SIGN_AWAY and (left[0].x0 - second.x1) <= SIGN_AWAY * size and \
            (second.kind in ("num", "blank") or second.text in (")", "]") or second.kind == "word" and len(second.text) == 1) and \
            not (len(left) > 2 and left[2].text.lower() in NUMBERED):
        return ["a minus sign stands before the math, so this may be only its last part"]
    if left[0].kind == "num" and SPLIT < away <= ROOM_FOR_SIGN and start["t"] == "num" and len(items) > 1 and items[1].get("v") in RELATIONS:
        return ["a number stands before the math with room for a sign between them"]                    # "5      3 = 8"
    if left[0].text == "#" and away <= NEXT and len(items) > 1:
        return ["problem numbers, not a sum"]
    if left[0].text == "." and second is not None and second.kind == "num" and away <= NEXT and left[0].x0 - second.x1 >= TOUCH * size and counted \
            and away * size - (left[0].x0 - second.x1) <= 0.15 * size:
        return ["a dot with spaces around it may be a times sign"]
    if left[0].kind == "num" and away <= NEXT and len(items) > 2 and start["t"] == "num" and items[1].get("v") == "/":
        return ["a number stands before a typed fraction, so this may be a mixed number"]
    if left[0].kind == "blank" and left[0].x1 - left[0].x0 <= SHORT_LINE * size and away <= 0.6:
        return ["a short line stands before the math; a digit or a sign may be missing there"]
    if start["t"] == "op" and start["v"] in JOINING - RELATIONS and away <= NEXT and (
            left[0].kind in ("word", "num") or left[0].text == "." and second is not None and second.kind == "word" and len(second.text) <= 3):
        return [f"the math starts with {start['v']!r} but something stands before it"]
    if start.get("v") in MINUS and start["t"] == "op" and len(items) > 1 and away <= SIGN_AWAY / 2 and (left[0].kind == "num" or left[0].text in (")", "]")) \
            and (loose := _gap(page, items[0], items[1])) is not None and loose >= 0.4 * size:
        return ["the math starts with a loose minus sign and a number stands before it"]
    if start.get("v") in MINUS and start["t"] == "op" and len(items) > 1 and away <= NEXT and left[0].text == "." and second is not None and \
            second.text.lower() in SHORT_UNITS and left[0].x0 - second.x1 <= TOUCH * size and \
            (len(second.text) > 1 or len(left) > 2 and left[2].kind == "num" and not left[2].text):      # "2c. -3 + 8": a label
        return ["the math starts with a minus sign and a unit stands before it"]           # "5/8 in. - 1/8 in."
    if start.get("v") in MINUS and start["t"] == "op" and len(items) > 1 and away <= NEXT and \
            (left[0].text.lower() in SHORT_UNITS or left[0].text in INCH_MARKS) and second is not None and \
            (second.kind == "num" or second.text in CLOSING) and left[0].x0 - second.x1 <= NEXT * size:
        return ["the math starts with a minus sign and a number with a unit stands before it"]     # "5/8 cup -1/8 cup", "[5/8] in -[1/8] in"
    if left[0].text in ("x", "X") and (away <= NEXT or second is not None and away <= SIGN_AWAY and (second.kind == "num" or second.text == ")")
                                       and WORD_GAP * size <= left[0].x0 - second.x1 <= NEXT * size):
        return ["an x stands right before the math; it may be a times sign"]
    if left[0].kind == "num" and away <= NEXT and (start["t"] == "text" and start["v"] != BLANK or start["t"] in ("id", "sub", "sup")):
        return [f"the number {left[0].text} stands before the math, so this may be only its last part"]
    lone = left[0].kind == "word" and len(left[0].text) == 1
    point = start.get("v") == "(" and any(n.get("v") == "," for n in items) and items[-1].get("v") == ")" and \
        sum(n.get("v") == "(" for n in items) == 1                                 # "A (6, 8)": the name of a choice or a point
    if lone and away <= CHOICE_AWAY and start.get("v") == "(" and not point:
        return [f"the letter {left[0].text!r} stands before the bracket, so it may be a function of what is in it"]
    if lone and away <= CHOICE_AWAY and left[0].text not in "xXI" and (left[0].text.islower() or related or start.get("v") == "(") and not point \
            and not (left[0].text.isupper() and start.get("v") in MINUS) \
            and (second is None or left[0].x0 - second.x1 > NEXT * size or second.kind != "word"):
        return [f"the letter {left[0].text!r} stands before the math and may belong to it"]
    if left[0].text == ":" and start["t"] == "frac" and away <= 0.5 and second is not None and second.kind == "num" and not second.text and \
            left[0].x0 - second.x1 <= 0.5 * size:
        return ["a colon stands before the math, so this may be only the last part of a ratio"]
    if left[0].text == ":" and away <= 0.4 and second is not None and left[0].x0 - second.x1 <= 0.4 * size and \
            away * size - (left[0].x0 - second.x1) <= 0.12 * size and (second.kind == "num" or len(second.text) == 1 and second.kind == "word"):
        return ["a colon stands before the math, so this may be only the last part of a ratio"]
    if left[0].text in MINUS and second is not None and second.kind == "word" and len(second.text) > 1 and counted and away <= NEXT and \
            left[0].x0 - second.x1 <= NEXT * size and second.text.lower() not in SAFE_BEFORE_DASH:
        return [f"{second.text!r} and a dash stand before the math; it may be a minus sign"]
    if start.get("v") in MINUS and len(items) > 1 and left[0].kind == "word" and len(left[0].text) > 1 and away <= NEXT and related and \
            left[0].text.lower() not in SAFE_BEFORE_DASH:
        return [f"{left[0].text!r} stands before a minus sign and may belong to the math"]
    if start.get("v") == "(" and left[0].kind == "word" and len(left[0].text) > 1 and away <= 0.12:
        return [f"{left[0].text!r} is typed right against the bracket, so it may be the name of what is done"]
    if len(items) > 1 and left[0].kind == "word" and away <= NEXT and (
            left[0].text.lower() in ACTS_ON or left[0].text.lower() == "of" and second is not None and second.text.lower() in ACTS_WITH_OF):
        return ["the words before the math do something to it"]
    if len(items) > 1 and left[0].kind == "word" and away <= NEXT and second is not None and second.kind in ("word", "num") and \
            left[0].x0 - second.x1 <= NEXT * size and (left[0].text.lower() == "of" and does_something(second.text) or
                                                       left[0].text.lower() in ("over", "choose") and (second.kind == "num" or len(second.text) == 1)):
        return ["the words before the math do something to it"]                            # "log of x + 5", "x over 2 + 3", "n choose 2 + 1"
    if len(items) > 1 and (_times_before(left, edge, size) or left[0].text.lower() in WHOLE and
                           {w.text.lower() for w in left[1:8]} & WHOLE and "of" in [w.text.lower() for w in left[1:8]]):
        return ["the words before the math multiply all of it"]                            # "3 times the sum x + 5"
    if left[0].text == "{" and away <= NEXT:
        return ["a brace stands before the math, so this may be a set"]
    comma = False
    for k, w in enumerate(left[:WALK]):
        if edge - w.x1 > NEXT * size:
            break
        low = w.text.lower()
        if w.kind in ("num", "blank"):
            if k == 0 or comma and k == 1:
                break                                      # right beside the math: the edge check looks at that
            signs = [x.text for x in left[k + 1:k + 3]]
            if signs and (signs[0] in RELATIONS or signs[0] in MINUS and signs[-1] in RELATIONS) and \
                    (comma or any(x.text.lower() in NEW for x in left[:k])):
                break                                      # "x = 3 and y = 4": two sums
            if len(items) == 1 and start["t"] == "frac" and k == 1 and w.kind == "num" and not w.text and left[0].text.lower() == "and":
                break                                          # "2/4 and 6/8" are two answers; "5 and 1/2" is one number
            if related or k == 1 and start["t"] in ("num", "mixed", "frac"):
                return [f"{w.text or 'a number'!r} and a word stand before the math, so this may be only its last part"]
            break
        if w.text == "," and k == 0 and related and counted:
            comma, edge = True, w.x0                       # "3 bags, 4 each = 12"
            continue
        if w.kind != "word":
            break
        if low in ALWAYS or low in WITH_EQUALS and related and not (value and low == "to"):
            return [f"the word {w.text!r} before the math may be part of the sum"]
        if low in NOT_BEFORE and not value or low == "opposite" or related and counted and low in NUMBER_WORDS:
            return [f"the word {w.text!r} before the math may be part of the sum"]
        if k == 0 and low in NUMBER_WORDS and len(items) > 1 and (start["t"] in ("id", "sub", "sup") or start.get("v") == "("):
            return [f"the number word {w.text!r} stands before the math and may multiply it"]      # "five q + 84"
        if k == 0 and related and counted and len(low) > 1 and len(low) < 12 and low not in SAFE_BEFORE and not w.text[0].isupper():
            return [f"I do not know if the word {w.text!r} before the math belongs to it"]
        if low in NEW and (value and low not in ("and", "to") or low not in ("and", "for", "to", "in", "at") + (("with",) if counted else ())):
            break
        if k and low[0] != w.text[0]:
            break                                          # a capital letter: a sentence starts there
        edge = w.x0
    return []


def _times_before(left: list[Word], edge: float, size: float) -> bool:
    colon = False
    for w in left[:WALK]:
        if edge - w.x1 > NEXT * size or w.kind != "word" and w.text != ":":
            return False
        if w.text.lower() in ("times", "multiplied") or not colon and w.text.lower() in ("twice", "thrice", "double", "triple", "half"):
            return True
        colon = colon or w.text == ":"                     # "Double facts: 6 + 6"
        edge = w.x0
    return False


def _sum_goes_on(right: list[Word], size: float) -> bool:
    """"5/8 in. + 1/8 in.", "3/4 of a pizza + 1/4", "1/2 of 8 = 4": a unit or a few small words, then the sum goes on."""
    for k, w in enumerate(right[:WALK]):
        after = right[k + 1] if k + 1 < len(right) else None
        if k and w.x0 - right[k - 1].x1 > NEXT * size or w.text[:1].isupper() or w.text.lower() in NEW - {"in", "a", "an", "the"}:
            return False
        if w.text in JOINING or k and w.text in MINUS and (w.x0 - right[k - 1].x1 >= TOUCH * size or right[k - 1].text == "."):
            if w.text in MINUS and after is not None and (after.text in MINUS or after.kind == "word" and len(after.text) > 1):
                return False                                                              # "1/2 of the class - see page 4"
            return after is not None and after.x0 - w.x1 <= SIGN_AWAY * size
        if w.kind == "other" and not (w.text == "." and k and after is not None and (
                after.text in JOINING | MINUS or right[k - 1].text.lower() in SHORT_UNITS and after.text.lower() in SHORT_UNITS)):
            return False
        if w.kind == "num" and right[0].text.lower() != "of":
            return False
    return False


def _closes_a_set(right: list[Word], size: float) -> bool:
    for k, w in enumerate(right[:2 * WALK]):
        if k and w.x0 - right[k - 1].x1 > NEXT * size or w.text == "{":
            return False
        if w.text == "}":
            return True
    return False


def _dots_in_a_row(words: list[Word], size: float) -> int:
    """How many full stops stand here one after the other. Two or three say "and so on"; a long row only leads the eye over the page."""
    count = 0
    for k, w in enumerate(words):
        if w.text != "." or k and max(w.x0 - words[k - 1].x1, words[k - 1].x0 - w.x1) > NEXT * size:
            break
        count += 1
    return count


def _one_number(before: float, after: float, size: float) -> bool:
    """Is the point or comma with this much room before and after it inside one number? A font that keeps digits off the point
    keeps them off it on both sides, so then a little more is allowed after it."""
    return before <= DIGITS_APART * size and after <= (DIGITS_APART + (0.08 if before > 0.05 * size else 0.0)) * size


def _after(right: list[Word], math: Word, part: dict, size: float) -> list[str]:
    edge, related = math.x1, _has_relation(part)
    items = _items(part)
    end = items[-1]
    joined = related or any(n["t"] == "op" and n["v"] in JOINING | MINUS for n in items[1:])
    number = end["t"] in ("num", "mixed", "frac", "text")
    if len(items) > 1 and end["t"] == "id" and end["v"] in ("r", "R") and items[-2]["t"] == "num" and right and right[0].text == "." \
            and right[0].x0 - edge <= 0.3 * size:
        return ["a remainder stands after the math"]
    if not right:
        return []
    first, away = right[0], (right[0].x0 - edge) / size
    second = right[1] if len(right) > 1 else None
    if (strange := signs_beside(first, away, second, (second.x0 - first.x1) / size if second else 0)):
        return strange
    if first.kind == "word" and does_something(first.text) and away <= NEXT and not (first.text[0].isupper() and len(first.text) > 2):
        return [f"{first.text!r} stands after the math and may belong to it"]
    if first.kind == "num" and away <= NEXT and end.get("v") not in RELATIONS and (first.text or end["t"] != "frac"):
        if end["t"] == "id" and end["v"] in ("x", "X") and len(items) > 1 and (items[-2]["t"] in ("num", "mixed", "frac") or items[-2].get("v") == ")"):
            return ["an x with numbers on both sides may be a times sign"]
        if end["t"] == "num" and away <= SPLIT and (len(first.text) == 3 or away <= DIGITS_APART) or not _own_sum(right, size):
            return ["another number stands right after the math"]
    if first.text in (".", ",") and end["t"] == "num" and second is not None and second.kind == "num" and \
            _one_number(away * size, second.x0 - first.x1, size):
        return ["more digits stand right after the last number"]
    if first.text in MINUS and second is None and away <= NEXT and end.get("v") not in RELATIONS:
        return ["the line ends on a minus sign, so the math may go on in the next one"]
    if away <= NEXT and (first.text == ELLIPSIS or 2 <= _dots_in_a_row(right, size) <= 3):
        return ["dots stand right after the math, so something may be left out"]
    if first.text in JOINING and away <= SIGN_AWAY and end.get("v") not in RELATIONS:
        return [f"the sign {first.text!r} stands after the math, so this may be only its first part"]
    if not (second is not None and second.text == ")") and times_dot(first, away, second, (second.x0 - first.x1) / size if second else 0):
        return ["a dot stands after the math with the same room on both sides; it may be a times sign"]
    if first.text == "a" and away <= NEXT and (related or second is None or second.kind != "word" or second.x0 - first.x1 > NEXT * size):
        return ["the letter a after the math may belong to it"]                                           # "F = m a"
    if end["t"] in ("frac", "mixed") and first.kind == "word" and len(first.text) == 1 and first.text not in "Ia" and away <= NEXT and not (
            second is not None and second.text in (".", ")") and second.x0 - first.x1 <= TOUCH * size and len(right) > 2 and
            (right[2].kind != "word" or second.text == ")")):                                       # "1/4   c. 1/2" is the next answer to pick
        return [f"the letter {first.text!r} after the fraction may belong to it"]                       # "5/8 x + 1/8 x"
    if first.text in DOTS and away <= NEXT and second is not None and second.kind in ("num", "word") and second.x0 - first.x1 <= NEXT * size:
        return ["a dot stands after the math; it may be a times sign"]
    if first.text in MINUS and second is not None and TOUCH < away <= SIGN_AWAY and TOUCH * size < second.x0 - first.x1 <= SIGN_AWAY * size \
            and second.kind in ("num", "blank") and end.get("v") not in RELATIONS:
        return ["a minus sign stands after the math, so this may be only its first part"]
    if first.kind == "blank" and first.x1 - first.x0 <= SHORT_LINE * size and away <= 0.6 and end.get("v") not in RELATIONS:
        return ["a short line stands after the math; a digit or a sign may be missing there"]
    if first.text == ":" and end["t"] in ("frac", "mixed") and away <= 0.5 and second is not None and second.kind == "num" and \
            second.x0 - first.x1 <= 0.5 * size:
        return ["a colon stands after the math, so this may be only the first part of a ratio"]
    if first.text == ":" and away <= 0.4 and second is not None and second.x0 - first.x1 - (first.x0 - edge) <= 0.12 * size and \
            second.kind in ("num", "word") and end["t"] in ("num", "id"):
        return ["a colon stands after the math, so this may be only the first part of a ratio"]
    if end["t"] == "id" and len(items) > 1 and items[-2].get("v") in RELATIONS and first.text in (".", ")") and away <= 0.2 and \
            second is not None and second.x0 - first.x1 >= WORD_GAP * size and (second.kind != "word" or len(second.text) == 1):
        return ["the last letter may be the name of an answer to pick"]
    low, then = first.text.lower(), [x.text.lower() for x in right[1:4]]
    if first.text == "}" and away <= NEXT or first.text == "," and end["t"] in ("frac", "mixed") and _closes_a_set(right, size):
        return ["a brace stands after the math, so this may be part of a set"]
    closed = end.get("v") in CLOSING                       # "[5/8] in - [1/8] in"
    if (number or closed) and first.kind == "word" and away <= NEXT and (not related or low == "of") and _sum_goes_on(right, size):
        return ["a sign stands a few words after the math, so this may be only the first part of the sum"]
    if (number or closed) and first.text in INCH_MARKS and away <= NEXT and not related and second is not None and \
            second.text in JOINING | MINUS and second.x0 - first.x1 <= SIGN_AWAY * size and len(right) > 2 and \
            right[2].x0 - second.x1 <= SIGN_AWAY * size:
        return ["a sign stands after the measure, so this may be only the first part of the sum"]       # '5/8" - 1/8"'
    if related and first.kind == "word" and away <= NEXT:
        if low == "in" and (second is None or second.kind != "word" or second.x0 - first.x1 > NEXT * size):
            return ["the word 'in' may be inches"]
        if low in UNIT_NAMES:
            return [f"the word {first.text!r} after the math may be its unit"]
        if low in ("or", "and", "but") and (then[:1] and (then[0] in ("less", "more", "greater", "fewer", "equal", "under", "over", "below", "above", "up") or
                                            then[0] in RELATIONS) or then[:1] == ["a"] and PLACES.fullmatch((then + ["", ""])[1])):
            return ["the words after the math go on with it"]
        if low == "at" and then[:1] in (["least"], ["most"]) or low == "to" and then[:1] == ["the"] and PLACES.fullmatch((then + ["", ""])[1]):
            return ["the words after the math go on with it"]
        if low in STEPS and away <= 0.5 and any(x.kind in ("num", "blank") for x in right[1:4]):
            return [f"the word {first.text!r} after the math may be part of the sum"]
    if first.text == "(" and then[:1] == ["mod"] or low == "mod" and away <= NEXT:
        return ["a mod stands after the math"]
    if low == "in" and number and joined and away <= NEXT and (second is None or second.kind != "word"):
        return ["the word 'in' may be inches"]
    if low in SHORT_UNITS and len(low) > 1 and low != "in" and number and joined and away <= NEXT and (second is None or second.kind != "word"):
        return [f"the word {first.text!r} after the math may be its unit"]                      # "3/4 hr + 1/2 hr"
    if related and end["t"] == "text" and end["v"] != BLANK and first.kind in ("num", "blank") and away <= NEXT:
        return ["another number stands after the unit, so this may be only the first part of the measure"]
    listed = True                                          # only "and", "or", "with" and commas so far
    for k, w in enumerate(right[:WALK + 1]):
        if w.x0 - edge > NEXT * size:
            break
        after = right[k + 1] if k + 1 < len(right) else None
        near = after is not None and after.x0 - w.x1 <= NEXT * size
        low = w.text.lower()
        if related and low in REMAINDER or number and low in ("r", "rem") and near and after.kind in ("num", "blank"):
            return ["a remainder stands after the math"]
        if w.kind != "word":
            if w.text == "(" and k == 0 and near:
                edge, listed = w.x1, False
                continue
            if w.text == "," and near:
                edge = w.x1
                continue
            if listed and k and related and (w.kind in ("num", "blank") or w.text in MINUS and near and after.kind == "num") and \
                    not _own_sum(right[k:] if w.text not in MINUS else right[k + 1:], size):
                return ["more numbers stand after the math, so this may be only the first answer"]
            if k and any(x.kind == "word" and x.text.lower() not in NEW for x in right[:k]) and \
                    (w.kind in ("num", "blank") and related or w.text in JOINING or w.text in MINUS and near and
                     w.x0 - edge > 0.12 * size and abs((after.x0 - w.x1) - (w.x0 - edge)) <= 0.2 * size) and \
                    number and not any(x.text in ",(" or x.text.lower() in NEW or x.text[:1].isupper() for x in right[:k]):
                return ["the line goes on with more numbers or signs, so this may be only the first part of the sum"]
            break
        if k == 0:
            place = PLACES.fullmatch(low)
            if low == "times" and end["t"] != "id" and near and after.text.lower() in ("the", "as") and \
                    not any(x.text.lower() in VALUE_WORDS for x in right[2:4]):
                break                                      # "= 220 times the normal dose" says how big it is
            if low in OPS_ALWAYS or joined and (low in OPS_AFTER and not (low == "by" and near and after.text.endswith("ing")) or place):
                return [f"the word {w.text!r} after the math may be part of the sum"]
            if low == "all" and near and after.text.lower() in OPS_ALWAYS | {"over", "times", "to"}:
                return ["the words after the math do something to all of it"]                        # "q + 84 all squared"
            if low == "to" and [x.text.lower() for x in right[1:2]] == ["the"] and any(x.text.lower() == "power" for x in right[2:5]):
                return ["a power in words stands after the math"]
            if related and low not in SAFE_AFTER and not w.text[0].isupper() and len(low) < 12 and not low.startswith("our"):
                return [f"I do not know if the word {w.text!r} after the math belongs to it"]
        if low not in ("and", "or", "with"):
            listed = False
        if w.text[0].isupper() or low in ("x", "y") and k:
            break
        edge = w.x1
    return []


def _fraction_column(page: PageContent, printed: list[dict], used: set[int]) -> list[str]:
    """Fractions set under each other with a sign and a long line below are one sum: one of them alone says too little."""
    from .rules import vbox
    if len(printed) != 1:
        return []
    items = _items(printed[0])
    if len(items) > 2 or items[-1]["t"] not in ("frac", "mixed") or len(items) == 2 and not (items[0]["t"] == "op" and items[0]["v"] in SUM_SIGNS):
        return []
    marks = [page.glyphs[i] for i in used]
    size = max(g.size for g in marks)
    x0, x1 = min(vbox(g).x0 for g in marks), max(vbox(g).x1 for g in marks)
    y0, y1 = min(vbox(g).y0 for g in marks), max(vbox(g).y1 for g in marks)
    for ln in page.lines:
        a, low, b, high = ln.bbox
        if not (ln.visible and ln.kind == "hbar" and a <= x0 + 0.5 * size and b >= x1 - 0.5 * size and x1 - x0 < b - a <= COLUMN_WIDE * size
                and 0 <= y0 - (low + high) / 2 + 0.3 * size <= COLUMN_TALL * size):
            continue
        top = y1 + COLUMN_TALL * size
        near = [g for g in page.marks_near((low + high) / 2, top) if a - size <= vbox(g).x0 and vbox(g).x1 <= b + size and vbox(g).y0 >= low]
        # The sign stands beside this fraction or beside one under it, never higher up.
        signs = [g for g in near if g.ch in SUM_SIGNS and vbox(g).y1 <= y1 and (vbox(g).x1 <= x0 + 0.2 * size or g.i in used)]
        others = [g for g in near if g.i not in used and (g.ch or "").isdigit()]
        if signs and others:
            return ["fractions stand under each other with a sign and a line below, so this may be only one part of a sum"]
    return []


def _tall_brace(page: PageContent, printed: list[dict], used: set[int]) -> list[str]:
    """f(x) = and a tall brace before two or more lines: each line alone is only one case."""
    from .rules import vbox
    ids = glyph_ids(printed[0])
    if not ids:
        return []
    size = max(page.glyphs[i].size for i in ids)
    x0 = min(vbox(page.glyphs[i]).x0 for i in ids)
    y0, y1 = min(vbox(page.glyphs[i]).y0 for i in ids), max(vbox(page.glyphs[i]).y1 for i in ids)
    for g in page.marks_near(y0 - 3 * size, y1 + 3 * size):
        b = vbox(g)
        if g.i not in used and (g.ch in BRACE_PARTS or g.ch == "{" and g.size >= 1.4 * size) and -0.3 * size <= x0 - b.x1 <= 1.5 * size:
            return ["a tall brace stands before the math, so this may be only one of its lines"]
    return []


def _bare(page: PageContent, line, level: float, size: float) -> bool:
    """A short line on the writing line with nothing standing on it: room for one missing digit or sign."""
    from .rules import vbox
    a, y0, b, y1 = line.bbox
    return line.visible and line.kind == "hbar" and 0.25 * size <= b - a <= SHORT_LINE * size and -0.35 * size <= (y0 + y1) / 2 - level <= 0.1 * size \
        and not any(min(vbox(g).x1, b) - max(vbox(g).x0, a) > 0.25 * (b - a) for g in page.marks_near(level - 0.2 * size, level + size))


def _short_lines(page: PageContent, part: dict, size: float) -> list[str]:
    """A short line on the writing line inside the math, with nothing standing on it, is a missing digit ("15 + 3_ = 47")."""
    from .rules import vbox
    used = set(blank_lines(part))
    kids = [n for n in _items(part) if n["t"] in ("num", "id", "op", "text") and n.get("g")]
    if not kids:
        return []
    marks = [page.glyphs[i] for n in kids for i in n["g"]]
    levels = [g.origin[1] for g in marks if g.size >= 0.9 * size]
    if not levels:
        return []
    level = _usual(levels)
    x0, x1 = min(vbox(g).x0 for g in marks), max(vbox(g).x1 for g in marks)
    for k, ln in enumerate(page.lines):
        if k not in used and x0 < (ln.bbox[0] + ln.bbox[2]) / 2 < x1 and _bare(page, ln, level, size):
            return ["a short line inside the math may stand for a missing digit or sign"]
    return []


def _wrapped(page: PageContent, first: dict, last: dict) -> list[str]:
    """A sentence that goes on from the line above ("What is 5 less than / 12 + 3?") or into the line below ("y = 5 / more than x")."""
    out = []
    for part, up in ((first, True), (last, False)):
        line = _line(page, part)
        if line is None:
            continue
        words, at, _, size = line
        near = words[at - 1] if up and at else words[at + 1] if not up and at + 1 < len(words) else None
        if near is not None and (words[at].x0 - near.x1 if up else near.x0 - words[at].x1) <= 2 * NEXT * size:
            continue                                       # something else stands between the math and the end of its line
        chain = _next_line(page, part, words[at], size, up)
        if up and chain and chain[-1].lower() in GOES_ON:
            out.append(f"the line above ends with {chain[-1]!r}, so the math may go on from there")
        if not up and chain and chain[0].lower() in WENT_ON and chain[0][0].islower():
            out.append(f"the line below starts with {chain[0]!r}, so the math may go on there")
    return out


def _next_line(page: PageContent, part: dict, math: Word, size: float, up: bool) -> list[str]:
    """The words of the closest printed line above (or below) that runs over the start of the math's line."""
    from .rules import vbox
    ids = [i for i in glyph_ids(part) if page.glyphs[i].size >= 0.9 * size]
    if not ids:
        return []
    ys = [page.glyphs[i].origin[1] for i in ids]
    lo, hi = (max(ys) + 0.8 * size, max(ys) + 2.0 * size) if up else (min(ys) - 2.0 * size, min(ys) - 0.8 * size)
    marks = [g for g in page.marks_near(lo - size, hi + size) if lo <= g.origin[1] <= hi and (g.ch or "").strip()]
    if not marks:
        return []
    level = min(g.origin[1] for g in marks) if up else max(g.origin[1] for g in marks)
    row = sorted((g for g in marks if abs(g.origin[1] - level) <= 0.12 * size), key=lambda g: vbox(g).x0)
    runs: list[list] = [[row[0]]]
    for a, b in zip(row, row[1:]):
        if vbox(b).x0 - vbox(a).x1 > NEXT * size:
            runs.append([])
        runs[-1].append(b)
    for run in runs:
        if vbox(run[0]).x0 <= math.x1 + size and vbox(run[-1]).x1 >= math.x0 - size:
            words = [run[0].ch]
            for a, b in zip(run, run[1:]):
                if vbox(b).x0 - vbox(a).x1 > WORD_GAP * size or a.ch.isalpha() != b.ch.isalpha():
                    words.append("")
                words[-1] += b.ch
            return words
    return []


# ------------------------------------------------------------------ inside the math

def _span(page: PageContent, node: dict) -> tuple[float, float] | None:
    from .rules import vbox
    boxes = [(vbox(page.glyphs[i]).x0, vbox(page.glyphs[i]).x1) for i in glyph_ids(node)]
    boxes += [(page.lines[k].bbox[0], page.lines[k].bbox[2]) for k in blank_lines(node)]
    boxes += [(n["bar"][0], n["bar"][2]) for n in _walk(node) if n["t"] == "frac" and n["bar"]]
    return (min(b[0] for b in boxes), max(b[1] for b in boxes)) if boxes else None


def _gap(page: PageContent, a: dict, b: dict) -> float | None:
    one, two = _span(page, a), _span(page, b)
    return two[0] - one[1] if one and two else None


def _far_apart(page: PageContent, part: dict, size: float) -> list[str]:
    kids = _items(part)
    spans = [_span(page, n) for n in kids]
    if len(kids) < 2 or None in spans:
        return []
    gaps = [(b[0] - a[1]) / size for a, b in zip(spans, spans[1:])]
    relation = [n["t"] == "op" and n["v"] in RELATIONS for n in kids]
    for k, gap in enumerate(gaps):
        a, b = kids[k], kids[k + 1]
        if b["t"] == "op" and b["v"] in RELATIONS:
            continue                                       # no sum starts with "=", so what is before it belongs to it
        if a.get("v") == "=" and (gap < ANSWER or b["t"] == "frac" or b.get("v") == BLANK):
            continue
        others = sorted(gaps[:k] + gaps[k + 1:])
        if gap >= APART and (not others or gap > EVEN * max(others[-1], 0.0)):
            return ["a wide space splits the math, so its two sides may not belong together"]
        if gap >= APART and BLANK not in (a.get("v"), b.get("v")) and gap > EVEN * others[len(others) // 2]:
            return ["wide spaces split the math, so its parts may not belong together"]
        if "op" in (a["t"], b["t"]) and not (a.get("v") in (")", "]") and b["t"] != "op" or b.get("v") in ("(", "[") and a["t"] != "op"
                                             or a["t"] != "op" and b.get("v") in MINUS and _tight_sign(gaps, k)):
            continue
        if any(n["t"] == "text" and n["v"] != BLANK for n in (a, b)):
            continue                                       # "5 meters", "25% of 80"
        if gap >= PRODUCT_GAP:
            return ["two parts with no sign between them stand apart"]
        if gap >= SMALL_GAP and any(relation[:k + 1]) and any(relation[k + 1:]):
            return ["two equations may stand side by side here"]
    return []


def _tight_sign(gaps: list[float], k: int) -> bool:
    """The sign after gap k holds on to the number behind it and stands off from what is before it: "= 3   -x"."""
    return gaps[k] >= SMALL_GAP and k + 1 < len(gaps) and gaps[k + 1] <= 0.5 * gaps[k] - 0.05


def _line_under_a_sign(page: PageContent, tree: dict, used: set[int]) -> list[str]:
    """Word's way to type "less than or equal to" is an underlined "<". A line under more than the sign is an underline."""
    from .rules import vbox
    for node in _walk(tree):
        if node["t"] != "op" or node["v"] not in "<>+-\u2212=~" or len(node["g"]) != 1:
            continue
        g = page.glyphs[node["g"][0]]
        b, size = vbox(g), g.size
        for ln in page.lines:
            x0, y0, x1, y1 = ln.bbox
            if ln.visible and ln.kind == "hbar" and x1 - x0 <= b.w + 0.7 * size and x0 <= b.cx <= x1 and \
                    min(x1, b.x1) - max(x0, b.x0) >= 0.6 * b.w and -0.45 * size <= (y0 + y1) / 2 - g.origin[1] <= 0.95 * size:
                return [f"a line is drawn at the sign {node['v']!r}, so it may be another sign"]
        for h in page.marks_near(g.origin[1] - 0.5 * size, g.origin[1] + 0.5 * size):
            if h.i not in used and h.ch == "_" and min(vbox(h).x1, b.x1) - max(vbox(h).x0, b.x0) >= 0.5 * b.w:
                return [f"a line is typed under the sign {node['v']!r}, so it may be another sign"]
    return []


def _colons(page: PageContent, row: dict) -> list[str]:
    kids = row["c"]
    for k in range(1, len(kids) - 1):
        if kids[k]["t"] != "op" or kids[k]["v"] != ":":
            continue
        if any(n.get("v") == "{" for n in kids[:k]):
            return ["a colon inside braces says 'such that'; it is no ratio"]
        a, c, b = _span(page, kids[k - 1]), _span(page, kids[k]), _span(page, kids[k + 1])
        if None in (a, b, c):
            continue
        size = page.glyphs[kids[k]["g"][0]].size
        if (b[0] - c[1]) - (c[0] - a[1]) > 0.12 * size:
            return ["a colon with a space only after it ends a phrase; it is no ratio"]
    return []


def _split_thousands(page: PageContent, row: dict) -> list[str]:
    """1 , 250 with hardly any room around the comma is one number, whatever the reader made of it."""
    for a, c, b in zip(row["c"], row["c"][1:], row["c"][2:]):
        if c.get("v") in (",", ".") and a["t"] == b["t"] == "num" and (c["v"] == "." or len(b["v"]) == 3 and b["v"].isdigit() and len(a["v"]) <= 3):
            left, mid, right = _span(page, a), _span(page, c), _span(page, b)
            if None not in (left, mid, right) and right[0] - mid[1] <= DIGITS_APART * page.glyphs[c["g"][0]].size:
                return ["a comma with digits right on both sides belongs inside one number"]
    return []


def _signs_in_a_row(row: dict) -> list[str]:
    for a, b in zip(row["c"], row["c"][1:]):
        if a["t"] == b["t"] == "op" and "/" in (a["v"], b["v"]) and (a["v"] in "+-\u2212\u2013/" and b["v"] in "+-\u2212\u2013/"):
            return ["signs typed one after the other (like +/-) may be one sign"]
        if a["t"] == b["t"] == "op" and a["v"] in MINUS | {"="} and b["v"] == ">" or a.get("v") == "<" and b.get("v") in MINUS | {"="} and b["t"] == "op" \
                and b["v"] == "=":
            return ["signs typed one after the other (like ->) may be an arrow or one sign"]
    kids = row["c"]
    for k in range(len(kids) - 3):
        if kids[k].get("v") in ("<", "\u2220") and all(n["t"] == "id" and n["v"].isupper() for n in kids[k + 1:k + 4]):
            return ["three capital letters after < may name an angle"]
    return []


def _letter_or_times(page: PageContent, row: dict) -> list[str]:
    """"(x + 1) x 3": a letter x with spaces around it, between two things that can be multiplied, may be a times sign."""
    from .rules import between_operands
    if any(between_operands(row["c"], k, page.glyphs, letters=True) for k in range(1, len(row["c"]) - 1)):
        return ["the letter x stands where a times sign could stand"]
    kids = row["c"]
    if any(b.get("v") in ("O", "o") and a["t"] == c["t"] == "num" for a, b, c in zip(kids, kids[1:], kids[2:])):
        return ["the letter O stands between two numbers; it may be a circle to write a sign in"]
    return []


def _ordinals(row: dict) -> list[str]:
    """"the 3rd = 27" and "90\u00ba": a number with a raised or typed ending is a place in a row, or a badly typed degree sign."""
    from .rules import ORDINALS
    if any(a["t"] == "num" and b.get("v") in ORDINALS | {"\u00ba", "\u00aa"} for a, b in zip(row["c"], row["c"][1:])):
        return ["a number with an ending like 3rd is not a plain number"]
    return []


def _cut_word(page: PageContent, row: dict) -> list[str]:
    from .rules import FUNCTION_NAMES
    for a, b in zip(row["c"], row["c"][1:]):
        if b["t"] == "sup" and b["b"]["t"] == "id" and a["t"] == "text" and a["v"] != BLANK and a["v"].lower() not in FUNCTION_NAMES:
            left, right = _span(page, a), _span(page, b)
            if left and right and right[0] - left[1] <= WORD_GAP * page.glyphs[b["b"]["g"][0]].size:
                return ["a word before a power was cut at its last letter"]
        if a["t"] == "sup" and b["t"] == "root" and a["e"]["t"] == "num":
            left, right = _span(page, a), _span(page, b)
            if left and right and right[0] - left[1] <= TOUCH * page.glyphs[b["g"][0]].size:
                return ["the small number right before the root sign may be the root's index"]
    return []
