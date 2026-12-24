"""The trained finder: which marks on a page are math, and which marks belong together.

A page's marks are first joined into tokens (a number, a word, one symbol). A small network looks at each token, its
neighbours on the same row and the marks right above and below it, and says how likely the token is to be part of a
math expression. Likely tokens that sit next to each other become one region. The network never sees PDF tags,
Alt text or font names: only characters, positions and sizes (tests/engine/test_finder.py holds it to that).

Training: engine/dev/train_finder.py. Run time: numpy only.
"""
from __future__ import annotations

import json
import re
import statistics
from bisect import bisect_left
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from .glyphs import PageContent
from .answers import empty_room
from .labels import find_labels, take_out
from .links import address_marks
from .speech import UNIT_WORDS
from .rules import DIGITS, WHOLE_WORDS, RADICAL, Box, Expression, PageMath, find_expressions

WEIGHTS = Path(__file__).resolve().parent / "model" / "finder.json"
FINDERS = ("rules", "trained", "both")
SIDE = 4            # neighbours looked at on each side
FAR = 3.0           # a neighbour further away than this many font sizes does not count
JOIN_GAP = 1.3      # tokens of one expression are at most this many font sizes apart

TYPES = ("none", "digit", "integer", "decimal", "var", "capital_choice", "capital", "article", "word2", "word",
         "function", "ordinal", "plus", "minus", "hyphen", "times", "divide", "equals", "compare", "dot_op", "star",
         "slash", "open", "close", "bar_sign", "radical", "greek", "comma", "period", "question", "colon", "quote",
         "percent", "money", "degree", "blank", "bullet", "unmapped", "prime", "other")
TYPE = {t: k for k, t in enumerate(TYPES)}
SYMBOLS = {"+": "plus", "\u00b1": "plus", "\u2212": "minus", "-": "hyphen", "\u2013": "hyphen", "\u2014": "hyphen",
           "\u2010": "hyphen", "\u2011": "hyphen", "\u00d7": "times", "\u00f7": "divide", "=": "equals",
           "<": "compare", ">": "compare", "\u2264": "compare", "\u2265": "compare", "\u2260": "compare",
           "\u2248": "compare", "\u2245": "compare", "\u00b7": "dot_op", "\u22c5": "dot_op", "*": "star", "/": "slash",
           "\u2044": "slash", "(": "open", "[": "open", "{": "open", ")": "close", "]": "close", "}": "close",
           "|": "bar_sign", RADICAL: "radical", ",": "comma", ".": "period", "?": "question", ":": "colon",
           ";": "colon", "'": "quote", '"': "quote", "\u201c": "quote", "\u201d": "quote", "\u2018": "quote",
           "\u2019": "quote", "%": "percent", "$": "money", "\u00a2": "money", "\u00b0": "degree", "_": "blank",
           "\u25a1": "blank", "\u2610": "blank", "\uf0a8": "blank", "\u2022": "bullet", "\u25cf": "bullet",
           "\u2032": "prime", "\u2033": "prime"}
ARROW = "\u2192"
FUNCTIONS = {"sin", "cos", "tan", "log", "ln", "sec", "csc", "cot", "min", "max"}
OPERATOR_TYPES = {"plus", "minus", "times", "divide", "equals", "compare", "dot_op", "star"}
NEEDS_LEFT = {"times", "divide", "equals", "compare", "dot_op", "star", "slash", "plus"}
OPERATOR_IDS = {TYPE[t] for t in OPERATOR_TYPES}
WORD_IDS = {TYPE["word"], TYPE["word2"], TYPE["article"]}
SHORT_WORDS = set("an as at be by do go he if in is it me my no of oh on or so to up us we".split())
TOUCHING = {TYPE[t] for t in ("digit", "integer", "decimal", "var", "greek")}
BEHIND = TOUCHING | {TYPE["capital"], TYPE["capital_choice"], TYPE["article"], TYPE["blank"], TYPE["question"]}
BEHIND_LEFT = TOUCHING | {TYPE["close"]}      # what can stand on the left side of a minus
LONE_LETTERS = {TYPE["article"], TYPE["capital"], TYPE["capital_choice"]}
CARRIES = OPERATOR_IDS | {TYPE["slash"], TYPE["hyphen"]}
UNITS = set(UNIT_WORDS)
NUMBERS = {TYPE["integer"], TYPE["digit"], TYPE["decimal"]}
_DECIMAL = re.compile(r"\d{1,3}(,\d{3})+(\.\d+)?|\d*\.\d+")

N_EXTRA = 9
N_FEATURES = len(TYPES) * (1 + 2 * SIDE + 2) + 3 * 2 * SIDE + N_EXTRA


@dataclass
class Token:
    glyphs: list[int]
    text: str
    type: int
    box: Box
    base: float
    size: float


def token_type(text: str) -> int:
    if not text or "\0" in text:
        return TYPE["unmapped"]
    if text[0] in DIGITS or (text[0] == "." and len(text) > 1):
        if text.isdigit():
            return TYPE["digit" if len(text) == 1 else "integer"]
        return TYPE["decimal"] if _DECIMAL.fullmatch(text) else TYPE["integer"]
    if text in SYMBOLS:
        return TYPE[SYMBOLS[text]]
    if text.isalpha():
        if "\u0370" <= text[0] <= "\u03ff":
            return TYPE["greek"]
        low = text.lower()
        if len(text) == 1:
            if text in "aAI":
                return TYPE["article"]
            return TYPE["var" if text.islower() else "capital_choice" if text in "BCDEFGH" else "capital"]
        if low in FUNCTIONS:
            return TYPE["function"]
        if low in ("st", "nd", "rd", "th"):
            return TYPE["ordinal"]
        return TYPE["word2" if len(text) <= 2 else "word"]
    return TYPE["other"]


