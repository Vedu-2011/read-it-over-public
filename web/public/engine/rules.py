"""Simple position rules: find math on a page and build expression trees.

Seeds: a thin horizontal bar with marks right above and right below (fraction), a small raised mark right after
a number or letter (power), a radical sign (root). Each seed grows sideways over numbers, operators and other
seeds on the same line. The region is then parsed into a tree. This is the "rules only" engine; the trained
model (job 020) replaces the pairwise decisions, not this structure.
"""
from __future__ import annotations

import bisect
import statistics
import warnings
from dataclasses import dataclass, field
from functools import cached_property

from .chains import chain_up, short_lines
from .glyphs import Glyph, Line, PageContent
from .answers import answer_lines, answer_seeds, blank_line, ends_at_blank, name_before
from .units import Quantities, add_units, find_quantities, quantity_side
from .tree import BLANK, children, glyph_ids, leaf, lines_row, row

DIGITS = set("0123456789")
OPERATORS = set("+-\u2212\u2013\u00d7\u00f7=<>\u2264\u2265\u2260\u00b7\u22c5*()[]")
HYPHENS = {"-", "\u2010", "\u2011", "\u2013"}
RADICAL = "\u221a"
BLANK_MARKS = {"_", "\u25a1"}     # an answer line typed as underscores, or an empty box: said "blank"
INDEX_SIZE = 0.8       # the small 3 of a cube root is at most this size next to its root sign
ROOT_TALL = 1.2             # a root's top line is at most this far (em) over its sign's plain box, over a fraction
INDEX_RISE = 0.25      # ... and sits at least this far above the sign's baseline (em)
MIXED_LOW = 0.1        # a small fraction whose bottom is at most this far above the line belongs to a mixed number (em)
MIXED_DEEP = -0.25     # ... and one that hangs this far below the line cannot be a power, whatever its size (em)
TINY = 0.65            # a fraction set this small beside its number could be either (font size ratio)
POWER_HIGH = 0.2       # a fraction used as a power has its bottom at least this far above the line (em)
LONG_DASHES = {"\u2014", "\u2013", "\u2015", "\u2212"}
BULLETS = {"\u2022", "\u25cf", "\u2219"}
POINT_MARKS = {".", ","}                # sets, not strings: a glyph with no character (None) is simply not in them
MINUS_SIGNS = {"-", "\u2212"}
CLOSERS = {")", "]"}
# A root's top line typed as a row of dashes (New York 2023 grade 8). Where each one's ink sits, in font sizes above
# its baseline, when the font does not give the real ink box.
RULE_INK = {"\u2212": 0.27, "-": 0.27, "\u2010": 0.27, "\u2011": 0.27, "\u2013": 0.27, "\u2014": 0.27,
            "\u2015": 0.27, "_": -0.1, "\u203e": 0.8, "\u00af": 0.8}
CAP = 0.70             # cap height of digits, in font sizes
GAP_ATTACH = 0.6       # numerator/denominator must start within this many sizes of the bar
GAP_EQUALS = 0.9       # ... and an equals sign may stand a little further off, "= ____" after a few spaces
GAP_ROW = 0.6          # sideways growth: next mark within this many sizes
SUP_RATIO = 0.93       # a power is at most this size relative to its base
SUP_RAISE = (0.2, 0.75)
SUB_DROP = 0.1         # TeX lowers the 2 of y2 by exactly 0.15 em
WHOLE_WORDS = set("sin cos tan log ln sec csc cot min max cm mm km ft in lb oz kg mg ml hr mi yd is of to or if at".split())
UNIT_WORDS_SHORT = set("cm mm km ft lb oz kg mg ml hr mi yd".split())   # in WHOLE_WORDS as units only
SMALL_WORDS = {"of", "is", "to", "or", "if", "at"}
FUNCTION_NAMES = ("sin", "cos", "tan", "log", "ln")
ORDINALS = {"st", "nd", "rd", "th"}


@dataclass(frozen=True)
class Box:
    x0: float
    y0: float
    x1: float
    y1: float

    @cached_property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @cached_property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @cached_property
    def w(self) -> float:
        return self.x1 - self.x0

    def union(self, other: "Box") -> "Box":
        return Box(min(self.x0, other.x0), min(self.y0, other.y0), max(self.x1, other.x1), max(self.y1, other.y1))

    def as_list(self) -> list[float]:
        return [round(self.x0, 2), round(self.y0, 2), round(self.x1, 2), round(self.y1, 2)]


def vbox(g: Glyph) -> Box:
    """Visual box: the real ink box when known, else baseline to cap height across the advance. Worked out once per
    glyph and kept beside its fields: the checks ask for it many times."""
    kept = g.__dict__.get("_vbox")
    if kept is None:
        x, y = g.origin
        kept = g.__dict__["_vbox"] = Box(*g.bbox) if g.tight else Box(x, y, x + g.advance, y + CAP * g.size)
    return kept


def is_math_char(ch: str | None) -> bool:
    return ch is not None and (ch in DIGITS or ch in OPERATORS or ch.isalpha() or ch in POINT_MARKS)


STOPPED = "the engine stopped on this math"


@dataclass
class Expression:
    page: int
    glyphs: list[int]             # page-level glyph indices in this region
    lines: list[int]              # page-level line indices (bars) used
    roots: list[int] = field(default_factory=list)
    tree: dict | None = None
    bbox: Box | None = None
    kinds: set[str] = field(default_factory=set)
    id: str = ""
    parts: list[tuple[list[int], list[int]]] = field(default_factory=list)   # (glyphs, bars) of each printed line
    stopped: str | None = None         # the name of the error when building the tree failed; the reading is then "Can't tell"


def stopped_on(err: Exception) -> str:
    """The name of the error, for a formula that comes back as "Can't tell". It also warns, and the tests, the guard and the random page run
    treat that warning as a failure: a mistake in the engine must not look like a careful "Can't tell"."""
    name = type(err).__name__
    warnings.warn(f"{STOPPED} ({name}: {err})", RuntimeWarning, stacklevel=2)
    return name


