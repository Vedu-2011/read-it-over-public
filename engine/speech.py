"""Tree -> spoken words, and spoken words -> tree (the checker reads its own speech back).

Spoken style (docs/CONTRACTS.md, "Spoken style"): fractions are read the way a teacher reads them. A whole number
over 2-20 or 100 is said with ordinal words ("four fourths", "one half", "three fourths", never "quarters"); mixed
numbers are "two and three fourths". Everything else keeps "over" ("two over one", "x over four"). Bigger fractions
get "begin fraction ... over ... end fraction" so the reading is never ambiguous.

Ordinal words are only used when they can't be heard two ways: "twenty fourths" could be 20/4 or 1/24, "one hundred
fourths" could be 100/4 or 1/104, and "twenty one hundredths" could be 21/100 or 20 one-hundredths. Those keep "over".
The parser refuses those same readings, and to_speech reads its own words back: if they don't give the same tree,
that fraction is said with "over" instead.

fraction_style="over" gives the Massachusetts answer-key wording ("seven over four") for every fraction.
"""
from __future__ import annotations

import re

from .tree import BLANK, OP_CANON, UNIT_BY_WORD, UNIT_WORDS, canonical, children, leaf, row

ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
        "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = [(10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")]

OP_WORDS = {
    "+": "plus", "\u2212": "minus", "\u00d7": "multiplied by", "\u00f7": "divided by", "=": "equals",
    "<": "is less than", ">": "is greater than", "\u2264": "is less than or equal to",
    "\u2265": "is greater than or equal to", "\u2260": "is not equal to", "(": "open parenthesis",
    ")": "close parenthesis", "[": "open bracket", "]": "close bracket", "{": "open brace", "}": "close brace", ".": "point", "%": "percent",
    "$": "dollars", "\u00b0": "degrees", ",": "comma", "\u2192": "maps to", "!": "factorial", ":": "to",
}
# Absolute value bars: the same mark opens and closes, so the words say which one it is.
BAR_OPEN, BAR_CLOSE = "absolute value of", "end absolute value"
# reading back: longest phrases first; "times" is an accepted synonym of "multiplied by"
PHRASE_OPS = sorted([(w.split(), op) for op, w in OP_WORDS.items() if op != "."] +
                    [(["times"], "\u00d7"), (["dollar"], "$"), (BAR_OPEN.split(), "|"), (BAR_CLOSE.split(), "|")],
                    key=lambda p: -len(p[0]))
# A unit right after a number is said the way a teacher says it: "12 cm" is "twelve centimeters". (UNIT_WORDS)


FRACTION_STYLES = ("teacher", "over")

# bottom number -> (singular, plural)
ORDINALS = {2: ("half", "halves"), 3: ("third", "thirds"), 4: ("fourth", "fourths"), 5: ("fifth", "fifths"),
            6: ("sixth", "sixths"), 7: ("seventh", "sevenths"), 8: ("eighth", "eighths"), 9: ("ninth", "ninths"),
            10: ("tenth", "tenths"), 11: ("eleventh", "elevenths"), 12: ("twelfth", "twelfths"),
            13: ("thirteenth", "thirteenths"), 14: ("fourteenth", "fourteenths"), 15: ("fifteenth", "fifteenths"),
            16: ("sixteenth", "sixteenths"), 17: ("seventeenth", "seventeenths"),
            18: ("eighteenth", "eighteenths"), 19: ("nineteenth", "nineteenths"), 20: ("twentieth", "twentieths"),
            100: ("hundredth", "hundredths")}
ORDINAL_WORDS = {w: (d, k == 1) for d, pair in ORDINALS.items() for k, w in enumerate(pair)}  # word -> (bottom, plural)


class SpeechError(ValueError):
    pass


def _whole(v: str) -> int | None:
    """A whole number written plainly ("0", "12"; not "012", "1,2", "2.5")."""
    if not v.isdigit() or (len(v) > 1 and v[0] == "0"):
        return None
    return int(v)


def ordinal_allowed(top: int, bottom: int) -> bool:
    """Can top/bottom be said with ordinal words without a second meaning?"""
    if bottom not in ORDINALS:
        return False
    try:
        top_words = _int_words(top)
    except SpeechError:
        return False
    last = top_words[-1]
    if bottom == 100:
        # "twenty one hundredths" could be 20 one-hundredths; only one-word tops are safe
        return len(top_words) == 1
    if last in ("hundred", "thousand", "million", "billion"):
        return False          # "one hundred fourths" vs one hundred-fourths (1/104)
    if last in _TEN and bottom < 10:
        return False          # "twenty fourths" vs twenty-fourths (1/24)
    return True