def tokens_of(pm: PageMath) -> list[Token]:
    """Join marks into numbers, words and single symbols, by position only (never by the order they are stored in)."""
    def key(i):
        g = pm.g(i)
        return round(g.origin[1] * 2), pm.box[i].x0
    out: list[Token] = []
    run: list[int] = []

    def flush():
        if run:
            box = pm.box[run[0]]
            for i in run[1:]:
                box = box.union(pm.box[i])
            text = "".join(pm.g(i).ch or "\0" for i in run)
            first = pm.g(run[0])
            out.append(Token(list(run), text, token_type(text), box, first.origin[1], first.size))
            run.clear()

    for i in sorted(pm.atoms, key=key):
        g = pm.g(i)
        if run:
            p = pm.g(run[-1])
            gap = pm.box[i].x0 - pm.box[run[-1]].x1
            level = abs(p.origin[1] - g.origin[1]) <= 0.1 * g.size and abs(p.size - g.size) <= 0.1 * g.size
            near = -0.3 * g.size <= gap <= 0.17 * g.size
            if not (level and near and _same_run(p.ch, g.ch)):
                flush()
        run.append(i)
    flush()
    fixed: list[Token] = []
    for t in out:                         # "12." and "7," at the end of a sentence: the mark is not part of the number
        if t.text and t.text[0] in DIGITS and t.text[-1] in ".,":
            keep = len(t.text.rstrip(".,"))
            for part in (t.glyphs[:keep], *[[k] for k in t.glyphs[keep:]]):
                box = pm.box[part[0]]
                for k in part[1:]:
                    box = box.union(pm.box[k])
                text = "".join(pm.g(k).ch or "\0" for k in part)
                fixed.append(Token(part, text, token_type(text), box, t.base, t.size))
        elif len(t.text) > 1 and t.text[0] == "," or len(t.text) > 1 and t.text == "." * len(t.text):
            fixed += [Token([k], pm.g(k).ch or "\0", token_type(pm.g(k).ch or "\0"), pm.box[k], t.base, t.size)
                      for k in t.glyphs]
        else:
            fixed.append(t)
    return fixed


def _same_run(a: str | None, b: str | None) -> bool:
    if a is None or b is None:
        return False
    if a.isalpha() and b.isalpha():
        return True
    number = DIGITS | {".", ","}
    return a in number and b in number and (a in DIGITS or b in DIGITS)


LETTER_WIDTH = 612.0                                   # the finder learned positions on letter pages (612 wide)


class PageTokens:
    """Tokens of one page with their row neighbours and the marks above and below them."""

    def __init__(self, pm: PageMath):
        self.pm = pm
        self.tokens = tokens_of(pm)
        x0, _, x1, _ = pm.page.mediabox
        self.left_edge = min(x0, x1)
        self.width = abs(x1 - x0) or LETTER_WIDTH    # a page with no width: read positions as on a letter page
        self.median = statistics.median([t.size for t in self.tokens]) if self.tokens else 12.0
        if self.median <= 0:
            self.median = 12.0                        # every glyph drawn at size 0: no size to compare against
        self.bars = [pm.bar_box(k) for k in pm.bars]
        self.order = sorted(range(len(self.tokens)), key=lambda k: self.tokens[k].box.cy)
        self.cys = [self.tokens[k].box.cy for k in self.order]
        self.left: list[list[int]] = []
        self.right: list[list[int]] = []
        self.above: list[int | None] = []
        self.below: list[int | None] = []
        for k in range(len(self.tokens)):
            self._neighbours(k)
        for t in self.tokens:
            if t.type == TYPE["bullet"] and t.glyphs[0] in pm.dots:
                t.type = TYPE["dot_op"]

    def _window(self, lo: float, hi: float) -> list[int]:
        return self.order[bisect_left(self.cys, lo):bisect_left(self.cys, hi)]

    def _neighbours(self, k: int) -> None:
        t = self.tokens[k]
        row = [j for j in self._window(t.box.cy - 0.62 * t.size, t.box.cy + 0.62 * t.size) if j != k]
        eps = 0.12 * t.size
        for side, out in ((-1, self.left), (1, self.right)):
            near = [j for j in row if (self.tokens[j].box.x0 >= t.box.x1 - eps if side > 0
                                       else self.tokens[j].box.x1 <= t.box.x0 + eps)]
            near.sort(key=lambda j: self.tokens[j].box.x0 if side > 0 else -self.tokens[j].box.x1)
            chain, edge = [], t.box.x1 if side > 0 else t.box.x0
            for j in near[:SIDE]:
                b = self.tokens[j].box
                if (b.x0 - edge if side > 0 else edge - b.x1) > FAR * self.median:
                    break
                chain.append(j)
                edge = max(edge, b.x1) if side > 0 else min(edge, b.x0)
            out.append(chain)
        for lo, hi, out in ((0.62, 1.9, self.above), (-1.9, -0.62, self.below)):
            stack = [j for j in self._window(t.box.cy + lo * t.size, t.box.cy + hi * t.size)
                     if self.tokens[j].box.x0 < t.box.x1 and self.tokens[j].box.x1 > t.box.x0]
            out.append(min(stack, key=lambda j: abs(self.tokens[j].box.cy - t.box.cy)) if stack else None)

    def features(self) -> tuple[np.ndarray, np.ndarray]:
        """(index of every one-hot input per token, dense numbers per token)."""
        n, width = len(self.tokens), len(TYPES)
        hot = np.zeros((n, 1 + 2 * SIDE + 2), dtype=np.int32)
        dense = np.zeros((n, 3 * 2 * SIDE + N_EXTRA))
        for k, t in enumerate(self.tokens):
            hot[k, 0] = t.type
            for s, chain in enumerate((self.left[k], self.right[k])):
                edge = t.box.x1 if s else t.box.x0
                for q in range(SIDE):
                    slot = 1 + s * SIDE + q
                    kind = TYPE["none"]
                    if q < len(chain):
                        o = self.tokens[chain[q]]
                        kind = o.type
                        gap = (o.box.x0 - edge if s else edge - o.box.x1) / t.size
                        dense[k, 3 * (slot - 1):3 * slot] = (max(-0.5, min(gap, FAR)), (o.base - t.base) / t.size,
                                                             o.size / t.size - 1)
                        edge = o.box.x1 if s else o.box.x0
                    hot[k, slot] = slot * width + kind
            for q, j in enumerate((self.above[k], self.below[k])):
                slot = 1 + 2 * SIDE + q
                hot[k, slot] = slot * width + (self.tokens[j].type if j is not None else TYPE["none"])
            dense[k, 3 * 2 * SIDE:] = self._extra(k, t)
        return hot, dense

    def _extra(self, k: int, t: Token) -> list[float]:
        over = under = 0.0
        for b in self.bars:
            if b.x0 - 1 <= t.box.cx <= b.x1 + 1 and b.w < 12 * t.size:
                if 0 <= b.y0 - t.box.y1 + 1 < 0.7 * t.size:
                    over = 1.0
                if 0 <= t.box.y0 - b.y1 + 1 < 0.7 * t.size:
                    under = 1.0
        beside = [self.tokens[j].type for j in self.left[k] + self.right[k]]
        return [t.size / self.median - 1, over, under, float(not self.left[k]), float(not self.right[k]),
                min(len(t.text), 10) / 10, sum(x in OPERATOR_IDS for x in beside) / 4,
                sum(x in WORD_IDS for x in beside) / 4, min((t.box.x0 - self.left_edge) / self.width, 1.5)]