class PageMath:
    def __init__(self, page: PageContent):
        self.page = page
        self.glyphs = page.glyphs
        self.atoms = [g.i for g in page.glyphs if g.visible and g.ch is not None and g.ch.strip() or
                      (g.visible and g.ch is None)]
        self.box = {g.i: vbox(g) for g in page.glyphs}
        self.bars = [k for k, ln in enumerate(page.lines) if ln.visible and ln.kind == "hbar"]
        self.dash_bars = self._dash_bars()            # bars typed as a long dash; their key is -(glyph id) - 1
        self.bars += [-i - 1 for i in self.dash_bars]
        self.atoms = [i for i in self.atoms if i not in self.dash_bars]
        self.typed_rules = self._typed_root_rules()   # radical glyph -> (dash glyphs that draw its top line, box)
        self.rule_glyphs = {i for ids, _box in self.typed_rules.values() for i in ids}
        self.atoms = [i for i in self.atoms if i not in self.rule_glyphs]
        self.dots = {i for i in self.atoms if self.glyphs[i].ch in BULLETS and self._is_times_dot(i)}
        self.labels: set[int] = set()                # glyphs of list labels ("4)"), never part of the math
        self.answers: dict[int, int] = answer_lines(self)      # drawn answer line -> the sign it lies beside
        self.names: list[list[int]] = []             # words that name an answer: "Minimum" in "Minimum = ____"
        self.unit_of: dict[int, int] = {}            # marks of a unit or thing after a number -> which word they are in
        self.unit_times: set[int] = set()            # letters x between two quantities
        self._word_letters: dict[int, bool] = {}     # filled on first ask; atoms and boxes never change after here

    # ------------------------------------------------------------ helpers
    def g(self, i: int) -> Glyph:
        return self.glyphs[i]

    def size_near(self, box: Box) -> float:
        sizes = [self.g(i).size for i in self.atoms
                 if box.x0 - 2 <= self.box[i].cx <= box.x1 + 2 and abs(self.box[i].cy - box.cy) < 30]
        return statistics.median(sizes) if sizes else 12.0

    def is_word_letter(self, i: int) -> bool:
        """A letter with another letter right next to it on the same line: part of a word, not a variable."""
        cache = getattr(self, "_word_letters", None)
        if cache is None:                             # asked while __init__ is still building the atoms
            return self._word_letter(i)
        if i not in cache:
            cache[i] = self._word_letter(i)
        return cache[i]

    def near_baseline(self, lo: float, hi: float) -> list[int]:
        """Atoms whose baseline y is between lo and hi (a little slack each side; callers test exactly), in atom
        order. Sorted once, so asking about every glyph on a dense page stays fast."""
        index = getattr(self, "_by_baseline", None)
        if index is None or index[2] is not self.atoms:
            pos = {a: k for k, a in enumerate(self.atoms)}
            pairs = sorted((self.g(a).origin[1], pos[a], a) for a in self.atoms)
            index = self._by_baseline = ([p[0] for p in pairs], pairs, self.atoms)
        ys, pairs, _ = index
        found = pairs[bisect.bisect_left(ys, lo - 1e-6):bisect.bisect_right(ys, hi + 1e-6)]
        return [a for _y, _k, a in sorted(found, key=lambda p: p[1])]

    def _word_letter(self, i: int) -> bool:
        g = self.g(i)
        if g.ch is None or not g.ch.isalpha():
            return False
        b = self.box[i]
        reach = abs(0.2 * g.size)
        index = getattr(self, "_letters", None)
        if index is None or index[2] is not self.atoms:      # the letters alone, by baseline: most pages are mostly words
            pairs = sorted((self.g(a).origin[1], a) for a in self.atoms if (self.g(a).ch or "").isalpha())
            index = self._letters = ([p[0] for p in pairs], pairs, self.atoms)
        ys, pairs, _ = index
        for k in range(bisect.bisect_left(ys, g.origin[1] - reach - 1e-6), bisect.bisect_right(ys, g.origin[1] + reach + 1e-6)):
            j = pairs[k][1]
            if j == i or abs(pairs[k][0] - g.origin[1]) > 0.2 * g.size:
                continue
            ob = self.box[j]
            if -0.05 * g.size <= ob.x0 - b.x1 <= 0.25 * g.size or -0.05 * g.size <= b.x0 - ob.x1 <= 0.25 * g.size:
                return True
        return False

    def bar_box(self, k: int) -> Box:
        return self.dash_bars[-k - 1] if k < 0 else Box(*self.page.lines[k].bbox)

    def _dash_bars(self) -> dict[int, Box]:
        """Long dashes used as fraction bars: a number or letter sits tight above and tight below the dash."""
        out = {}
        for i in self.atoms:
            g = self.g(i)
            if g.ch not in LONG_DASHES:
                continue
            x, y, s = g.origin[0], g.origin[1], g.size
            bar = Box(x, y + 0.26 * s, x + g.advance, y + 0.32 * s)
            near = [self.box[j] for j in self.atoms if bar.x0 <= self.box[j].cx <= bar.x1 and j != i
                    and (self.g(j).ch or "").isalnum() and self.g(j).size <= 1.15 * s]
            if any(-0.1 * s <= b.y0 - bar.y1 <= 0.35 * s for b in near) and \
                    any(-0.1 * s <= bar.y0 - b.y1 <= 0.35 * s for b in near):
                out[i] = bar
        return out

    def _rule_ink(self, i: int) -> Box | None:
        g = self.g(i)
        if g.ch not in RULE_INK:
            return None
        if g.tight:
            return Box(*g.bbox)
        y = g.origin[1] + RULE_INK[g.ch] * g.size
        return Box(g.origin[0], y - 0.03 * g.size, g.origin[0] + g.advance, y + 0.03 * g.size)

    def _typed_root_rules(self) -> dict[int, tuple[list[int], Box]]:
        """A root whose top line is typed as dashes: thin dashes that start where the sign ends, at its top, and
        follow each other with no gap. Every radicand mark must sit under them."""
        out = {}
        for i in self.atoms:
            g = self.g(i)
            if g.ch != RADICAL or self._overbar_line(i) is not None:
                continue
            rb, size = Box(*g.bbox), g.size
            dashes = []
            for j in self.atoms:
                ink = self._rule_ink(j)
                if j == i or ink is None or ink.y1 - ink.y0 > 0.15 * size or not 0.7 * size <= self.g(j).size <= 1.3 * size:
                    continue
                if abs(ink.cy - rb.y1) <= 0.3 * size and ink.x1 > rb.x1 - 0.1 * size:
                    dashes.append((ink, j))
            dashes.sort(key=lambda t: t[0].x0)
            if not dashes or not rb.x1 - 0.4 * size <= dashes[0][0].x0 <= rb.x1 + 0.3 * size:
                continue
            chain, box = [dashes[0][1]], dashes[0][0]
            for ink, j in dashes[1:]:
                if ink.x0 > box.x1 + 0.15 * size:
                    break
                chain.append(j)
                box = box.union(ink)
            if box.w < 0.5 * size:
                continue
            out[i] = (sorted(chain), box)
        return out

    def _overbar_line(self, i: int) -> int | None:
        """The drawn line over a root's radicand: it starts where the sign ends, at the sign's top. With a stacked
        fraction under the root there are two such lines, and the root's own is the one over the top number. (Word
        stretches the sign for a fraction but keeps its plain box, so that line may be up to ROOT_TALL em higher.)"""
        rb, size = Box(*self.g(i).bbox), self.g(i).size
        near = [k for k in self.bars if k >= 0 and abs(self.bar_box(k).x0 - rb.x1) < 0.4 * size
                and rb.y0 < self.bar_box(k).y0 <= rb.y1 + ROOT_TALL * size]
        for low in near:
            lb = self.bar_box(low)
            for k in near:
                top = self.bar_box(k)
                if top.y0 > max(lb.y1, rb.cy) and top.x1 >= lb.x1 - 0.1 * size and any(
                        lb.x0 <= self.box[j].cx <= lb.x1 and lb.cy < self.box[j].cy < top.cy for j in self.atoms) and \
                        self.fraction_seed(low) is not None:
                    return k
        return next((k for k in near if rb.cy <= self.bar_box(k).y0 <= rb.y1 + 0.4 * size), None)

    def _under_root(self, i: int, bar: int) -> list[int]:
        """Fraction bars between a root's top line and the bottom of its sign, inside the line's columns."""
        rb, size, top = Box(*self.g(i).bbox), self.g(i).size, self.bar_box(bar)
        return [k for k in self.bars if k != bar and top.x0 - 0.1 * size <= self.bar_box(k).x0
                and self.bar_box(k).x1 <= top.x1 + 0.1 * size and rb.y0 < self.bar_box(k).cy < top.y0]

    def _is_times_dot(self, i: int) -> bool:
        """A round dot with a number, letter, bracket or fraction bar close on both sides means times. With nothing
        close on one side it is a list bullet."""
        b, size = self.box[i], self.g(i).size
        near = [self.box[j] for j in self.atoms if j != i and abs(self.box[j].cy - b.cy) <= 0.4 * size
                and (self.g(j).ch or "").isalnum() | (self.g(j).ch in ("(", ")"))]
        near += [self.bar_box(k) for k in self.bars
                 if abs(self.bar_box(k).cy - b.cy) <= 0.4 * size
                 and self.bar_box(k).w < 6 * size]
        return any(0 <= b.x0 - o.x1 <= size for o in near) and any(0 <= o.x0 - b.x1 <= size for o in near)

    # ------------------------------------------------------------ fractions
    def stack(self, bar: int, side: str, glyph_pool: set[int], bar_pool: set[int]) -> tuple[list[int], list[int]]:
        """Marks stacked right above (side='n') or below (side='d') a bar, plus anything hanging off nested bars."""
        bb = self.bar_box(bar)
        size = self.size_near(bb)
        span = (bb.x0 - 0.2 * size, bb.x1 + 0.2 * size)
        got_g: list[int] = []
        got_b: list[int] = []
        anchors = [bb]   # bars whose edges can attach things
        # Glyphs on the right side of the bar, in pool order. Boxes never move and got_g and anchors only grow, so each
        # pair is looked at once: a candidate remembers how far down the lists it looked, and a taken glyph marks its neighbours.
        open_ids = [i for i in sorted(glyph_pool) if self._stack_side_ok(self.box[i], bb, span, side, size)]
        open_bars = [(k, self.bar_box(k)) for k in sorted(bar_pool) if self._under_or_over(k, bar, bb, span, side)]
        seen = {i: 0 for i in open_ids}
        fresh = True                  # a bar was added since the last pass, so every candidate has something new to look at
        seen_bar = {k: (0, 0) for k, _ in open_bars}
        near_open = _Grid(size)       # the candidates by place, so a taken glyph only looks at the ones close by
        for i in open_ids:
            near_open.add(i, self.box[i])
        beside: set[int] = set()      # candidates that stand beside a taken glyph
        changed = True
        while changed:
            changed = False
            left = []
            for i in open_ids:
                if not fresh and i not in beside:
                    left.append(i)
                    continue
                b = self.box[i]
                if i not in beside and not any(_gap_to(a, b, side if a is bb else None) <= GAP_ATTACH * size
                                               for a in anchors[seen[i]:]):
                    seen[i] = len(anchors)
                    left.append(i)
                    continue
                got_g.append(i)
                beside.update(k for k in near_open.near(b, 0.4 * size) if k not in beside and _beside(b, self.box[k], size))
                changed = True
            open_ids = left
            more, fresh = [], False
            for k, kb in open_bars:
                a0, g0 = seen_bar[k]
                if any(_gap_to(a, kb, side if a is bb else None) <= GAP_ATTACH * size for a in anchors[a0:]) or \
                        any(_gap_to(self.box[j], kb, None) <= GAP_ATTACH * size for j in got_g[g0:]):
                    got_b.append(k)
                    anchors.append(kb)
                    changed = fresh = True
                else:
                    seen_bar[k] = (len(anchors), len(got_g))
                    more.append((k, kb))
            open_bars = more
        return got_g, got_b

    def _under_or_over(self, k: int, bar: int, bb: Box, span: tuple[float, float], side: str) -> bool:
        """Bar k sits inside this bar's columns, is no wider, and is on the asked side of it."""
        kb = self.bar_box(k)
        return k != bar and span[0] <= kb.cx <= span[1] and kb.w <= bb.w and (kb.y0 > bb.y1 if side == "n" else kb.y1 < bb.y0)

    @staticmethod
    def _stack_side_ok(b: Box, bb: Box, span: tuple[float, float], side: str, size: float) -> bool:
        """b sits inside the bar's columns and on the asked side of it (fixed tests, done once per stack call)."""
        if not span[0] <= b.cx <= span[1]:
            return False
        return not (side == "n" and b.y0 < bb.y1 - 0.15 * size or side == "d" and b.y1 > bb.y0 + 0.15 * size)

    def fraction_seed(self, bar: int) -> tuple[list[int], list[int]] | None:
        pool = set(self.atoms)
        num, nb = self.stack(bar, "n", pool, set(self.bars))
        den, db = self.stack(bar, "d", pool, set(self.bars))
        if not num or not den:
            return None
        rates = sum(1 for i in num + den if self.is_word_letter(i)) > 2 and all(quantity_side(self, s) for s in (num, den))
        if not all(is_math_char(self.g(i).ch) or self.g(i).ch in (None, RADICAL) or rates and self.g(i).ch == "/" for i in num + den):
            return None
        if sum(1 for i in num + den if self.is_word_letter(i)) > 2:
            sides = [quantity_side(self, side) for side in (num, den)]
            if nb or db or None in sides:        # "0.4 grams" over "10 grams/hour" is one, a rule between words is not
                return None
            add_units(self, [w for side in sides for w in side])
        first = min(num, key=lambda i: self.box[i].x0)
        if self.g(first).ch in {"+", "\u00d7"} and len(num) > 1:
            return None                      # "+ 13" over a rule is a column sum, not a fraction
        bb = self.bar_box(bar)
        size = self.size_near(bb)
        content_w = max(_span(self.box, num).w, _span(self.box, den).w)
        if bb.w < 0.6 * content_w or bb.w > content_w + 2.0 * size:
            return None
        return num + den, [bar] + nb + db

    # ------------------------------------------------------------ powers
    def power_seeds(self) -> list[list[int]]:
        seeds = []
        for i in self.atoms:
            g = self.g(i)
            if g.ch is None or not (g.ch in DIGITS or g.ch == ")" or (g.ch.isalpha() and not self.is_word_letter(i))):
                continue
            b = self.box[i]
            lo, hi = sorted((g.origin[1] + SUP_RAISE[0] * g.size, g.origin[1] + SUP_RAISE[1] * g.size))
            for j in self.near_baseline(lo, hi):
                h = self.g(j)
                if j == i or h.ch is None or not (h.ch in DIGITS or h.ch.isalpha() or h.ch in MINUS_SIGNS):
                    continue
                if h.size > SUP_RATIO * g.size:
                    continue
                raise_ = h.origin[1] - g.origin[1]
                if not SUP_RAISE[0] * g.size <= raise_ <= SUP_RAISE[1] * g.size:
                    continue
                gap = self.box[j].x0 - b.x1
                if not -0.1 * g.size <= gap <= 0.3 * g.size:
                    continue
                if h.ch.isalpha() and self.is_word_letter(j):
                    continue   # a raised word ("rd", "th", a footnote) is not a power
                word = self._raised_word(j)
                if word.lower() in ORDINALS:
                    continue
                seeds.append([i, j])
        return seeds

    def _raised_word(self, j: int) -> str:
        h = self.g(j)
        letters = [k for k in self.atoms if abs(self.g(k).origin[1] - h.origin[1]) < 0.1 * h.size
                   and self.g(k).size == h.size and 0 <= self.box[k].x0 - self.box[j].x0 < 3 * h.size]
        letters.sort(key=lambda k: self.box[k].x0)
        return "".join(self.g(k).ch or "" for k in letters)

    # ------------------------------------------------------------ roots
    def root_seeds(self) -> list[tuple[int, list[int], int | None]]:
        """(radical glyph, radicand glyphs, overbar line index or None). The index of a root: root_index()."""
        out = []
        for i in self.atoms:
            if self.g(i).ch != RADICAL:
                continue
            rb = Box(*self.g(i).bbox)
            size = self.g(i).size
            bar = self._overbar_line(i)
            typed = self.typed_rules.get(i)
            right = self.bar_box(bar).x1 if bar is not None else typed[1].x1 if typed else rb.x1 + 1.2 * size
            inside = [j for j in self.atoms if j != i and rb.x1 - 0.1 * size <= self.box[j].cx <= right
                      and self.box[j].y1 <= (rb.y1 + 0.3 * size) and self.box[j].y0 >= rb.y0 - 0.2 * size]
            if bar is None and not typed:
                inside = self._bracket_after(i, inside)
            index = self.root_index(i)
            if bar is not None:                 # a stacked fraction under the root: both of its numbers belong inside
                top = self.bar_box(bar)
                for k in self._under_root(i, bar):
                    for side in "nd":
                        inside += [j for j in self.stack(k, side, set(self.atoms) - {i, *index, *inside}, set())[0]
                                   if self.box[j].y1 <= top.y1 + 0.1 * size and top.x0 - 0.1 * size <= self.box[j].cx <= top.x1]
            inside = [j for j in inside if j not in index]
            if typed and any(self.box[j].y1 > typed[1].cy + 0.1 * size for j in inside):
                continue                    # something pokes up through the typed line: not a root's top line
            if inside:
                out.append((i, inside, bar))
        return out

    def _bracket_after(self, i: int, inside: list[int]) -> list[int]:
        """A root sign with no top line, typed right before a bracket: everything up to the bracket's other half is under it."""
        size, x = self.g(i).size, self.box[i].x1
        first = min((j for j in inside if self.box[j].cx > x), key=lambda j: self.box[j].x0, default=None)
        if first is None or self.g(first).ch not in ("(", "["):
            return inside
        g, depth, out, edge = self.g(first), 0, [], self.box[first].x0
        for j in sorted((j for j in self.atoms if j != i and self.box[j].cx > x and abs(self.g(j).origin[1] - g.origin[1]) <= 0.6 * size
                         and self.box[j].y0 < self.box[first].y1 and self.box[j].y1 > self.box[first].y0), key=lambda j: self.box[j].x0):
            if self.box[j].x0 - edge > GAP_ROW * size:
                break
            out.append(j)
            edge = max(edge, self.box[j].x1)
            depth += (self.g(j).ch in ("(", "[")) - (self.g(j).ch in (")", "]"))
            if depth == 0:
                return out
        return inside

    def root_index(self, i: int) -> list[int]:
        """The small number tucked over the left arm of root sign i: the 3 of a cube root. It starts over the sign
        itself; a power of the part before the root ends before the sign starts."""
        g, sign = self.g(i), self.box[i]
        found = [j for j in self.atoms if self.g(j).ch in DIGITS and self.g(j).size <= INDEX_SIZE * g.size
                 and sign.x0 <= self.box[j].cx <= sign.x0 + 0.6 * sign.w
                 and self.g(j).origin[1] - self.box[i].y0 >= INDEX_RISE * g.size and self.box[j].y1 <= sign.y1 + 0.6 * g.size]
        return sorted(found, key=lambda j: self.box[j].x0)

    # ------------------------------------------------------------ growth
    def grow(self, glyph_ids: set[int], line_ids: set[int], taken: set[int]) -> set[int]:
        """Add numbers, operators and lone letters on the same line, left and right."""
        changed = True
        while changed:
            changed = False
            region = _span(self.box, list(glyph_ids))
            for k in line_ids:
                region = region.union(self.bar_box(k))
            size = max(statistics.median(self.g(i).size for i in glyph_ids),        # a small fraction under a full-size root
                       *(self.g(i).size for i in glyph_ids if self.g(i).ch == RADICAL), 0)
            low, high = region.y0 - 0.1 * size, region.y1 + 0.1 * size
            for j in self.atoms:
                b = self.box[j]
                if not low <= b.cy <= high or j in glyph_ids or j in taken or j in self.labels:
                    continue
                g = self.g(j)
                if g.ch is None or not (g.ch in DIGITS or g.ch in OPERATORS or j in self.dots or g.ch in POINT_MARKS
                                        or g.ch in BLANK_MARKS or g.ch == "%" and self._right_after(j, glyph_ids, line_ids)
                                        or (g.ch.isalpha() and not self.is_word_letter(j))):
                    continue
                gap = min(abs(b.x0 - region.x1), abs(region.x0 - b.x1))
                if b.x0 >= region.x0 and b.x1 <= region.x1:
                    gap = 0
                if gap > (GAP_EQUALS if g.ch == "=" else GAP_ROW) * size:
                    continue
                if g.ch in POINT_MARKS and not self._between_digits(j, glyph_ids):
                    continue
                if g.ch not in OPERATORS and any(k in self.answers and (self.bar_box(k).x1 >= region.x1 - 0.01 and b.x0 >= region.x1 - 0.5
                                                 or self.bar_box(k).x0 <= region.x0 + 0.01 and b.x1 <= region.x0 + 0.5) for k in line_ids):
                    continue   # after an answer line only a sign carries on; a letter there starts the next item
                if g.ch in HYPHENS and self._joins_a_word(j):
                    continue
                if self._blocked(j, region, glyph_ids, size):
                    continue
                if g.ch not in OPERATORS and j not in self.dots and gap > 0.3 * size and not self._edge_is_operator(j, glyph_ids, line_ids):
                    continue   # two numbers side by side with only space between them are a list, not one expression
                glyph_ids.add(j)
                changed = True
        return glyph_ids

    def _right_after(self, j: int, glyph_ids: set[int], line_ids: set[int]) -> bool:
        """Mark j follows a number, bracket or fraction of the region closely: the percent sign of "5 1/7 %"."""
        b, size = self.box[j], self.g(j).size
        ends = [self.box[k] for k in glyph_ids if self.g(k).ch in DIGITS | CLOSERS] + [self.bar_box(k) for k in line_ids]
        return any(-0.05 * size <= b.x0 - e.x1 <= 0.3 * size and b.y0 - 0.1 * size <= e.cy <= b.y1 + 0.1 * size for e in ends)

    def _joins_a_word(self, j: int) -> bool:
        """The hyphen in "1/2-pound" belongs to the word after it."""
        b, size = self.box[j], self.g(j).size
        return any(self.is_word_letter(k) and 0 <= self.box[k].x0 - b.x1 + 0.05 * size <= 0.2 * size
                   and abs(self.g(k).origin[1] - self.g(j).origin[1]) < 0.2 * size for k in self.atoms)

    def _blocked(self, j: int, region: Box, glyph_ids: set[int], size: float) -> bool:
        """True when another mark (a list comma, a word) sits on the same line between the region and glyph j."""
        b = self.box[j]
        lo, hi = (region.x1, b.x0) if b.x0 >= region.x1 else (b.x1, region.x0)
        if hi <= lo:
            return False
        for k in self.atoms:
            if k in glyph_ids or k == j:
                continue
            kb = self.box[k]
            if lo - 0.01 <= kb.cx <= hi + 0.01 and abs(self.g(k).origin[1] - self.g(j).origin[1]) < 0.3 * size:
                return True
        return False

    def _edge_is_operator(self, j: int, glyph_ids: set[int], line_ids: set[int]) -> bool:
        """The region mark nearest to glyph j on its side is an operator glyph (so j continues the expression)."""
        b = self.box[j]
        best, best_gap = None, float("inf")
        for k in glyph_ids:
            kb = self.box[k]
            gap = b.x0 - kb.x1 if kb.cx < b.cx else kb.x0 - b.x1
            if gap >= -0.5 and gap < best_gap:
                best, best_gap = ("g", k), gap
        for k in line_ids:
            kb = self.bar_box(k)
            gap = b.x0 - kb.x1 if kb.cx < b.cx else kb.x0 - b.x1
            if gap >= -0.5 and gap < best_gap:
                best, best_gap = ("l", k), gap
        return best is not None and best[0] == "g" and (self.g(best[1]).ch in OPERATORS or best[1] in self.dots)

    def _between_digits(self, j: int, glyph_ids: set[int]) -> bool:
        b = self.box[j]
        size = self.g(j).size
        right = [k for k in self.atoms if self.g(k).ch in DIGITS and 0 <= self.box[k].x0 - b.x1 < 0.3 * size
                 and abs(self.g(k).origin[1] - self.g(j).origin[1]) < 0.2 * size]
        return bool(right)