def _ordinal_parts(node: dict) -> tuple[int, int] | None:
    n, d = node["n"], node["d"]
    if n["t"] != "num" or d["t"] != "num":
        return None
    top, bottom = _whole(n["v"]), _whole(d["v"])
    if top is None or bottom is None or not ordinal_allowed(top, bottom):
        return None
    return top, bottom


# ------------------------------------------------------------------ numbers

_GROUPED = re.compile(r"\d{1,3}(,\d{3})+(\.\d+)?")


def number_words(text: str) -> str:
    """'48' -> 'forty eight', '2.5' -> 'two point five', '1,200' -> 'one thousand two hundred'."""
    if "," in text and not _GROUPED.fullmatch(text):
        raise SpeechError(f"not a number: {text!r}")          # "2,1" is two numbers, never "twenty one"
    text = text.replace(",", "")
    if not text or not all(c.isdigit() or c == "." for c in text) or text.count(".") > 1 or text == ".":
        raise SpeechError(f"not a number: {text!r}")
    whole, _, frac = text.partition(".")
    if whole and len(whole) > 1 and whole.startswith("0"):
        words = [ONES[int(c)] for c in whole]      # "007" is read digit by digit
    else:
        words = _int_words(int(whole)) if whole else ["zero"]
    if "." in text:
        words.append("point")
        words.extend(ONES[int(c)] for c in frac)
    return " ".join(words)