class FinderModel:
    def __init__(self, params: dict):
        self.layers = [(np.asarray(w, dtype=float), np.asarray(b, dtype=float)) for w, b in params["layers"]]
        self.mean = np.asarray(params["mean"], dtype=float)
        self.std = np.asarray(params["std"], dtype=float)
        self.cut = float(params["cut"])
        self.meta = params.get("meta", {})

    @classmethod
    def load(cls, path: Path | str = WEIGHTS) -> "FinderModel":
        return cls(json.loads(Path(path).read_text()))

    def probs(self, hot: np.ndarray, dense: np.ndarray) -> np.ndarray:
        if not len(hot):
            return np.zeros(0)
        w, b = self.layers[0]
        n_hot = w.shape[0] - dense.shape[1]
        h = w[hot].sum(axis=1) + ((dense - self.mean) / self.std) @ w[n_hot:] + b
        for w, b in self.layers[1:]:
            h = np.maximum(h, 0) @ w + b
        return 1 / (1 + np.exp(-np.clip(h[:, 0], -40, 40)))


_default: FinderModel | None = None


def default_finder() -> FinderModel:
    global _default
    if _default is None:
        _default = FinderModel.load()
    return _default


# ------------------------------------------------------------------ tokens -> regions

def math_runs(pt: PageTokens, probs: np.ndarray, cut: float, labels: set[int] = frozenset()) -> list[set[int]]:
    """Sets of glyph ids: likely math tokens joined to the likely math token right beside them, then trimmed.
    labels: tokens that number a problem ("4)"), which never belong to the math (engine/labels.py)."""
    toks = pt.tokens
    chosen = {k for k in np.nonzero(probs >= cut)[0].tolist() if not _is_word(toks[k]) and k not in labels}
    parent = {k: k for k in chosen}

    def find(k):
        while parent[k] != k:
            k = parent[k]
        return k
    for k in chosen:
        for j in pt.right[k][:1]:
            if j in chosen and toks[j].box.x0 - toks[k].box.x1 <= JOIN_GAP * max(toks[k].size, toks[j].size):
                parent[find(j)] = find(k)
    groups: dict[int, list[int]] = {}
    for k in chosen:
        groups.setdefault(find(k), []).append(k)
    out = []
    for members in groups.values():
        members = _balance_bars(_balance(sorted(members, key=lambda k: toks[k].box.x0), pt), pt)
        for part in _split(members, toks):
            part = _trim(part, toks)
            if part:
                part = _open_equals(_leading_sign(_whole(_touching(part, pt), pt), pt), pt)
                out.append({i for k in part for i in toks[k].glyphs})
    return out


def _open_equals(part: list[int], pt: PageTokens) -> list[int]:
    """"8 + 11 =" with blank paper after it: the "=" belongs to the problem, which asks for the answer there. Only a
    part with no sign of its own between equal sides, so "3 + 4 = 7 =" is left alone."""
    toks = pt.tokens
    chain = pt.right[part[-1]][:1]
    if not chain or toks[chain[0]].text != "=" or not _within(toks[part[-1]], toks[chain[0]], True):
        return part
    if any(toks[k].type in (TYPE["equals"], TYPE["compare"]) for k in part):
        return part
    eq = toks[chain[0]]
    if len(eq.glyphs) != 1 or not empty_room(pt.pm, eq.glyphs[0]):
        return part
    pt.pm.page.open_signs.add(eq.glyphs[0])
    return part + chain


def _is_word(t: Token) -> bool:
    """Plainly an English word. "bh" and "lwh" can be letters multiplied together, so those stay possible."""
    if t.type == TYPE["word2"]:
        return t.text in SHORT_WORDS
    return t.type == TYPE["word"] and (len(t.text) > 4 or any(c in "aeiou" for c in t.text))


def _balance(row: list[int], pt: PageTokens) -> list[int]:
    """A region with half a pair of brackets takes in the few marks up to the other half, when it is close by."""
    if pt.tokens[row[0]].text == ARROW:          # "(x, y) -> (x + 2, y)": the first point belongs to the rule too
        point = pt.left[row[0]]
        names = [TYPES[pt.tokens[j].type] for j in point]
        if names[:1] == ["close"] and "open" in names:
            row = point[names.index("open")::-1] + row
        elif len(point) == SIDE and names[0] == "close":
            more = pt.left[point[-1]][:1]
            if more and TYPES[pt.tokens[more[0]].type] == "open":
                row = more + point[::-1] + row
    names = [TYPES[pt.tokens[k].type] for k in row]
    need = names.count("close") - names.count("open")
    if not need:
        return row
    chain, taken = (pt.left[row[0]] if need > 0 else pt.right[row[-1]]), []
    for j in chain:
        if j in row or pt.tokens[j].type in WORD_IDS:
            break
        taken.append(j)
        name = TYPES[pt.tokens[j].type]
        need += (name == "close") - (name == "open")
        if not need:
            return sorted(row + taken, key=lambda k: pt.tokens[k].box.x0)
    return row


def _balance_bars(row: list[int], pt: PageTokens) -> list[int]:
    """|x - 3| = 7: a region with an odd number of absolute value bars takes in the bar right beside it."""
    toks = pt.tokens
    if sum(toks[k].type == TYPE["bar_sign"] for k in row) % 2 == 0:
        return row
    for right in (False, True):
        near = (pt.right[row[-1]] if right else pt.left[row[0]])[:1]
        if near and near[0] not in row and toks[near[0]].type == TYPE["bar_sign"] and \
                _within(toks[row[-1]] if right else toks[row[0]], toks[near[0]], right):
            return row + near if right else near + row
    return row


def _split(row: list[int], toks: list[Token]) -> list[list[int]]:
    """A comma with a gap after it separates two expressions, unless it is inside brackets."""
    parts, depth = [[]], 0
    for k in row:
        name = TYPES[toks[k].type]
        depth += (name == "open") - (name == "close")
        if name in ("comma", "colon") and depth <= 0 and not _ratio_colon(row, k, toks):
            parts.append([])
            continue
        parts[-1].append(k)
    return parts


def _ratio_colon(row: list[int], k: int, toks: list[Token]) -> bool:
    """"1:2" is a ratio: a colon with a number right before it and right after it on the same line."""
    t = toks[k]
    if t.text != ":":
        return False
    at = row.index(k)
    if at == 0 or at + 1 >= len(row):
        return False
    a, b = toks[row[at - 1]], toks[row[at + 1]]
    numbers = {TYPE["integer"], TYPE["digit"], TYPE["decimal"]}
    return a.type in numbers and b.type in numbers and t.box.x0 - a.box.x1 <= 0.4 * t.size and \
        b.box.x0 - t.box.x1 <= 0.4 * t.size and abs(a.base - b.base) <= 0.1 * t.size