def _gap_to(anchor: Box, b: Box, side: str | None) -> float:
    """Vertical gap between an anchor (bar) and a mark: on the given side, or either side when side is None."""
    if side == "n":
        return b.y0 - anchor.y1
    if side == "d":
        return anchor.y0 - b.y1
    return max(b.y0 - anchor.y1, anchor.y0 - b.y1, 0.0)


class _Grid:
    """Boxes filed under every square (one font size wide) they cover, so a search only looks at nearby ones."""
    MAX_CELLS = 64          # a box covering more squares than this is kept on a list that is always searched

    def __init__(self, size: float):
        self.cell = max(size, 1.0)
        self.cells: dict[tuple[int, int], list[int]] = {}
        self.wide: list[int] = []

    def _span(self, lo: float, hi: float) -> range:
        return range(int(lo // self.cell), int(hi // self.cell) + 1)

    def add(self, key: int, b: Box) -> None:
        xs, ys = self._span(b.x0, b.x1), self._span(b.y0, b.y1)
        if len(xs) * len(ys) > self.MAX_CELLS:
            self.wide.append(key)
            return
        for cx in xs:
            for cy in ys:
                self.cells.setdefault((cx, cy), []).append(key)

    def near(self, b: Box, reach: float) -> set[int]:
        """Every box that could be within reach of b sideways and overlap it up and down (and maybe more)."""
        xs, ys = self._span(b.x0 - reach, b.x1 + reach), self._span(b.y0, b.y1)
        if len(xs) * len(ys) > self.MAX_CELLS:
            return {k for keys in self.cells.values() for k in keys} | set(self.wide)
        got = set(self.wide)
        for cx in xs:
            for cy in ys:
                got.update(self.cells.get((cx, cy), ()))
        return got


def _beside(a: Box, b: Box, size: float) -> bool:
    """b is on the same line as a and right next to it (multi-digit numbers, powers inside a numerator)."""
    overlap = min(a.y1, b.y1) - max(a.y0, b.y0)
    gap = max(b.x0 - a.x1, a.x0 - b.x1)
    return overlap > 0.2 * size and gap <= 0.4 * size


def _span(boxes: dict[int, Box], ids: list[int]) -> Box:
    out = boxes[ids[0]]
    for i in ids[1:]:
        out = out.union(boxes[i])
    return out


# ================================================================ parsing a region into a tree

class RegionParser:
    def __init__(self, pm: PageMath):
        self.pm = pm

    def parse(self, glyph_ids: list[int], line_ids: list[int], roots: list[tuple[int, list[int], int | None]]) -> dict:
        pm = self.pm
        dashes = {i for i in glyph_ids if i in pm.dash_bars}
        glyph_pool = set(glyph_ids) - dashes
        bar_pool = set(line_ids) | {-i - 1 for i in dashes}
        items: list[tuple[Box, dict, float, float]] = []   # (box, node, baseline, size)
        # roots first (their radicands are claimed), then the longest bars
        within = self._roots_in_fractions(glyph_pool, bar_pool, roots)
        for rad, inside, overbar in roots:
            if rad in within:
                continue                        # read with the top or bottom of the fraction it stands in
            inside = [j for j in inside if j in glyph_pool]
            if rad not in glyph_pool or not inside:
                continue
            typed, rule_box = pm.typed_rules.get(rad, ([], None))
            glyph_pool -= set(inside) | {rad} | set(typed)
            used_bars = {overbar} if overbar is not None else set()
            bar_pool -= used_bars
            inner = [k for k in pm._under_root(rad, overbar) if k in bar_pool] if overbar is not None else []
            bar_pool -= set(inner)
            child = self.parse(inside, inner, [])
            index = [j for j in pm.root_index(rad) if j in glyph_pool]
            glyph_pool -= set(index)
            box = _span(pm.box, inside + index + [rad])
            bar_box = list(pm.page.lines[overbar].bbox) if overbar is not None else \
                [round(v, 3) for v in (rule_box.x0, rule_box.y0, rule_box.x1, rule_box.y1)] if rule_box else None
            items.append((box.union(rule_box) if rule_box else box,
                          {"t": "root", "c": child, "i": self.parse(index, [], []) if index else None, "g": [rad] + list(typed), "bar": bar_box,
                           **({"line": overbar} if overbar is not None else {})},
                          *self._line_of(inside, inner)))
        for k in sorted(bar_pool & set(pm.answers)):
            sign = pm.g(pm.answers[k])
            items.append((pm.bar_box(k), blank_line(k), sign.origin[1], sign.size))
            bar_pool.discard(k)
        for bar in sorted(bar_pool, key=lambda k: -pm.bar_box(k).w):
            if bar not in bar_pool:
                continue
            num, nb = pm.stack(bar, "n", glyph_pool, bar_pool)
            den, db = pm.stack(bar, "d", glyph_pool, bar_pool)
            if not num or not den:
                continue
            glyph_pool -= set(num) | set(den)
            bar_pool -= {bar} | set(nb) | set(db)
            bb = pm.bar_box(bar)
            in_num, in_den = ([r for r in roots if r[0] in within and r[0] in side] for side in (num, den))
            node = {"t": "frac", "n": self.parse(num, nb, in_num), "d": self.parse(den, db, in_den),
                    "bar": pm.bar_box(bar).as_list(), **({"line": bar} if bar >= 0 else {"g": [-bar - 1]})}
            box = _span(pm.box, num + den).union(bb)
            size = statistics.median(pm.g(i).size for i in num + den)
            items.append((box, node, bb.cy - 0.3 * size, size))   # baseline of the math axis line
        for i in glyph_pool:
            g = pm.g(i)
            items.append((pm.box[i], {"t": "_glyph", "i": i}, g.origin[1], g.size))
        items.sort(key=lambda it: (it[0].x0, it[0].y0))
        return self.row_of(items)

    def _roots_in_fractions(self, glyph_pool: set[int], bar_pool: set[int], roots) -> set[int]:
        """The root signs that stand in the top or bottom of a fraction, with everything under them: the whole root
        is on one side of a bar that is wider than the root."""
        pm, out = self.pm, set()
        for rad, inside, overbar in roots:
            if overbar is None or rad not in glyph_pool:
                continue
            under = set(pm._under_root(rad, overbar))
            for bar in bar_pool - under - {overbar} - set(pm.answers):
                bb = pm.bar_box(bar)
                if bb.x0 > pm.box[rad].x0 + 0.1 * pm.g(rad).size or bb.x1 < pm.bar_box(overbar).x1 - 0.1 * pm.g(rad).size:
                    continue
                for side, other in ("nd", "dn"):
                    got, bars = pm.stack(bar, side, glyph_pool, bar_pool)
                    if {rad, *inside} <= set(got) and overbar in bars and pm.stack(bar, other, glyph_pool, bar_pool)[0]:
                        out.add(rad)
        return out

    def _line_of(self, inside: list[int], bars: list[int]) -> tuple[float, float]:
        """Baseline and size of what stands under a root. The sign itself may be bigger and hang lower, so it says
        nothing about whether the next mark is raised."""
        pm = self.pm
        size = max(pm.g(i).size for i in inside)
        if bars:
            return pm.bar_box(max(bars, key=lambda k: pm.bar_box(k).w)).cy - 0.3 * size, size
        return statistics.median(pm.g(i).origin[1] for i in inside if pm.g(i).size >= SUP_RATIO * size), size

    def row_of(self, items) -> dict:
        pm = self.pm
        if not items:
            return {"t": "row", "c": []}
        main_size = max(it[3] for it in items)
        base_line = statistics.median(it[2] for it in items if it[3] >= SUP_RATIO * main_size)
        out: list[tuple[Box, dict, float, float]] = []
        k = 0
        while k < len(items):
            box, node, baseline, size = items[k]
            raised = baseline - base_line
            if out and not self._is_sign(out[-1][1]) and not self._sits_low(out[-1], items[k], base_line) and size <= SUP_RATIO * out[-1][3] and SUP_RAISE[0] * out[-1][3] <= raised <= SUP_RAISE[1] * out[-1][3] + 2:
                # consecutive raised small items form the exponent of the previous item
                group = [items[k]]
                k += 1
                while k < len(items) and items[k][3] <= SUP_RATIO * out[-1][3] and items[k][2] - base_line >= SUP_RAISE[0] * out[-1][3]:
                    group.append(items[k])
                    k += 1
                exponent = self.row_of(group)
                pb, pnode, pbase, psize = out.pop()
                base = self.finish(pnode)
                opened = self._matching_open(out) if base == {**base, "t": "op", "v": ")"} else None
                if opened is not None:
                    inside = out[opened:] + [(pb, pnode, pbase, psize)]
                    del out[opened:]
                    pb = _union_boxes(inside)
                    base = row(self.tokens([(b, n) for b, n, _, _ in inside]))
                number = self._number_before(out, pb, pnode)
                if number:                     # the power belongs to the whole number: 12 squared, not 1 and 2 squared
                    inside = out[-number:] + [(pb, pnode, pbase, psize)]
                    del out[-number:]
                    pb = _union_boxes(inside)
                    base = row(self.tokens([(b, n) for b, n, _, _ in inside]))
                out.append((pb.union(_union_boxes(group)), {"t": "sup", "b": base, "e": exponent}, pbase, psize))
                continue
            if out and size <= SUP_RATIO * out[-1][3] and -SUP_RAISE[1] * out[-1][3] <= raised <= -SUB_DROP * out[-1][3]:
                pb, pnode, pbase, psize = out.pop()
                group = [items[k]]
                k += 1
                while k < len(items) and self._same_index(group[-1], items[k]):
                    group.append(items[k])         # x with 12 below it is "x sub twelve", not "x sub one sub two"
                    k += 1
                out.append((pb.union(_union_boxes(group)), {"t": "sub", "b": self.finish(pnode), "s": self.row_of(group)}, pbase, psize))
                continue
            out.append(items[k])
            k += 1
        nodes = self.tokens([(b, n) for b, n, _, _ in out])
        return row(nodes)

    def _same_index(self, a, b) -> bool:
        """b goes on with the lowered part that a belongs to: the same size and level, and right behind it."""
        return abs(a[3] - b[3]) <= 0.05 * a[3] and abs(a[2] - b[2]) <= 0.05 * a[3] and b[0].x0 - a[0].x1 <= 0.4 * a[3]

    def _sits_low(self, before, item, base_line: float) -> bool:
        """The small fraction of "45 1/2" set in one line reaches down to the line the 45 sits on; a power does not.
        A tiny fraction that only just reaches it stays a power, and the checker says can't tell (POWER_HIGH)."""
        low = (item[0].y0 - base_line) / max(before[3], 0.1)
        return item[1]["t"] == "frac" and self._digit(before[1]) and \
            (low <= MIXED_DEEP or low <= MIXED_LOW and item[3] > TINY * before[3])

    def _digit(self, node: dict) -> bool:
        return node["t"] == "num" or node["t"] == "_glyph" and self.pm.g(node["i"]).ch in DIGITS

    def _is_sign(self, node: dict) -> bool:
        """An operator cannot carry a power: the small raised fraction after "=" just starts the next part."""
        return node["t"] == "_glyph" and self.pm.g(node["i"]).ch in OPERATORS and self.pm.g(node["i"]).ch not in CLOSERS

    def _number_before(self, out, box: Box, node: dict) -> int:
        """How many items at the end of out are earlier digits of the same number as this digit."""
        pm = self.pm
        if node["t"] != "_glyph" or pm.g(node["i"]).ch not in DIGITS:
            return 0
        count, edge, i = 0, box.x0, node["i"]
        for b, n, _, _ in reversed(out):
            g = pm.g(n["i"]) if n["t"] == "_glyph" else None
            if g is None or not (g.ch in DIGITS or g.ch in POINT_MARKS) or edge - b.x1 > 0.2 * g.size \
                    or abs(g.origin[1] - pm.g(i).origin[1]) > 0.1 * g.size:
                break
            count, edge = count + 1, b.x0
        while count and pm.g(out[-count][1]["i"]).ch in POINT_MARKS:
            count -= 1
        return count

    def _matching_open(self, out) -> int | None:
        """Index in out of the "(" that matches a ")" about to be popped (out no longer holds the ")")."""
        depth = 1
        for k in range(len(out) - 1, -1, -1):
            node = out[k][1]
            ch = self.pm.g(node["i"]).ch if node["t"] == "_glyph" else None
            if ch == ")":
                depth += 1
            elif ch == "(":
                depth -= 1
                if depth == 0:
                    return k
        return None

    def tokens(self, items: list[tuple[Box, dict]]) -> list[dict]:
        """Merge digit runs into numbers, letter runs into words, and a whole number + fraction into a mixed number."""
        pm = self.pm
        out: list[tuple[Box, dict]] = []
        for at, (box, node) in enumerate(items):
            if node["t"] == "_glyph":
                g = pm.g(node["i"])
                ch = g.ch
                prev = out[-1] if out else None
                close = prev is not None and box.x0 - prev[0].x1 <= 0.3 * g.size
                if close and ch and ch.isalpha() and prev[1]["t"] == "text" and prev[1]["v"].lower() in SMALL_WORDS and box.x0 - prev[0].x1 > 0.17 * g.size:
                    close = False                                      # "of x" is two words
                if close and prev[1]["t"] in ("id", "text") and prev[1]["g"] and pm.unit_of.get(node["i"]) != pm.unit_of.get(prev[1]["g"][-1]):
                    close = False                                      # "mm x": the sign does not join the unit
                if ch is None:
                    out.append((box, leaf("text", "\ufffd", [node["i"]])))
                elif ch in BLANK_MARKS:
                    if ch == "_" and prev is not None and self._typed_line(prev[1]) and box.x0 - prev[0].x1 <= 0.1 * g.size \
                            and _same_line(prev[0], box):
                        out[-1] = (prev[0].union(box), leaf("text", BLANK, prev[1]["g"] + [node["i"]]))
                    else:
                        out.append((box, leaf("text", BLANK, [node["i"]])))
                elif (ch in DIGITS or ch in POINT_MARKS and self._inside_number(items, at)) and close \
                        and prev[1]["t"] == "num" and _same_line(prev[0], box):
                    p = prev[1]
                    out[-1] = (prev[0].union(box), leaf("num", p["v"] + ch, p["g"] + [node["i"]]))
                elif ch in DIGITS:
                    out.append((box, leaf("num", ch, [node["i"]])))
                elif ch.isalpha() and close and prev[1]["t"] in ("id", "text") and prev[1]["v"] != BLANK and _same_line(prev[0], box) \
                        and prev[0].x1 <= box.x0 + 0.05 * g.size:
                    p = prev[1]
                    out[-1] = (prev[0].union(box), leaf("text", p["v"] + ch, p["g"] + [node["i"]]))
                elif ch.isalpha():
                    out.append((box, leaf("text" if node["i"] in pm.unit_of else "id", ch, [node["i"]])))
                elif ch == "=" and prev is not None and prev[1]["t"] == "op" and prev[1]["v"] in TYPED_COMPARE \
                        and box.x0 - prev[0].x1 <= 0.2 * g.size and _same_line(prev[0], box):
                    # ">=" typed as two touching signs is the one sign ≥
                    out[-1] = (prev[0].union(box), leaf("op", TYPED_COMPARE[prev[1]["v"]], prev[1]["g"] + [node["i"]]))
                else:
                    out.append((box, leaf("op", ch, [node["i"]])))
                continue
            node = self.finish(node)
            if node["t"] == "frac" and out and out[-1][1]["t"] == "num":
                pbox, pnode = out[-1]
                bar = Box(*node["bar"])
                size = max(pm.g(i).size for i in pnode["g"])
                if -0.15 * size <= bar.x0 - pbox.x1 <= 0.8 * size and abs(pbox.cy - bar.cy) <= 0.45 * size:
                    out[-1] = (pbox.union(box), {"t": "mixed", "w": pnode, "f": node})
                    continue
            out.append((box, node))
        nodes = _carets(_typed_times(self._rates([part for _, n in out for part in self._apart(n)]), pm.unit_times, pm.page.glyphs))
        return _typed_fractions(_typed_quantities(nodes), pm.page.glyphs)

    def _rates(self, nodes: list[dict]) -> list[dict]:
        """"km/mm" after a number is one unit, said "kilometers per millimeter"."""
        unit, out, k = self.pm.unit_of, [], 0
        while k < len(nodes):
            part = nodes[k:k + 3]
            if len(part) == 3 and part[0]["t"] == part[2]["t"] == "text" and part[1]["t"] == "op" and part[1]["v"] == "/" and \
                    part[1]["g"][0] in unit and out and out[-1]["t"] == "num":
                out.append(leaf("text", f"{part[0]['v']}/{part[2]['v']}", part[0]["g"] + part[1]["g"] + part[2]["g"]))
                k += 3
                continue
            out.append(nodes[k])
            k += 1
        return out

    def _typed_line(self, node: dict) -> bool:
        return node["t"] == "text" and node["v"] == BLANK and bool(node["g"]) and self.pm.g(node["g"][0]).ch == "_"

    def _apart(self, node: dict) -> list[dict]:
        """"xy" is x times y, so its letters are said one by one. Function names, units and words stay whole."""
        if node["t"] != "text" or node["g"] in self.pm.names or node["g"] and node["g"][0] in self.pm.unit_of:
            return [node]
        v = node["v"]
        name = next((f for f in FUNCTION_NAMES if v.lower().startswith(f) and len(f) < len(v) <= len(f) + 2), None)
        if name and len(v) == len(node["g"]):         # "sin x" with a narrow space
            k = len(name)
            return [leaf("text", v[:k], node["g"][:k])] + [leaf("id", c, [i]) for c, i in zip(v[k:], node["g"][k:])]
        # "𝑘𝑚" drawn as math letters and not after a number ("𝑚 − 𝑘𝑚") is k times m, not kilometers
        variables = v.lower() in UNIT_WORDS_SHORT and all(self.pm.g(i).math_letter for i in node["g"])
        if v == BLANK or len(v) > 4 or "\ufffd" in v or v.lower() in WHOLE_WORDS and not variables or \
                len(v) > 2 and any(c in "aeiou" for c in v):
            return [node]
        return [leaf("id", c, [i]) for c, i in zip(v, node["g"])] if len(v) == len(node["g"]) else [node]

    def _inside_number(self, items, at: int) -> bool:
        """The point or comma at items[at] belongs to the number before it: "2.5" and "1,800", but not "(2, 1)"."""
        pm = self.pm
        digits, edge = 0, items[at][0].x1
        for box, node in items[at + 1:]:
            g = pm.g(node["i"]) if node["t"] == "_glyph" else None
            if g is None or g.ch not in DIGITS or box.x0 - edge > 0.2 * g.size or not _same_line(items[at][0], box) \
                    and abs(g.origin[1] - pm.g(items[at][1]["i"]).origin[1]) > 0.1 * g.size:
                break
            digits, edge = digits + 1, box.x1
        return digits == 3 if pm.g(items[at][1]["i"]).ch == "," else digits > 0

    def finish(self, node: dict) -> dict:
        if node["t"] == "_glyph":
            return self.tokens([(self.pm.box[node["i"]], node)])[0]
        return node


SLASHES = {"/", "\u2044"}
TYPED_COMPARE = {"<": "\u2264", ">": "\u2265"}


def _typed_times(nodes: list[dict], sure: set[int], glyphs) -> list[dict]:
    """"4 x 5" typed with the letter x means times: nobody writes a letter between two numbers any other way.
    So does "(4 + 2) x 3" with a space on both sides, unless the same line also has an x that is a letter.
    sure: letters that engine/units.py found between two numbers with units, "6 m x 3 m"."""
    out = list(nodes)
    signs = {k for k in range(1, len(out) - 1) if between_operands(out, k, glyphs)}
    letters = sum(n["t"] == "id" and n["v"] in ("x", "X") for top in out for n in _all_nodes(top))
    for k in range(1, len(out) - 1):
        if out[k]["t"] == "id" and out[k]["v"] in ("x", "X") and (
                out[k - 1]["t"] == out[k + 1]["t"] == "num" or out[k]["g"][0] in sure or k in signs and letters == len(signs)):
            out[k] = leaf("op", "\u00d7", out[k]["g"])
    return out


def _all_nodes(node: dict):
    yield node
    for c in children(node):
        yield from _all_nodes(c)


def between_operands(nodes: list[dict], k: int, glyphs, letters: bool = False) -> bool:
    """nodes[k] is a letter x with a space on both sides, between two things to multiply.
    letters: "6 x n" and "2x x 3" count too; nobody can say for sure what that x is."""
    x, a, b = nodes[k], nodes[k - 1], nodes[k + 1]
    if x["t"] != "id" or x["v"] not in ("x", "X"):
        return False
    ends = a["t"] in ("num", "frac", "mixed", "root") or a["t"] == "sup" or a.get("v") in (")", "]", "%")
    starts = b["t"] in ("num", "frac", "mixed", "root") or b["t"] == "sup" and b["b"]["t"] == "num" or b.get("v") in ("(", "[", "$") or \
        b.get("v") in ("-", "\u2212") and k + 2 < len(nodes) and nodes[k + 2]["t"] == "num" and _space(nodes, k + 1, glyphs) <= 0.1
    ends, starts = ends or letters and a["t"] == "id", starts or letters and (b["t"] == "id" or b["t"] == "sup")
    return ends and starts and _space(nodes, k, glyphs) >= 0.12 and _space(nodes, k - 1, glyphs) >= 0.12


def _space(nodes: list[dict], k: int, glyphs) -> float:
    """The space between nodes[k] and nodes[k + 1], em."""
    left, right = ([vbox(glyphs[i]) for i in glyph_ids(n)] + ([Box(*n["bar"])] if n["t"] == "frac" and n["bar"] else [])
                   for n in (nodes[k], nodes[k + 1]))
    if not left or not right:
        return 0.0
    size = max(glyphs[i].size for n in (nodes[k], nodes[k + 1]) for i in glyph_ids(n))
    return (min(b.x0 for b in right) - max(b.x1 for b in left)) / size if size > 0 else 0.0


def _carets(nodes: list[dict]) -> list[dict]:
    """"x^2" and "10^-3" typed with a caret are powers. Only a plain number or letter (with a minus sign) after the
    caret, and nothing but a sign after that: "x^2y" could mean x to the 2y, so it stays as typed (can't tell)."""
    out, k = [], 0
    while k < len(nodes):
        n = nodes[k]
        if n["t"] == "op" and n["v"] == "^" and out and out[-1]["t"] in ("num", "id"):
            sign = nodes[k + 1] if k + 1 < len(nodes) and nodes[k + 1]["t"] == "op" and \
                nodes[k + 1]["v"] in ("-", "\u2212") else None
            at = k + 1 + (sign is not None)
            e = nodes[at] if at < len(nodes) else None
            after = nodes[at + 1] if at + 1 < len(nodes) else None
            if e is not None and e["t"] in ("num", "id") and (after is None or after["t"] == "op" and
                                                                after["v"] not in "(^[{|"):
                exp = row([sign, e]) if sign else e
                out.append({"t": "sup", "b": out.pop(), "e": exp, "g": list(n["g"])})
                k = at + 1
                continue
        out.append(n)
        k += 1
    return out


def _typed_quantities(nodes: list[dict]) -> list[dict]:
    """"6 meters / 144 mm" is a fraction with a unit on both sides, when "=", "+" or "-" or nothing stands next to it."""
    out, k = [], 0
    edge = {"=", "+", "-", "\u2212"}
    while k < len(nodes):
        run = nodes[k:k + 5]
        if [n["t"] for n in run] == ["num", "text", "op", "num", "text"] and run[2]["v"] in SLASHES and \
                (not out or out[-1]["t"] == "op" and out[-1]["v"] in edge) and \
                (k + 5 == len(nodes) or nodes[k + 5]["t"] == "op" and nodes[k + 5]["v"] in edge):
            out.append({"t": "frac", "n": row(run[:2]), "d": row(run[3:]), "bar": [], "g": list(run[2]["g"])})
            k += 5
            continue
        out.append(nodes[k])
        k += 1
    return out


def _smaller(top: str, bottom: str) -> bool:
    top, bottom = top.replace(",", ""), bottom.replace(",", "")
    return top.isdigit() and bottom.isdigit() and int(top) < int(bottom)


def _typed_fractions(nodes: list[dict], glyphs) -> list[dict]:
    """"3/4" and "88/0.4" typed with a slash are fractions, said "three fourths" and "eighty eight over zero point
    four". Only one number or letter on each side, and only when the marks next to them cannot pull them apart:
    "2x/3", "1/2/3", "x^2/3" and "6 / 3/4" keep the slash as "divided by". After a division sign with room around it, a tight
    slash is a fraction too when the smaller number is on top or a fraction stands before the sign: "6 ÷ 1/2" is six divided by
    one half, "3/4 ÷ 3/2" three fourths divided by three halves. "12 ÷ 6/2" stays open."""
    out, k = [], 0
    while k < len(nodes):
        n = nodes[k]
        if n["t"] == "op" and n["v"] in SLASHES and out and k + 1 < len(nodes) and out[-1]["t"] in ("num", "id") \
                and nodes[k + 1]["t"] in ("num", "id"):
            before = out[-2] if len(out) > 1 else None
            after = nodes[k + 2] if k + 2 < len(nodes) else None
            split = before is not None and before["t"] == "op" and before["v"] == "\u00f7" and _space(nodes, k - 2, glyphs) >= 0.15 and \
                _space(nodes, k - 1, glyphs) <= 0.1 and _space(nodes, k, glyphs) <= 0.1 and \
                (_smaller(out[-1]["v"], nodes[k + 1]["v"]) or len(out) > 2 and out[-3]["t"] in ("frac", "mixed"))
            if (split or before is None or before["t"] == "op" and before["v"] not in SLASHES | set("^\u00f7)]}|%!")) and \
                    (after is None or after["t"] == "op" and after["v"] not in SLASHES | set("^([{|%!")):
                out.append({"t": "frac", "n": out.pop(), "d": nodes[k + 1], "bar": [], "g": list(n["g"])})
                k += 2
                continue
        out.append(n)
        k += 1
    return out


def _same_line(a: Box, b: Box) -> bool:
    overlap = min(a.y1, b.y1) - max(a.y0, b.y0)
    return overlap > 0.4 * min(a.y1 - a.y0, b.y1 - b.y0)


def _union_boxes(items) -> Box:
    out = items[0][0]
    for it in items[1:]:
        out = out.union(it[0])
    return out


# ================================================================ page level

def find_expressions(page: PageContent, pm: PageMath | None = None, extra: list[set[int]] = (),
                     agree: set[int] | None = None, letters=None) -> list[Expression]:
    """extra: regions from the trained finder (engine/finder.py), added to the bar, power and root seeds.
    letters: finds the letters right behind a region ("1/2 bh"), which join it.
    agree: when given, a bar, power or root seed counts only if most of its marks are in this set."""
    pm = pm or PageMath(page)
    quantities = find_quantities(pm)
    for q in quantities:
        add_units(pm, q.words)
        pm.unit_times |= q.times
        if q.name:
            pm.names.append(q.name)
    seeds: list[tuple[set[int], set[int], set[int], str]] = []   # glyphs, lines, root glyphs, kind
    for bar in pm.bars:
        found = pm.fraction_seed(bar)
        if found:
            if pm.unit_of.keys() & set(found[0]):         # "0.4 grams" over "10 grams/hour", proven by its shape
                quantities.append(Quantities(set(found[0]) | _named(pm, bar), [], set(), [], set(found[1])))
                continue
            seeds.append((set(found[0]), set(found[1]), set(), "fraction"))
    for pair in pm.power_seeds():
        if pm.labels.intersection(pair):
            continue
        seeds.append((set(pair), set(), set(), "power"))
    roots = pm.root_seeds()
    for rad, inside, overbar in roots:
        typed = pm.typed_rules.get(rad, ([], None))[0]
        seeds.append(({rad, *inside, *typed, *pm.root_index(rad)}, {overbar} if overbar is not None else set(), {rad}, "root"))

    answers = [(gl, ln, set(), "line") for gl, ln in answer_seeds(pm)]
    if agree is not None:
        seeds = [s for s in seeds if 2 * len(s[0] & agree) >= len(s[0])]
    seeds += answers + [(q.g, q.bars, set(), "line") for q in quantities] + [(set(run), set(), set(), "line") for run in extra]
    if extra:
        seeds += [(run, set(), set(), "line") for run in short_lines(pm)]

    # merge overlapping seeds, then grow sideways and merge again until stable
    groups = _join_lines(pm, _merge(seeds))
    for _ in range(4):
        taken: set[int] = set()
        grown = []
        for gl, ln, rt, kinds in groups:
            ln = ln | {k for k, sign in pm.answers.items() if sign in gl}
            others = set().union(*(o[0] for o in groups if o[0] is not gl)) if len(groups) > 1 else set()
            if kinds == {"line"}:          # the trained finder already drew this region's edges
                grown.append((gl, ln, rt, kinds))
                continue
            grown.append((pm.grow(set(gl), ln, taken | (others - gl)), ln, rt, kinds))
        merged = _join_lines(pm, _merge([(g, l, r, k) for g, l, r, k in grown]))
        if len(merged) == len(groups) and all(a[0] == b[0] for a, b in zip(merged, groups)):
            groups = merged
            break
        groups = merged

    if letters is not None:
        done = set().union(*(g[0] for g in groups)) if groups else set()
        for gl, ln, _rt, kinds in groups:
            if "fraction" in kinds:
                box = _span(pm.box, list(gl))
                more = set(letters(box, max(pm.g(i).size for i in gl))) - done
                gl |= more
                done |= more

    done = set().union(*(g[0] for g in groups)) if groups else set()
    for gl, ln, _rt, _kinds in groups:
        gl |= _money_before(pm, gl, ln) - done

    parser = RegionParser(pm)
    every_box = {**pm.box, **pm.dash_bars}

    def span(gl, ln):
        box = _span(every_box, sorted(gl | {-k - 1 for k in ln if k < 0}))
        for k in ln:
            box = box.union(pm.bar_box(k))
        return box

    expressions = []
    for chain in chain_up(pm, groups, span):
        parts = [(sorted(gl | {-k - 1 for k in ln if k < 0}), sorted(k for k in ln if k >= 0)) for gl, ln, _rt, _k in chain]
        stopped = None
        try:
            trees = [parser.parse(gl, ln, [r for r in roots if r[0] in rt]) for (gl, ln), (_g, _l, rt, _k) in zip(parts, chain)]
        except Exception as err:  # noqa: BLE001 (one odd formula must not lose the whole file; engine/dev/fuzz.py still lists it)
            stopped = stopped_on(err)
            trees = [{"t": "row", "c": [{"t": "text", "v": page.glyphs[i].ch or "\ufffd", "g": [i]} for i in gl if i >= 0]} for gl, _ln in parts]
        box = span(chain[0][0], chain[0][1])
        for gl, ln, _rt, _k in chain[1:]:
            box = box.union(span(gl, ln))
        expressions.append(Expression(page=page.page, glyphs=sorted(i for gl, _ in parts for i in gl),
                                      lines=sorted(k for _, ln in parts for k in ln),
                                      roots=sorted(r for c in chain for r in c[2]), tree=lines_row(trees), bbox=box,
                                      kinds=set().union(*(c[3] for c in chain)), parts=parts, stopped=stopped))
    expressions.sort(key=lambda e: (-round(e.bbox.y1 / 4), e.bbox.x0))
    for n, e in enumerate(expressions, start=1):
        e.id = f"p{page.page}-e{n}"
    return expressions


def _money_before(pm: PageMath, glyph_ids: set[int], line_ids: set[int]) -> set[int]:
    """The dollar sign that touches the first number of a sum: "$2203.50 - $339"."""
    first = min(glyph_ids, key=lambda i: pm.box[i].x0, default=None)
    if first is None or pm.g(first).ch not in DIGITS or any(pm.bar_box(k).x0 < pm.box[first].x0 for k in line_ids) or \
            not any(pm.g(i).ch in OPERATORS for i in glyph_ids):
        return set()
    b, size = pm.box[first], pm.g(first).size
    return {j for j in pm.atoms if pm.g(j).ch == "$" and -0.05 * size <= b.x0 - pm.box[j].x1 <= 0.12 * size and
            abs(pm.g(j).origin[1] - pm.g(first).origin[1]) <= 0.05 * size and abs(pm.g(j).size - size) <= 0.05 * size}


def _named(pm: PageMath, bar: int) -> set[int]:
    """The "Time =" right before a stacked fraction, when that one word is the whole left side."""
    b = pm.bar_box(bar)
    size = pm.size_near(b)
    signs = [i for i in pm.atoms if pm.g(i).ch == "=" and 0 <= b.x0 - pm.box[i].x1 <= size and pm.box[i].y0 <= b.cy <= pm.box[i].y1]
    name = name_before(pm, signs[0]) if len(signs) == 1 else []
    if not name:
        return set(signs)
    pm.names.append(name)
    return {*signs, *name}


def _join_lines(pm: PageMath, groups):
    """A line region with a fraction, power or root inside it, or right beside it, is one expression: y = 9/5 x - 5."""
    measured: dict[int, tuple] = {}      # id of a group -> (the group, its box, its largest mark, the middle to line up)

    def measure(group):
        kept = measured.get(id(group))
        if kept is None or kept[0] is not group:
            gl, ln, rt, _kinds = group
            box = _span(pm.box, list(gl))
            for k in ln:
                box = box.union(pm.bar_box(k))
            axis = pm.bar_box(max(ln, key=lambda k: pm.bar_box(k).w)).cy if ln and not rt else box.cy
            kept = measured[id(group)] = (group, box, max(pm.g(i).size for i in gl), axis)
        return kept
    changed = True
    while changed:
        changed = False
        for a in range(len(groups)):
            if "line" not in groups[a][3]:
                continue
            (ga, la, ra, ka), (_, line, size, _) = groups[a], measure(groups[a])
            for b in range(len(groups)):
                if a == b:
                    continue
                (gb, lb, rb, kb), (_, other, _, axis) = groups[b], measure(groups[b])
                if not (line.y0 - 0.1 * size <= axis <= line.y1 + 0.1 * size and
                        max(other.x0 - line.x1, line.x0 - other.x1) <= 0.6 * size):
                    continue
                if ka == kb == {"line"} and _mark_between(pm, line, other, ga | gb):
                    continue                                  # "r = 12, s = 2": the comma keeps them apart
                if (la | lb) & set(pm.answers) and ends_at_blank(pm, (ga, la), (gb, lb)):
                    continue                                  # "Minimum = ____  Median = ____" are two items
                rest = [g for k, g in enumerate(groups) if k not in (a, b)]
                groups = rest + [(ga | gb, la | lb, ra | rb, ka | kb)]
                changed = True
                break
            if changed:
                break
    return sorted(groups, key=lambda t: min(t[0]))


def _mark_between(pm: PageMath, a: Box, b: Box, own: set[int]) -> bool:
    """A mark that belongs to neither region stands between two regions on the same line."""
    lo, hi = min(a.x1, b.x1), max(a.x0, b.x0)
    y0, y1 = min(a.y0, b.y0), max(a.y1, b.y1)
    return any(i not in own and lo - 0.5 <= pm.box[i].cx <= hi + 0.5 and y0 <= pm.box[i].cy <= y1 for i in pm.atoms)


def _merge(seeds):
    groups: list[tuple[set[int], set[int], set[int], set[str]]] = []
    for gl, ln, rt, kind in seeds:
        kinds = kind if isinstance(kind, set) else {kind}
        gl, ln, rt = set(gl), set(ln), set(rt)
        keep = []
        for g2, l2, r2, k2 in groups:
            if g2 & gl or l2 & ln:
                gl |= g2
                ln |= l2
                rt |= r2
                kinds |= k2
            else:
                keep.append((g2, l2, r2, k2))
        keep.append((gl, ln, rt, kinds))
        groups = keep
    groups.sort(key=lambda t: min(t[0]))
    return groups