def _int_words(n: int) -> list[str]:
    if n < 20:
        return [ONES[n]]
    if n < 100:
        return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000:
        return [ONES[n // 100], "hundred"] + (_int_words(n % 100) if n % 100 else [])
    for value, name in SCALES:
        if n >= value:
            if n // value >= 1000:
                raise SpeechError("number too large")
            return _int_words(n // value) + [name] + (_int_words(n % value) if n % value else [])
    raise SpeechError("unreachable")


_UNIT = {w: k for k, w in enumerate(ONES)}
_TEN = {w: 10 * k for k, w in enumerate(TENS) if w}


def read_number(words: list[str], k: int) -> tuple[str, int] | None:
    """Read the longest number starting at words[k]. Returns (digits, next index) or None."""
    start = k
    total, group, last = 0, 0, None   # last: kind of the previous word, to refuse "two three"
    scale_used = 10 ** 12
    while k < len(words):
        w = words[k]
        if w in _UNIT and _UNIT[w] < 10 and last in (None, "ten", "hundred", "scale"):
            if last == "ten" and group % 10:
                break
            group += _UNIT[w]
            last = "unit"
        elif w in _UNIT and last in (None, "hundred", "scale"):
            group += _UNIT[w]
            last = "teen"
        elif w in _TEN and last in (None, "hundred", "scale"):
            group += _TEN[w]
            last = "ten"
        elif w == "hundred" and last in ("unit",) and 0 < group < 10:
            group *= 100
            last = "hundred"
        elif w in ("thousand", "million", "billion") and last not in (None, "scale"):
            value = {"thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9}[w]
            if value >= scale_used or group == 0:
                break
            total += group * value
            group = 0
            scale_used = value
            last = "scale"
        else:
            break
        k += 1
    if k == start:
        return None
    if words[start] == "zero" and k == start + 1:
        digits = "0"
    else:
        digits = str(total + group)
    if k + 1 < len(words) and words[k] == "point" and words[k + 1] in _UNIT and _UNIT[words[k + 1]] < 10:
        k += 1
        decimals = ""
        while k < len(words) and words[k] in _UNIT and _UNIT[words[k]] < 10:
            decimals += str(_UNIT[words[k]])
            k += 1
        digits += "." + decimals
    return digits, k


# ------------------------------------------------------------------ tree -> words

def to_speech(node: dict, fraction_style: str = "teacher") -> str:
    """Words for a tree. Teacher style tries ordinal words for every fraction that allows them, reads the words back,
    and turns fractions back to "over" one at a time (left to right) until the words give the same tree again."""
    if fraction_style not in FRACTION_STYLES:
        raise ValueError(f"fraction_style must be one of {FRACTION_STYLES}, not {fraction_style!r}")
    if fraction_style == "over":
        return _say(node, None)
    candidates = [f for f in _walk_fracs(node) if _ordinal_parts(f) is not None]
    if not candidates:
        return _say(node, None)
    target = canonical(node)
    forced: set[int] = set()
    for frac in [None] + candidates:
        if frac is not None:
            forced.add(id(frac))
        words = _say(node, forced)
        try:
            if canonical(parse_speech(words)) == target:
                return words
        except SpeechError:
            pass
    return _say(node, None)


def _walk_fracs(node: dict) -> list[dict]:
    out = [node] if node["t"] == "frac" else []
    for child in children(node):
        out.extend(_walk_fracs(child))
    return out


def _say(node: dict, forced_over: set[int] | None) -> str:
    """forced_over None = every fraction says "over"; else the ids of fractions that must say "over"."""
    return " ".join(_words(node, forced_over)).strip()


def _words(node: dict, fo: set[int] | None = None) -> list[str]:
    t = node["t"]
    if t == "num":
        return number_words(node["v"]).split()
    if t == "id":
        return [node["v"].lower()]
    if t == "text":
        return [node["v"].lower()]
    if t == "op":
        op = OP_CANON.get(node["v"], node["v"])
        if op not in OP_WORDS:
            raise SpeechError(f"no words for symbol {node['v']!r}")
        return OP_WORDS[op].split()
    if t == "row":
        return _row_words(node["c"], fo)
    if t == "frac":
        parts = _ordinal_parts(node) if fo is not None and id(node) not in fo else None
        if parts is not None:
            top, bottom = parts
            return number_words(node["n"]["v"]).split() + [ORDINALS[bottom][0 if top == 1 else 1]]
        if _plain(node["n"]) and _plain(node["d"]):
            return _words(node["n"], fo) + ["over"] + _words(node["d"], fo)
        return ["begin", "fraction"] + _words(node["n"], fo) + ["over"] + _words(node["d"], fo) + ["end", "fraction"]
    if t == "mixed":
        return _words(node["w"], fo) + ["and"] + _words(node["f"], fo)
    if t == "sup":
        e = node["e"]
        base = _words(node["b"], fo)
        if not _plain(node["b"]) and not _parenthesised(node["b"]):
            base = ["open", "parenthesis"] + base + ["close", "parenthesis"]
        if e["t"] == "num" and e["v"] == "2":
            return base + ["squared"]
        if e["t"] == "num" and e["v"] == "3":
            return base + ["cubed"]
        tail = [] if _plain(e) else ["end", "power"]
        return base + ["to", "the", "power", "of"] + _words(e, fo) + tail
    if t == "sub":
        return _words(node["b"], fo) + ["sub"] + _words(node["s"], fo) + ([] if _plain(node["s"]) else ["end", "sub"])
    if t == "root":
        idx = node.get("i")
        if idx is None:
            head = ["square", "root", "of"]
        elif idx["t"] == "num" and idx["v"] == "3":
            head = ["cube", "root", "of"]
        else:
            head = ["root", "index"] + _words(idx, fo) + ["of"]
        return head + _words(node["c"], fo) + ([] if _plain(node["c"]) else ["end", "root"])
    raise SpeechError(f"unknown node type {t!r}")


def _row_words(kids: list[dict], fo: set[int] | None) -> list[str]:
    out: list[str] = []
    opened = None                         # index of the absolute value bar that is open
    said = -1                             # an amount already said together with the dollar sign before it
    for k, child in enumerate(kids):
        if k == said:
            continue
        if _amount_after(kids, k):            # "$339" is "three hundred thirty nine dollars"
            out += _words(kids[k + 1], fo) + ["dollar" if kids[k + 1].get("v") == "1" else "dollars"]
            said = k + 1
            continue
        if child["t"] == "op" and child["v"] == "|":
            if opened is None:
                if k + 1 >= len(kids) or _is_bar(kids[k + 1]):
                    raise SpeechError("an absolute value bar with nothing inside")
                opened = k
                out += BAR_OPEN.split()
            else:
                after = kids[k + 1] if k + 1 < len(kids) else None
                if after is not None and (after["t"] != "op" or after["v"] in "([{|"):
                    raise SpeechError("after an absolute value, the next part could be heard as inside it")
                opened = None
                out += BAR_CLOSE.split()
            continue
        unit = child["v"].lower() if child["t"] == "text" else None
        if unit in UNIT_WORDS and k and kids[k - 1]["t"] == "num":
            out.append(UNIT_WORDS[unit][0 if kids[k - 1]["v"] == "1" else 1])
            continue
        if unit and "/" in unit:              # "5 km/hr" is "five kilometers per hour"
            top, bottom = unit.split("/")
            out += [UNIT_WORDS[top][0 if k and kids[k - 1].get("v") == "1" else 1] if top in UNIT_WORDS else top, "per",
                    UNIT_WORDS[bottom][0] if bottom in UNIT_WORDS else bottom]
            continue
        out.extend(_words(child, fo))
        after = kids[k + 1] if k + 1 < len(kids) else None
        if after is not None and (after["t"] != "op" or after["v"] in "([{|"):
            out.extend(_open_tail(child))
    if opened is not None:
        raise SpeechError("an absolute value bar has no partner")
    return out


def _amount_after(kids: list[dict], k: int) -> bool:
    """A dollar sign, one number, and then a sign or the end. "$5x" keeps the printed order."""
    if kids[k]["t"] != "op" or kids[k]["v"] != "$" or k + 1 >= len(kids) or kids[k + 1]["t"] not in ("num", "mixed"):
        return False
    if k and (kids[k - 1]["t"] != "op" or kids[k - 1]["v"] in ")]}|%$"):
        return False
    return k + 2 >= len(kids) or kids[k + 2]["t"] == "op" and kids[k + 2]["v"] not in "([{|$%\u00b0!"


def _open_tail(node: dict) -> list[str]:
    """End words for a part that is said with none, when the next part of the row would sound like it is still
    inside: "square root of sixteen" + "x" needs "end root" so it is not heard as the root of 16x."""
    t = node["t"]
    if t == "root" and _plain(node["c"]):
        return ["end", "root"]
    if t == "sup" and _plain(node["e"]) and not (node["e"]["t"] == "num" and node["e"]["v"] in ("2", "3")):
        return ["end", "power"]
    if t == "sub" and _plain(node["s"]):
        return ["end", "sub"]
    return []


def _is_bar(node: dict) -> bool:
    return node["t"] == "op" and node["v"] == "|"


def _plain(node: dict) -> bool:
    return node["t"] in ("num", "id") or node["t"] == "text" and node["v"] == BLANK


def _parenthesised(node: dict) -> bool:
    c = node.get("c") or []
    return node["t"] == "row" and len(c) >= 2 and c[0] == {**c[0], "t": "op", "v": "("} and \
        c[-1] == {**c[-1], "t": "op", "v": ")"}


# ------------------------------------------------------------------ words -> tree

def parse_speech(text: str) -> dict:
    """Read speech made by to_speech back into a tree (no glyph ids). Raises SpeechError if it can't."""
    words = [w for w in text.lower().replace(",", " ").split() if w != "the"]
    p = _Parser(words)
    node = p.row(stop=set())
    if p.k != len(words):
        raise SpeechError(f"could not read past word {p.k}: {' '.join(words[p.k:p.k + 4])!r}")
    return node


class _Parser:
    def __init__(self, words: list[str]):
        self.w = words
        self.k = 0
        self.waiting: list[tuple[str, ...]] = []

    def peek(self, n: int = 1) -> list[str]:
        return self.w[self.k:self.k + n]

    def take(self, *phrase: str) -> bool:
        if self.peek(len(phrase)) == list(phrase):
            self.k += len(phrase)
            return True
        return False

    def row(self, stop: set[tuple[str, ...]]) -> dict:
        items: list[dict] = []
        while self.k < len(self.w):
            if any(self.peek(len(s)) == list(s) for s in stop):
                break
            if self.peek() == ["over"]:
                if not items:
                    raise SpeechError("'over' with nothing before it")
                self.k += 1
                items.append({"t": "frac", "n": items.pop(), "d": self.atom(), "bar": []})
                continue
            if self.peek() == ["and"] and items and items[-1]["t"] == "num":
                save = self.k
                self.k += 1
                f = self.atom_with_fraction()
                if f is not None and f["t"] == "frac":
                    items.append({"t": "mixed", "w": items.pop(), "f": f})
                    continue
                self.k = save
                items.append(leaf("text", "and", []))
                self.k += 1
                continue
            if self.take("squared"):
                items.append({"t": "sup", "b": self._pop_base(items), "e": leaf("num", "2", [])})
                continue
            if self.take("cubed"):
                items.append({"t": "sup", "b": self._pop_base(items), "e": leaf("num", "3", [])})
                continue
            if self.take("to", "power", "of"):
                base = self._pop_base(items)
                items.append({"t": "sup", "b": base, "e": self.group(("end", "power"))})
                continue
            if self.take("sub"):
                base = self._pop_base(items)
                items.append({"t": "sub", "b": base, "s": self.group(("end", "sub"))})
                continue
            items.append(self.atom())
        return row(items) if items else {"t": "row", "c": []}

    def _pop_base(self, items: list[dict]) -> dict:
        if not items:
            raise SpeechError("power or subscript with no base")
        return items.pop()

    def group(self, end: tuple[str, ...]) -> dict:
        """A longer run closed by an end marker if there is one, else a single atom."""
        save = self.k
        if self._find(end, save) is not None:
            self.waiting.append(end)
            inner = self.row(stop={end})
            self.waiting.pop()
            # a plain part closed right away ("to the power of twelve end power") is fine, unless an outer part
            # is waiting for the same end words: then which one closes is not clear, so read it the old way
            if self.take(*end) and (not _plain(inner) or end not in self.waiting):
                return inner
            self.k = save
        return self.atom()

    def _ahead_is(self, phrase: tuple[str, ...]) -> bool:
        return self.peek(len(phrase)) == list(phrase)

    def _find(self, phrase: tuple[str, ...], start: int) -> int | None:
        for k in range(start, len(self.w)):
            if self.w[k:k + len(phrase)] == list(phrase):
                return k
        return None

    def atom_with_fraction(self) -> dict | None:
        try:
            a = self.atom()
        except SpeechError:
            return None
        if self.take("over"):
            return {"t": "frac", "n": a, "d": self.atom(), "bar": []}
        return a if a["t"] == "frac" else None

    def _ordinal_fraction(self, top_digits: str) -> dict:
        bottom, plural = ORDINAL_WORDS[self.w[self.k]]
        top = _whole(top_digits)
        if top is None:
            raise SpeechError(f"{top_digits} {self.w[self.k]}: ordinal fractions need a whole number on top")
        if plural == (top == 1):
            raise SpeechError(f"{self.w[self.k]!r} does not agree with {top_digits}")
        if not ordinal_allowed(top, bottom):
            raise SpeechError(f"'{number_words(top_digits)} {self.w[self.k]}' could be heard two ways")
        self.k += 1
        return {"t": "frac", "n": leaf("num", top_digits, []), "d": leaf("num", str(bottom), []), "bar": []}

    def atom(self) -> dict:
        if self.k >= len(self.w):
            raise SpeechError("ran out of words")
        num = read_number(self.w, self.k)
        if num is not None:
            self.k = num[1]
            if self.k < len(self.w) and self.w[self.k] in ORDINAL_WORDS:
                return self._ordinal_fraction(num[0])
            return leaf("num", num[0], [])
        if self.take("begin", "fraction"):
            n = self.row(stop={("over",)})
            if not self.take("over"):
                raise SpeechError("fraction without 'over'")
            d = self.row(stop={("end", "fraction")})
            if not self.take("end", "fraction"):
                raise SpeechError("fraction without 'end fraction'")
            return {"t": "frac", "n": n, "d": d, "bar": []}
        if self.take("square", "root", "of"):
            return {"t": "root", "c": self.group(("end", "root")), "i": None}
        if self.take("cube", "root", "of"):
            return {"t": "root", "c": self.group(("end", "root")), "i": leaf("num", "3", [])}
        if self.take("root", "index"):
            idx = self.atom()
            if not self.take("of"):
                raise SpeechError("root index without 'of'")
            return {"t": "root", "c": self.group(("end", "root")), "i": idx}
        if self.peek(2) == ["open", "parenthesis"]:
            # a parenthesised base followed by a power
            save = self.k
            self.k += 2
            inner = self.row(stop={("close", "parenthesis")})
            if self.take("close", "parenthesis") and \
                    (self.peek() in (["squared"], ["cubed"]) or self.peek(3) == ["to", "power", "of"]):
                return row([leaf("op", "(", []), inner, leaf("op", ")", [])])
            self.k = save
        for phrase, op in PHRASE_OPS:
            if self.take(*phrase):
                return leaf("op", op, [])
        word = self.w[self.k]
        self.k += 1
        if len(word) > 1 and self.peek() == ["per"] and self.k + 1 < len(self.w):
            self.k += 2
            return leaf("text", f"{word}/{self.w[self.k - 1]}", [])
        if word in UNIT_BY_WORD:
            return leaf("text", UNIT_BY_WORD[word], [])
        return leaf("id" if len(word) == 1 else "text", word, [])