def _trim(part: list[int], toks: list[Token]) -> list[int]:
    """Cut marks that cannot start or end an expression. Keep it only if an operator still has something to join."""
    part = list(part)
    changed = True
    while changed and part:
        changed = False
        names = [TYPES[toks[k].type] for k in part]
        opens, closes = names.count("open"), names.count("close")
        if names[0] in NEEDS_LEFT | {"comma", "period", "close", "colon"} or names[0] == "open" and opens > closes:
            part, changed = part[1:], True
        elif names[-1] in OPERATOR_TYPES | {"slash", "comma", "period", "open", "colon", "hyphen"} or \
                names[-1] == "close" and closes > opens:
            part, changed = part[:-1], True
        elif names[-1] == "question" and len(names) > 1 and names[-2] not in OPERATOR_TYPES:
            part, changed = part[:-1], True          # "c = 4?" is a question; "3 + 4 = ?" has a blank
    names = [TYPES[toks[k].type] for k in part]
    if names.count("open") != names.count("close"):
        return []
    if "radical" in names or any(n in OPERATOR_TYPES or n == "slash" for n in names[1:-1]):
        return part
    minus = [q for q in range(1, len(part) - 1) if names[q] == "hyphen" and _is_minus(part, q, toks)]
    return part if 1 <= len(minus) <= 2 else []       # more than that is a row of number-line labels


def percent_runs(pt: PageTokens) -> list[set[int]]:
    """Glyph ids of every plain percent in a sentence: "About 70% of the class". The network passes over a number with
    only a percent sign, so this rule finds it. Only digits with an optional decimal point count ("5,104%" can be a
    decimal comma), the sign touches the number, and nothing that could make it part of a range or a bigger number
    stands close before it ("10-20%", "10 to 20%", "1 000%") or touches it after."""
    toks, out = pt.tokens, []
    for k, s in enumerate(toks):
        if s.type != TYPE["percent"] or not pt.left[k]:
            continue
        j = pt.left[k][0]
        n = toks[j]
        if n.type not in NUMBERS or not _PLAIN_NUMBER.fullmatch(n.text) or \
                not 0 <= s.box.x0 - n.box.x1 <= 0.12 * n.size or abs(s.base - n.base) > 0.1 * n.size or \
                abs(s.size - n.size) > 0.1 * n.size:
            continue
        run = [j, k] + _percent_of([j, k], pt.right[k], toks, True)     # "20% of 60"
        before, after = pt.left[j][:1], pt.right[run[-1]][:1]
        if before and _close_beside(toks[before[0]], n, n.size) and not _percent_list(pt, before[0], n) and \
                not _colon_before(toks[before[0]], n) and \
                (toks[before[0]].type not in WORD_IDS or _range_word(pt, before[0])):
            continue
        if after and _close_beside(toks[after[0]], toks[run[-1]], n.size, right=True) and \
                toks[after[0]].type not in WORD_IDS and TYPES[toks[after[0]].type] not in PERCENT_STOPS:
            continue                                # "15% = 115%", "8%-10%": more math or a range goes on
        if _math_nearby(pt, j, run[-1]):
            continue                                # "30% off $20 = $14", "$20 less 30%": part of a bigger sum
        if not after and _goes_on_below(pt, toks[run[-1]]):
            continue                                # "The tax is 25%" with "of 80" starting the next line
        if after and _range_word(pt, after[0]) and _ends_its_line(pt, after[0]):
            continue                                # "60% to" at the end of a line, "70%" on the next one
        if _raised_beside(pt, j, k):
            continue                                # "3." and a small raised "49%"
        if _dash_column(pt, j, k):
            continue                                # "90%   -   100%" in three columns of a table
        if len(run) == 2 and after and _of_something(pt, after[0]) or _range_above(pt, j):
            continue                                # "20% of x is 12", "20% of" at the end of a line, "15 to" above "20%"
        out.append({i for q in run for i in toks[q].glyphs})
    return out


def _math_nearby(pt: PageTokens, first: int, last: int) -> bool:
    """A number, an amount or a sign among the next two marks after a lone percent, or behind a joining word just
    before it: the percent is then one part of a bigger sum written partly in words."""
    toks = pt.tokens
    mathy = NUMBERS | OPERATOR_IDS | {TYPE["money"], TYPE["percent"], TYPE["slash"]}
    edge = toks[last]
    for j in pt.right[last][:2]:
        if toks[j].box.x0 - edge.box.x1 > NEARBY * edge.size or toks[j].text == ",":
            break                                   # a comma: "94%, 88%" is a list
        if toks[j].text.lower() in LIST_WORDS and _percent_next(pt, j):
            break                                   # "10% or 20%": a list of percents
        if toks[j].type in mathy or toks[j].text.lower() in SIGN_WORDS:
            return True
        edge = toks[j]
    near = pt.left[first][:1]
    if near and toks[near[0]].text.lower() in SIGN_WORDS and \
            toks[first].box.x0 - toks[near[0]].box.x1 <= NEARBY * toks[first].size:
        return True                                 # "original minus 20% of original"
    before = pt.left[first][:2]
    if len(before) < 2 or toks[first].box.x0 - toks[before[1]].box.x1 > 2 * NEARBY * toks[first].size:
        return False
    word, far = toks[before[0]], toks[before[1]]
    return far.type in OPERATOR_IDS or word.text.lower() in JOINING_WORDS and far.type in mathy   # "+ HW 20%"


NEARBY = 1.5         # how far the next mark may stand and still be part of the same sum (em)
JOINING_WORDS = {"less", "more", "plus", "minus", "times", "of", "off", "than", "over", "at"}
SIGN_WORDS = {"plus", "minus", "times", "over", "divided", "equals", "squared", "cubed"}


def _goes_on_below(pt: PageTokens, t: Token, letters: bool = False) -> bool:
    """The line below starts with "of" or with a sign, so a lone percent at the end of its line may go on there.
    letters: a letter that is no word may go on there too."""
    below = [j for j in pt._window(t.box.cy - 3.0 * t.size, t.box.cy - 0.62 * t.size)
             if pt.tokens[j].box.x0 < t.box.x1 and abs(pt.tokens[j].size - t.size) <= 0.2 * t.size]
    if not below:
        return False
    top = max(pt.tokens[j].box.cy for j in below)
    first = min((j for j in below if abs(pt.tokens[j].box.cy - top) <= 0.3 * t.size), key=lambda j: pt.tokens[j].box.x0)
    f = pt.tokens[first]
    if letters and (f.type == TYPE["money"] or f.type not in WORD_IDS and f.text not in "aAI" and f.text.isalpha()):
        return True
    return f.text.lower() in GOES_ON_WORDS or f.type in CARRIES | NUMBERS | {TYPE["percent"], TYPE["open"], TYPE["slash"]}


