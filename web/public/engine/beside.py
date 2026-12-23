"""What stands beside the math on its printed line. (job 050, reviewer round 6)

A sum can be read right mark by mark and still be wrong, because the page says more: "20 divided by 4 = 5" is not "four
equals five", "5 feet 6 inches = 66 inches" is not "six inches equals sixty six inches", and in "a. x = 3    b. x = 4"
the "b" is not part of the first answer. Every test here only lowers a reading to "can't tell"; none changes what is read.

- a word operation, or a number with its word, just before the math ("divided by", "5 feet")
- a word and then a number, a blank or a sign just after it ("= 4 tens 7 ones", "3/4 cup + ...")
- parts of one line that stand far apart ("x = 3    y = 4", "= 7    T   F")
- a line under a sign ("<" underlined is a typed "less than or equal to")
- a colon after a value ("When x = 3: 2x + 1"), signs typed as "+/-", a word cut in front of a power
"""
from __future__ import annotations

from dataclasses import dataclass

from .answers import blank_lines
from .glyphs import PageContent
from .tree import BLANK, children, glyph_ids, printed_lines

WORD_GAP = 0.17       # letters closer than this (em) are one word
NEXT = 1.3            # the next word on the line is at most this far away, em
APART = 0.75          # a space this wide (em) inside the math is no word space
ANSWER = 1.0          # ... after an "=" people leave room for the answer, so it takes this much there
PRODUCT_GAP = 0.45    # two parts with no sign between them stand closer than this, em
SMALL_GAP = 0.2       # ... and this close when both sides of the space have their own "="
EVEN = 1.6            # a wide space is fine when the other spaces on the line are nearly as wide (this many times)
TOUCH = 0.1
WALK = 5              # how many words are looked at on each side
RELATIONS = set("=<>\u2264\u2265\u2260\u2248")
JOINING = set("+\u00d7\u00f7*/\u00b7\u22c5=<>\u2264\u2265\u2260\u2248")
MINUS = set("-\u2212\u2013")
ELLIPSIS = "\u2026"
# Words that do something to the number after them. The first group always does; the second only when the math has an "=".
ALWAYS = {"negative", "minus", "plus", "times", "sqrt", "squared", "cubed", "divided", "multiplied"}
WITH_EQUALS = {"by", "than", "over", "from", "per", "less", "more", "of", "root", "half", "twice", "double", "triple", "to", "added",
               "subtracted"}
# Words that start something new, so what stands on the other side of them is its own sum.
NEW = {"and", "or", "so", "then", "if", "when", "where", "while", "because", "since", "but", "thus", "therefore", "hence", "with", "in",
       "into", "find", "solve", "is", "are", "was", "means", "gives", "let", "given", "that", "for", "at", "on", "as", "has", "have",
       "the", "a", "an", "we", "you", "it", "to", "using", "which"}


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
    for k, part in enumerate(printed):
        line = _line(page, part)
        if line is None:
            continue
        words, first, last, size = line
        if k == 0:
            out += _before(words[:first][::-1], words[first:last + 1], part, size)
        if k == len(printed) - 1:
            out += _after(words[last + 1:], words[last], part, size)
        out += _far_apart(page, part, size)
    out += _line_under_a_sign(page, tree, used)
    for row in _rows(tree):
        out += _colons(page, row) + _signs_in_a_row(row) + _cut_word(page, row) + _letter_or_times(page, row) + _ordinals(row)
    return out


def _walk(node: dict):
    yield node
    for c in children(node):
        yield from _walk(c)


def _rows(tree: dict):
    return (n for n in _walk(tree) if n["t"] == "row")


# ------------------------------------------------------------------ the printed line

def _line(page: PageContent, part: dict) -> tuple[list[Word], int, int, float] | None:
    """The printed line of this part of the math as words, and where the math starts and ends in it."""
    from .rules import Box, vbox
    ids = [i for i in glyph_ids(part) if (page.glyphs[i].ch or "").strip()]
    if not ids:
        return None
    size = max(page.glyphs[i].size for i in ids)
    bar = next((n["bar"] for n in ([part] if part["t"] != "row" else part["c"]) if n["t"] == "frac" and n["bar"]), None)
    on = [page.glyphs[i].origin[1] for i in ids if page.glyphs[i].size >= 0.9 * size]
    level = max(set(on), key=on.count)
    if bar and not any(n["t"] in ("num", "id", "op", "text") and n.get("g") for n in ([part] if part["t"] != "row" else part["c"])):
        level = (bar[1] + bar[3]) / 2 - 0.25 * size           # only a stacked fraction: the text beside it is level with its bar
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
              and 1.2 * size <= ln.bbox[2] - ln.bbox[0] <= 25 * size and (ln.bbox[2] <= x0 + 0.5 or ln.bbox[0] >= x1 - 0.5)]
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