def _of_something(pt: PageTokens, w: int) -> bool:
    """The "of" after a lone percent goes on with math that was not taken in: "20% of x", "20% of -5", or the line ends
    there and the next one starts with a number or a letter. "20% of the class" and "20% of a number" do not."""
    of = pt.tokens[w]
    if of.text.lower() != "of":
        return False
    if any(ln.visible and -0.1 * of.size <= ln.bbox[0] - of.box.x1 <= BLANK_NEAR * of.size and ln.bbox[2] - ln.bbox[0] >= of.size and
           ln.bbox[1] < of.box.y1 and ln.bbox[3] > of.box.y0 - 0.5 * of.size for ln in pt.pm.page.lines):
        return True                                 # "20% of ____ is 12": a drawn answer line or box
    after = [j for j in pt.right[w][:2] if pt.tokens[j].box.x0 - of.box.x1 <= 4 * of.size]
    if not after:
        return _goes_on_below(pt, of, letters=True)
    t = pt.tokens[after[0]]
    if t.text in ("a", "A") and len(after) > 1 and pt.tokens[after[1]].type in WORD_IDS:
        return False
    return t.type not in WORD_IDS and t.text not in QUOTES


def _range_above(pt: PageTokens, j: int) -> bool:
    """A percent that starts its line, when the line above ends with "15 to": the range began there."""
    n = pt.tokens[j]
    near = pt.left[j][:1]
    if near and n.box.x0 - pt.tokens[near[0]].box.x1 <= LINE_START * n.size:
        return False
    above = [k for k in pt._window(n.box.cy + 0.62 * n.size, n.box.cy + 3.0 * n.size)
             if abs(pt.tokens[k].size - n.size) <= 0.2 * n.size and pt.tokens[k].box.x1 > n.box.x0 - n.size]
    if not above:
        return False
    low = min(pt.tokens[k].box.cy for k in above)
    line = [k for k in above if pt.tokens[k].box.cy - low <= 0.3 * n.size]
    if low - n.box.cy <= 2.0 * n.size:
        line = [k for k in line if pt.tokens[k].text != "="]     # check.py sees that one, and says why it can't tell
    return any((_range_word(pt, k) or _sum_word(pt, k)) and _ends_its_line(pt, k) for k in line)


def _ends_its_line(pt: PageTokens, k: int) -> bool:
    t = pt.tokens[k]
    return not any(pt.tokens[m].box.x0 - t.box.x1 <= LINE_START * t.size for m in pt.right[k][:1])


def _sum_word(pt: PageTokens, k: int) -> bool:
    """A sign or a word that takes the next line into its sum: "$60 plus", "3 times", "5 less than", "half of"."""
    t = pt.tokens[k]
    word = t.text.lower()
    if t.type in CARRIES or word in SIGN_WORDS | {"than", "x"}:
        return True
    prev = pt.tokens[pt.left[k][0]] if word == "of" and pt.left[k] else None
    return prev is not None and (prev.type not in WORD_IDS or prev.text.lower() in PARTS)


def _raised_beside(pt: PageTokens, j: int, sign: int) -> bool:
    """A digit, a point or a money sign close before the percent at another height: cents set small and high."""
    n = pt.tokens[j]
    return any(q not in (j, sign) and (o.type in NUMBERS | {TYPE["money"]} or o.text in (".", ",")) and
               abs(o.base - n.base) > 0.1 * n.size and min(o.box.y1, n.box.y1) > max(o.box.y0, n.box.y0) and
               -0.3 * n.size <= n.box.x0 - o.box.x1 <= PERCENT_ALONE * max(o.size, n.size)
               for q in pt._window(n.box.cy - 2 * n.size, n.box.cy + 2 * n.size) for o in (pt.tokens[q],))


def _dash_column(pt: PageTokens, j: int, sign: int) -> bool:
    """A percent that is one end of a range whose dash, or whose "to", stands in a column of its own."""
    t = pt.tokens[j]
    row = [q for q in pt._window(t.box.cy - 0.62 * t.size, t.box.cy + 0.62 * t.size) if q not in (j, sign)]
    before = sorted((q for q in row if pt.tokens[q].box.x1 <= t.box.x0), key=lambda q: -pt.tokens[q].box.x1)[:2]
    after = sorted((q for q in row if pt.tokens[q].box.x0 >= pt.tokens[sign].box.x1), key=lambda q: pt.tokens[q].box.x0)[:2]
    for near, edge in ((before, t.box.x0), (after, pt.tokens[sign].box.x1)):
        if len(near) == 2 and (pt.tokens[near[0]].type == TYPE["hyphen"] or pt.tokens[near[0]].text.lower() in COLUMN_WORDS) and pt.tokens[near[1]].type in NUMBERS | {TYPE["percent"]} and \
                all(min(abs(pt.tokens[a].box.x0 - e), abs(e - pt.tokens[a].box.x1)) <= DASH_AWAY * t.size
                    for a, e in ((near[0], edge), (near[1], pt.tokens[near[0]].box.x0 if near is before else pt.tokens[near[0]].box.x1))):
            return True
    return False


LINE_START = 2.0     # with this much paper before it a mark starts its line, and with this much after it a word ends it (em)
DASH_AWAY = 6.0      # the dash of a range in a table stands at most this far from its numbers (em)
BLANK_NEAR = 2.0     # a drawn blank after "of" starts at most this far away (em)
GOES_ON_WORDS = {"of", "to", "through", "thru", "plus", "minus", "times", "over", "divided", "hundred", "thousand", "million", "billion", "trillion"}
PARTS = {"half", "third", "thirds", "fourth", "fourths", "quarter", "quarters", "fifth", "fifths", "tenth", "tenths", "double", "twice", "triple"}
QUOTES = set("\"'\u201c\u201d\u2018\u2019")


def _percent_list(pt: PageTokens, b: int, n: Token) -> bool:
    """The comma of a list "94%, 88%" may stand right before a lone percent: a space after the comma and a percent
    touching it before, so "5,104%" split in two never counts."""
    t = pt.tokens[b]
    if t.text != "," or n.box.x0 - t.box.x1 < 0.2 * n.size:
        return False
    prev = pt.left[b][:1]
    return bool(prev) and pt.tokens[prev[0]].type == TYPE["percent"] and t.box.x0 - pt.tokens[prev[0]].box.x1 <= 0.12 * n.size


def _range_word(pt: PageTokens, b: int) -> bool:
    """A word that can join a range: "10 to 20%", "between 10 and 20%". "and" and "or" join a range only right after a
    bare number ("10 and 20%"); after a word or a whole percent ("week and 76%", "10% or 20%") they join a list."""
    word = pt.tokens[b].text.lower()
    if word not in RANGE_WORDS:
        return False
    if word not in LIST_WORDS:
        return True
    prev = pt.left[b][:1]
    return not prev or pt.tokens[prev[0]].type not in WORD_IDS | {TYPE["percent"]}


def _percent_next(pt: PageTokens, w: int) -> bool:
    """A list word followed by a number with a percent sign touching it: the "or 20%" of "10% or 20%"."""
    nxt = pt.right[w][:2]
    if len(nxt) < 2:
        return False
    n, s = pt.tokens[nxt[0]], pt.tokens[nxt[1]]
    if n.type not in NUMBERS or s.type != TYPE["percent"] or not 0 <= s.box.x0 - n.box.x1 <= 0.12 * n.size:
        return False
    after = pt.right[nxt[1]][:1]                    # "10% and 5% = 15%" is one sum, not a list
    return not after or not _close_beside(pt.tokens[after[0]], s, n.size, right=True) or \
        pt.tokens[after[0]].type in WORD_IDS and pt.tokens[after[0]].text.lower() not in SIGN_WORDS or \
        TYPES[pt.tokens[after[0]].type] in PERCENT_STOPS


def _colon_before(t: Token, n: Token) -> bool:
    """ "Lisa: 10%": a colon with a space after it ends the words before a percent, as a word would."""
    return t.text == ":" and n.box.x0 - t.box.x1 >= 0.2 * n.size


def _close_beside(other: Token, t: Token, size: float, right: bool = False) -> bool:
    gap = other.box.x0 - t.box.x1 if right else t.box.x0 - other.box.x1
    return gap <= PERCENT_ALONE * size and abs(other.base - t.base) <= 0.3 * size


PERCENT_ALONE = 1.0  # nothing but a word may stand this close before a lone percent, or a word or a stop after it (em)
PERCENT_STOPS = {"comma", "period", "colon", "close", "question", "quote"}
RANGE_WORDS = {"to", "and", "or", "from", "between", "through", "thru"}
COLUMN_WORDS = {"to", "through", "thru"}
LIST_WORDS = {"and", "or"}
_PLAIN_NUMBER = re.compile(r"\d+(\.\d+)?")


def _touching(part: list[int], pt: PageTokens) -> list[int]:
    """Take in a number or letter that touches either end: the 2 in "2(3x + 1)"."""
    for right in (False, True):
        for _ in range(3):
            end = pt.tokens[part[-1 if right else 0]]
            near = (pt.right if right else pt.left)[part[-1 if right else 0]][:1]
            t = pt.tokens[near[0]] if near else None
            if t is None or near[0] in part or t.type not in TOUCHING and not (right and _capital_after(end, t)) or abs(t.base - end.base) > 0.1 * t.size or \
                    (t.box.x0 - end.box.x1 if right else end.box.x0 - t.box.x1) > 0.12 * t.size:
                break
            part = part + near if right else near + part
    return part


def _capital_after(end: Token, t: Token) -> bool:
    """The A in "5B + 10A": a capital right against a number, never the word "a"."""
    return end.type in NUMBERS and t.text.isupper() and len(t.text) == 1 and t.box.x0 - end.box.x1 <= 0.05 * t.size


def letters_after(pt: PageTokens, box: Box, size: float) -> list[int]:
    """Glyphs of the letters right behind a region: the bh in A = 1/2 bh. English words do not count."""
    for t in pt.tokens:
        if 0 <= t.box.x0 - box.x1 + 0.05 * size <= 0.3 * size and box.y0 <= t.box.cy <= box.y1 and \
                (t.type == TYPE["var"] or t.type == TYPE["word2"] and t.text.lower() not in SHORT_WORDS | WHOLE_WORDS):
            return t.glyphs
    return []


def _whole(part: list[int], pt: PageTokens) -> list[int]:
    """Carry on across a sign: when the next mark is an operator with a number, letter, bracket or blank behind it,
    both belong to the expression ("6x + 3" next to "= 4")."""
    toks = pt.tokens
    for right in (False, True):
        for _ in range(6):
            edge = part[-1 if right else 0]
            chain = (pt.right if right else pt.left)[edge]
            if not chain or chain[0] in part or not _within(toks[edge], toks[chain[0]], right):
                break
            sign = toks[chain[0]]
            if not right and sign.type in NUMBERS and toks[edge].text.lower() in UNITS and pt.right[edge] and \
                    toks[pt.right[edge][0]].type in OPERATOR_IDS:
                part = [chain[0]] + part            # "100 cm = 1 m" at the start of a line
                continue
            if not right and _letter_and_sign(edge, chain[0], pt):
                part = [chain[0]] + part            # "a - b = 3" at the start of a line: not the word "a"
                continue
            if not right and toks[edge].type in SIGNS | {TYPE["plus"]} and sign.type in BEHIND_LEFT:
                part = [chain[0]] + part            # the run began at the minus of "2203.50 - $339": take its left part
                continue
            if sign.type == TYPE["function"] and not right:
                part = [chain[0]] + part
                continue
            more = _percent_of(part, chain, toks, right)
            if more:
                part = part + more if right else more[::-1] + part
                continue
            if sign.text == ":" and len(chain) > 1 and _ratio_colon([edge, chain[0], chain[1]][::1 if right else -1],
                                                                  chain[0], toks):
                part = part + chain[:2] if right else chain[1::-1] + part
                continue
            if right and sign.text.lower() in UNITS and toks[edge].type in NUMBERS:
                part = part + chain[:1]             # "15 cm"
                continue
            if sign.type in CARRIES and len(chain) > 2 and toks[chain[1]].text.lower() in UNITS and \
                    toks[chain[2]].type in NUMBERS and not right and _within(toks[chain[1]], toks[chain[2]], False):
                part = chain[2::-1] + part          # "12 cm + 3 cm"
                continue
            if sign.text == "^" and len(chain) > 1 and toks[chain[1]].type in TOUCHING and \
                    _within(sign, toks[chain[1]], right):
                part = part + chain[:2] if right else chain[1::-1] + part
                continue
            if sign.type not in CARRIES or len(chain) < 2 or not _within(sign, toks[chain[1]], right) or \
                    toks[chain[1]].type not in BEHIND | ({TYPE["close"]} if not right else {TYPE["open"]}):
                break
            a, b = (toks[edge], toks[chain[1]]) if right else (toks[chain[1]], toks[edge])
            if sign.type == TYPE["hyphen"]:
                before, after = sign.box.x0 - a.box.x1, b.box.x0 - sign.box.x1
                if sign.text not in "-\u2013" or abs(before - after) > 0.25 * sign.size:
                    break
            part = part + chain[:2] if right else chain[1::-1] + part
    return part