def _before(left: list[Word], math: list[Word], part: dict, size: float) -> list[str]:
    """left: the words before the math, nearest first."""
    edge, related = math[0].x0, _has_relation(part)
    items = _items(part)
    start = items[0]
    value = len(items) > 1 and items[1].get("v") in RELATIONS and start["t"] in ("id", "sub")      # "x = 4" gives a value
    if left and left[0].text == ELLIPSIS and edge - left[0].x1 <= NEXT * size:
        return ["dots stand right before the math, so something may be left out"]
    if start["t"] == "op" and start["v"] in JOINING - RELATIONS and left and left[0].kind in ("word", "num") and edge - left[0].x1 <= NEXT * size:
        return [f"the math starts with {start['v']!r} but something stands before it"]
    if left and left[0].text in ("x", "X") and edge - left[0].x1 <= NEXT * size:
        return ["an x stands right before the math; it may be a times sign"]
    for k, w in enumerate(left[:WALK]):
        if edge - w.x1 > NEXT * size:
            break
        low = w.text.lower()
        if w.kind in ("num", "blank"):
            if k == 0:
                break                                      # right beside the math: the edge check looks at that
            signs = [x.text for x in left[k + 1:k + 3]]
            if signs and (signs[0] in RELATIONS or signs[0] in MINUS and signs[-1] in RELATIONS) and any(x.text.lower() in NEW for x in left[:k]):
                break                                      # "x = 3 and y = 4": two sums
            if related or k == 1 and start["t"] in ("num", "mixed", "frac"):
                return [f"{w.text or 'a number'!r} and a word stand before the math, so this may be only its last part"]
            break
        if w.kind != "word":
            break
        if low in ALWAYS or low in WITH_EQUALS and related and not (value and low == "to"):
            return [f"the word {w.text!r} before the math may be part of the sum"]
        if low in NEW and (value and low not in ("and", "to") or low not in ("and", "for", "to", "in", "at")):
            break
        if k and low[0] != w.text[0]:
            break                                          # a capital letter: a sentence starts there
        edge = w.x0
    return []


def _after(right: list[Word], math: Word, part: dict, size: float) -> list[str]:
    edge, related = math.x1, _has_relation(part)
    end = _items(part)[-1]
    if right and right[0].text == ELLIPSIS and right[0].x0 - edge <= NEXT * size:
        return ["dots stand right after the math, so something may be left out"]
    number = end["t"] in ("num", "mixed", "frac", "text")
    for k, w in enumerate(right[:WALK]):
        if w.x0 - edge > NEXT * size:
            break
        after = right[k + 1] if k + 1 < len(right) else None
        near = after is not None and after.x0 - w.x1 <= NEXT * size
        if w.kind != "word":
            if k and (w.kind in ("num", "blank") and related or w.text in JOINING or w.text in MINUS and near and
                      w.x0 - edge > 0.12 * size and abs((after.x0 - w.x1) - (w.x0 - edge)) <= 0.2 * size):
                return ["the line goes on with more numbers or signs, so this may be only the first part of the sum"]
            break
        low = w.text.lower()
        if number and low in ("r", "remainder", "rem") and near and after.kind in ("num", "blank"):
            return ["a remainder stands after the math"]
        if not number or low in NEW or w.text[0].isupper() or low in ("x", "y") and k:
            break
        edge = w.x1
    return []


# ------------------------------------------------------------------ inside the math

def _span(page: PageContent, node: dict) -> tuple[float, float] | None:
    from .rules import vbox
    boxes = [(vbox(page.glyphs[i]).x0, vbox(page.glyphs[i]).x1) for i in glyph_ids(node)]
    boxes += [(page.lines[k].bbox[0], page.lines[k].bbox[2]) for k in blank_lines(node)]
    boxes += [(n["bar"][0], n["bar"][2]) for n in _walk(node) if n["t"] == "frac" and n["bar"]]
    return (min(b[0] for b in boxes), max(b[1] for b in boxes)) if boxes else None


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
        a, c, b = _span(page, kids[k - 1]), _span(page, kids[k]), _span(page, kids[k + 1])
        if None in (a, b, c):
            continue
        size = page.glyphs[kids[k]["g"][0]].size
        if (b[0] - c[1]) - (c[0] - a[1]) > 0.12 * size:
            return ["a colon with a space only after it ends a phrase; it is no ratio"]
    return []


def _signs_in_a_row(row: dict) -> list[str]:
    for a, b in zip(row["c"], row["c"][1:]):
        if a["t"] == b["t"] == "op" and "/" in (a["v"], b["v"]) and (a["v"] in "+-\u2212\u2013/" and b["v"] in "+-\u2212\u2013/"):
            return ["signs typed one after the other (like +/-) may be one sign"]
    return []


def _letter_or_times(page: PageContent, row: dict) -> list[str]:
    """"(x + 1) x 3": a letter x with spaces around it, between two things that can be multiplied, may be a times sign."""
    from .rules import between_operands
    if any(between_operands(row["c"], k, page.glyphs, letters=True) for k in range(1, len(row["c"]) - 1)):
        return ["the letter x stands where a times sign could stand"]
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