def _letter_and_sign(sign: int, letter: int, pt: PageTokens) -> bool:
    """A lone letter, then a sign with the same space on both of its sides, and nothing before them."""
    toks = pt.tokens
    a, s = toks[letter], toks[sign]
    if s.type not in SIGNS or a.type not in LONE_LETTERS or not pt.right[sign]:
        return False
    before, after = s.box.x0 - a.box.x1, toks[pt.right[sign][0]].box.x0 - s.box.x1
    alone = not pt.left[letter] or a.box.x0 - toks[pt.left[letter][0]].box.x1 > JOIN_GAP * a.size
    return alone and abs(before - after) <= 0.15 * s.size and before <= 0.5 * s.size


def _percent_of(part: list[int], chain: list[int], toks: list[Token], right: bool) -> list[int]:
    """"25% of 80 = 20" is one expression: take "25% of" on the left, or "of 80" after "25%"."""
    names = [TYPES[toks[j].type] for j in chain[:3]]
    of = lambda j: toks[j].text.lower() == "of"
    numbers = ("integer", "digit", "decimal")
    if not right and len(chain) >= 3 and of(chain[0]) and names[1] == "percent" and names[2] in numbers:
        return chain[:3] if all(_within(toks[a], toks[b], False) for a, b in zip([part[0]] + chain[:2], chain[:3])) \
            else []
    if right and len(chain) >= 2 and toks[part[-1]].type == TYPE["percent"] and of(chain[0]) and names[1] in numbers:
        return chain[:2] if all(_within(toks[a], toks[b], True) for a, b in zip([part[-1]] + chain[:1], chain[:2])) \
            else []
    return []


def _within(a: Token, b: Token, right: bool) -> bool:
    gap = b.box.x0 - a.box.x1 if right else a.box.x0 - b.box.x1
    return gap <= 0.65 * a.size and abs(a.base - b.base) <= 0.2 * a.size


def _leading_sign(part: list[int], pt: PageTokens) -> list[int]:
    """Never lose a sign in front: "-2(3x + 1)", "+5 - 3". A dash with something close on its other side is not a
    sign, and a plus counts only when nothing at all stands before it, or only the problem's label ("e)  + 2 - 3")."""
    first = pt.tokens[part[0]]
    for j in pt.left[part[0]][:1]:
        t = pt.tokens[j]
        before = pt.left[j][:1]
        alone = not before or t.box.x0 - pt.tokens[before[0]].box.x1 > 0.5 * t.size
        if TYPES[t.type] in ("minus", "hyphen") and alone and first.box.x0 - t.box.x1 <= 0.5 * t.size \
                and abs(t.base - first.base) <= 0.2 * t.size:
            return [j] + part
        gap = first.box.x0 - t.box.x1
        if t.type == TYPE["plus"] and t.text == "+" and abs(t.base - first.base) <= 0.1 * t.size and \
                not (before and t.box.x0 - pt.tokens[before[0]].box.x1 <= PLUS_ALONE * t.size) and \
                gap <= (0.5 if _after_label(pt, j) else 0.15) * t.size:
            return [j] + part
    return part


def _after_label(pt: PageTokens, k: int) -> bool:
    """The list label of this problem ("e)") is right before token k: the problem starts here."""
    t = pt.tokens[k]
    return any(0 <= t.box.x0 - o.box.x1 <= AFTER_LABEL * t.size and abs(o.base - t.base) <= 0.2 * t.size
               for o in pt.tokens if o.glyphs[0] in pt.pm.labels)


AFTER_LABEL = 5.0   # a label stands at most this far before its problem (em)
PLUS_ALONE = 1.0    # nothing this close before a leading plus (em), or it joins two parts
POINT_GAP = 0.6     # most space between the marks of a typed point "(–4, 8)", in font sizes
SIGNS = {TYPE["minus"], TYPE["hyphen"]}
_TIGHT_PAIR = re.compile(r"\d+(\.\d+)?,\d+(\.\d+)?")


def point_runs(pt: PageTokens) -> list[set[int]]:
    """Glyph ids of every typed point: "(", a number, a comma, a number, ")" on one line, close together, each
    number with an optional minus sign touching it. A pair of numbers in brackets is a point or a pair, never prose."""
    toks, out = pt.tokens, []
    for k, t in enumerate(toks):
        if t.text != "(":
            continue
        line = sorted((j for j in pt._window(t.box.cy - 0.3 * t.size, t.box.cy + 0.3 * t.size)
                       if toks[j].box.x0 >= t.box.x1 - 0.1 * t.size and abs(toks[j].base - t.base) <= 0.2 * t.size
                       and abs(toks[j].size - t.size) <= 0.2 * t.size), key=lambda j: toks[j].box.x0)
        run, edge = [k], t.box.x1
        for j in line[:8]:
            if toks[j].box.x0 - edge > POINT_GAP * t.size:
                break
            run.append(j)
            edge = toks[j].box.x1
            if toks[j].text == ")":
                break
        if _is_point([toks[j] for j in run]):
            out.append({i for j in run for i in toks[j].glyphs})
    return out


def _is_point(run: list[Token]) -> bool:
    if len(run) < 3 or run[-1].text != ")":
        return False
    parts, part = [], []
    for t in run[1:-1]:
        if t.text == ",":
            parts.append(part)
            part = []
        elif _TIGHT_PAIR.fullmatch(t.text) and not _DECIMAL.fullmatch(t.text):
            # "3,4" typed with no space is one token; "1,800" is a number, not a pair
            left, right = t.text.split(",")
            parts.append(part + [replace(t, text=left, type=token_type(left))])
            part = [replace(t, text=right, type=token_type(right))]
        else:
            part.append(t)
    parts.append(part)
    if len(parts) != 2:
        return False
    for part in parts:
        if not part or part[-1].type not in NUMBERS or len(part) > 2:
            return False
        if len(part) == 2 and (part[0].type not in SIGNS or part[1].box.x0 - part[0].box.x1 > 0.15 * part[0].size):
            return False
    return True


def algebra_runs(pt: PageTokens) -> list[set[int]]:
    """Glyph ids of short algebra typed inside a sentence that the network can pass over: "equivalent to q + 84.",
    "Evaluate 10C \u2212 8b for C", "to 3(5n).", "because 1.25 < 0.3.". Only a complete expression on one line counts (_is_algebra), with a
    small-letter word right before it and a word or a full stop right after it, so nothing of it can be cut off."""
    toks, out, seen = pt.tokens, [], set()
    for k in sorted(range(len(toks)), key=lambda k: toks[k].box.x0):
        if k in seen or toks[k].type not in ALGEBRA:
            continue
        run = [k]
        while True:
            near = pt.right[run[-1]][:1]
            if not near or near[0] in run or toks[near[0]].type not in ALGEBRA or \
                    not _level(toks[run[-1]], toks[near[0]], WORD_GAP):
                break
            run.append(near[0])
        seen.update(run)
        before, after = pt.left[k][:1], pt.right[run[-1]][:1]
        if not before or not after or not _is_algebra([toks[j] for j in run]):
            continue
        word, stop = toks[before[0]], toks[after[0]]
        if word.type in (TYPE["word"], TYPE["word2"]) and _level(word, toks[k], WORD_GAP) and \
                _level(toks[run[-1]], stop, WORD_GAP) and stop.type in (TYPE["word"], TYPE["word2"], TYPE["period"]):
            out.append({i for j in run for i in toks[j].glyphs})
    return out


def _level(a: Token, b: Token, gap: float) -> bool:
    """b stands right behind a on the same line, in the same size."""
    return b.box.x0 - a.box.x1 <= gap * a.size and abs(a.base - b.base) <= 0.1 * a.size and \
        abs(a.size - b.size) <= 0.1 * a.size


def _is_algebra(run: list[Token]) -> bool:
    """Whole terms ("8", "x", "5n", "10C", "3(5n)", "(8 - x)") joined by + or a minus sign with the same space on both
    sides, holding a number and a small letter; or two numbers with one sign like < between them. The marks of a term touch. "3(b)" alone can be part b of problem 3, and
    f(x) needs a letter before a bracket: neither counts."""
    if len(run) < 3 or not any(t.type in NUMBERS for t in run) or \
            not any(t.type in (TYPE["var"], TYPE["compare"]) for t in run):
        return False
    text, last = "", None
    for t in run:
        touches = last is not None and t.box.x0 - last.box.x1 <= 0.12 * last.size
        name = TYPES[t.type]
        mark = "n" if t.type in NUMBERS else "v" if name == "var" else "V" if name.startswith("capital") else \
            "(" if t.text == "(" else ")" if t.text == ")" else "+" if name in ("plus", "minus", "hyphen") else "<"
        if last is not None and not touches and mark not in "+<" and text[-1] not in "+<(" and mark != ")":
            return False                             # two marks with a space and no sign between them
        text, last = text + mark, t
    for q, t in enumerate(run):
        if text[q] in "+<" and (not 0 < q < len(run) - 1 or
                               abs((t.box.x0 - run[q - 1].box.x1) - (run[q + 1].box.x0 - t.box.x1)) > 0.25 * t.size):
            return False
        if t.type == TYPE["hyphen"] and (t.text not in "-\u2013" or run[q + 1].box.x0 - t.box.x1 <= 0.1 * t.size):
            return False                             # "3-n" typed tight can be a name
    return bool(_ALGEBRA.fullmatch(text))


WORD_GAP = 0.65     # most space between a sentence and the algebra in it, and between the marks of the algebra (em)
ALGEBRA = NUMBERS | {TYPE[t] for t in ("var", "capital", "capital_choice", "open", "close", "plus", "minus", "hyphen",
                                      "compare")}
_TERM = r"(?:nv|nV|n|v)"
_SUM = rf"{_TERM}(?:\+{_TERM})"
_ALGEBRA = re.compile(rf"n?\({_SUM}+\)|n\(n[vV]\)|{_SUM}+|n<n")


def _is_minus(part: list[int], q: int, toks: list[Token]) -> bool:
    """A typed hyphen counts as minus only between two marks on its own line, and "3\u201312" with no gaps is a range."""
    a, h, b = toks[part[q - 1]], toks[part[q]], toks[part[q + 1]]
    if max(abs(a.base - h.base), abs(b.base - h.base)) > 0.2 * h.size:
        return False
    before, after = h.box.x0 - a.box.x1, b.box.x0 - h.box.x1
    if max(before, after) > 0.6 * h.size or abs(before - after) > 0.25 * h.size:
        return False
    return h.text == "-" or min(before, after) > 0.1 * h.size


def find_math(page: PageContent, finder: str = "both", model: FinderModel | None = None) -> list[Expression]:
    """finder: "rules" (bars, powers and roots only), "trained" (rule regions count only when the network agrees)
    or "both" (every rule region, plus the regions the network adds)."""
    pt = PageTokens(PageMath(page))
    probs = None
    if finder != "rules":
        model = model or default_finder()
        probs = model.probs(*pt.features())           # the network looks at the whole page, labels included
    sure, maybe = find_labels(pt)
    take_out(pt, sure)
    page.labels = pt.pm.labels = {i for k in sure for i in pt.tokens[k].glyphs}
    page.open_signs = set()
    page.answer_signs = {i for i in pt.pm.answers.values() if pt.pm.g(i).ch == "="}
    page.maybe_labels = {i: why for k, why in maybe.items() for i in pt.tokens[k].glyphs}
    links = address_marks(pt.pm)
    if probs is None:
        return _off_links(find_expressions(page, pm=pt.pm), links)
    runs = math_runs(pt, probs, model.cut, sure)
    taken = set().union(*runs) if runs else set()
    runs += [r for r in point_runs(pt) + algebra_runs(pt) if not r & page.labels]
    runs += [r for r in percent_runs(pt) if not r & page.labels and not r & taken]
    agree = None
    if finder == "trained":
        agree = {i for t, p in zip(pt.tokens, probs) if p >= model.cut for i in t.glyphs}
    return _off_links(find_expressions(page, pm=pt.pm, extra=runs, agree=agree,
                                       letters=lambda box, size: letters_after(pt, box, size)), links)


def _off_links(found: list[Expression], links: set[int]) -> list[Expression]:
    """Without the pieces that lie in a web address. The others keep their ids."""
    return [e for e in found if not e.glyphs or 2 * len(links & set(e.glyphs)) < len(e.glyphs)]
