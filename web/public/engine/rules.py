"""Simple position rules: find math on a page and build expression trees.

Seeds: a thin horizontal bar with marks right above and right below (fraction), a small raised mark right after
a number or letter (power), a radical sign (root). Each seed grows sideways over numbers, operators and other
seeds on the same line. The region is then parsed into a tree. This is the "rules only" engine; the trained
model (job 020) replaces the pairwise decisions, not this structure.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from .glyphs import Glyph, Line, PageContent
from .tree import leaf, row

DIGITS = set("0123456789")
OPERATORS = set("+-\u2212\u2013\u00d7\u00f7=<>\u2264\u2265\u2260\u00b7\u22c5*()[]")
RADICAL = "\u221a"
CAP = 0.70             # cap height of digits, in font sizes
GAP_ATTACH = 0.6       # numerator/denominator must start within this many sizes of the bar
GAP_ROW = 0.6          # sideways growth: next mark within this many sizes
SUP_RATIO = 0.85       # a power is at most this size relative to its base
SUP_RAISE = (0.2, 0.75)
ORDINALS = {"st", "nd", "rd", "th"}


@dataclass(frozen=True)
class Box:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def w(self) -> float:
        return self.x1 - self.x0

    def union(self, other: "Box") -> "Box":
        return Box(min(self.x0, other.x0), min(self.y0, other.y0), max(self.x1, other.x1), max(self.y1, other.y1))

    def as_list(self) -> list[float]:
        return [round(self.x0, 2), round(self.y0, 2), round(self.x1, 2), round(self.y1, 2)]


def vbox(g: Glyph) -> Box:
    """Visual box: the real ink box when known, else baseline to cap height across the advance."""
    if g.tight:
        return Box(*g.bbox)
    x, y = g.origin
    return Box(x, y, x + g.advance, y + CAP * g.size)


def is_math_char(ch: str | None) -> bool:
    return ch is not None and (ch in DIGITS or ch in OPERATORS or ch.isalpha() or ch in ".,")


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


class PageMath:
    def __init__(self, page: PageContent):
        self.page = page
        self.glyphs = page.glyphs
        self.atoms = [g.i for g in page.glyphs if g.visible and g.ch is not None and g.ch.strip() or
                      (g.visible and g.ch is None)]
        self.box = {g.i: vbox(g) for g in page.glyphs}
        self.bars = [k for k, ln in enumerate(page.lines) if ln.visible and ln.kind == "hbar"]

    # ------------------------------------------------------------ helpers
    def g(self, i: int) -> Glyph:
        return self.glyphs[i]

    def size_near(self, box: Box) -> float:
        sizes = [self.g(i).size for i in self.atoms
                 if box.x0 - 2 <= self.box[i].cx <= box.x1 + 2 and abs(self.box[i].cy - box.cy) < 30]
        return statistics.median(sizes) if sizes else 12.0

    def is_word_letter(self, i: int) -> bool:
        """A letter with another letter right next to it on the same line: part of a word, not a variable."""
        g = self.g(i)
        if g.ch is None or not g.ch.isalpha():
            return False
        b = self.box[i]
        for j in self.atoms:
            if j == i:
                continue
            o = self.g(j)
            if o.ch is None or not o.ch.isalpha() or abs(o.origin[1] - g.origin[1]) > 0.2 * g.size:
                continue
            ob = self.box[j]
            if -0.05 * g.size <= ob.x0 - b.x1 <= 0.25 * g.size or -0.05 * g.size <= b.x0 - ob.x1 <= 0.25 * g.size:
                return True
        return False

    # ------------------------------------------------------------ fractions
    def stack(self, bar: int, side: str, glyph_pool: set[int], bar_pool: set[int]) -> tuple[list[int], list[int]]:
        """Marks stacked right above (side='n') or below (side='d') a bar, plus anything hanging off nested bars."""
        ln = self.page.lines[bar]
        bb = Box(*ln.bbox)
        size = self.size_near(bb)
        span = (bb.x0 - 0.2 * size, bb.x1 + 0.2 * size)
        got_g: list[int] = []
        got_b: list[int] = []
        anchors = [bb]   # bars whose edges can attach things
        changed = True
        while changed:
            changed = False
            for i in sorted(glyph_pool):
                if i in got_g:
                    continue
                b = self.box[i]
                if not span[0] <= b.cx <= span[1]:
                    continue
                if side == "n" and b.y0 < bb.y1 - 0.15 * size or side == "d" and b.y1 > bb.y0 + 0.15 * size:
                    continue
                attached = any(_gap_to(a, b, side if a is bb else None) <= GAP_ATTACH * size for a in anchors)
                beside = any(_beside(self.box[k], b, size) for k in got_g)
                if attached or beside:
                    got_g.append(i)
                    changed = True
            for k in sorted(bar_pool):
                if k == bar or k in got_b:
                    continue
                kb = Box(*self.page.lines[k].bbox)
                if not (span[0] <= kb.cx <= span[1]) or kb.w > bb.w:
                    continue
                if side == "n" and kb.y0 <= bb.y1 or side == "d" and kb.y1 >= bb.y0:
                    continue
                if any(_gap_to(a, kb, side if a is bb else None) <= GAP_ATTACH * size for a in anchors) or \
                        any(_gap_to(self.box[j], kb, None) <= GAP_ATTACH * size for j in got_g):
                    got_b.append(k)
                    anchors.append(kb)
                    changed = True
        return got_g, got_b

    def fraction_seed(self, bar: int) -> tuple[list[int], list[int]] | None:
        pool = set(self.atoms)
        num, nb = self.stack(bar, "n", pool, set(self.bars))
        den, db = self.stack(bar, "d", pool, set(self.bars))
        if not num or not den:
            return None
        if not all(is_math_char(self.g(i).ch) or self.g(i).ch is None for i in num + den):
            return None
        if sum(1 for i in num + den if self.is_word_letter(i)) > 2:
            return None
        bb = Box(*self.page.lines[bar].bbox)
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
            for j in self.atoms:
                h = self.g(j)
                if j == i or h.ch is None or not (h.ch in DIGITS or h.ch.isalpha() or h.ch in "-\u2212"):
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
        """(radical glyph, radicand glyphs, overbar line index or None)."""
        out = []
        for i in self.atoms:
            if self.g(i).ch != RADICAL:
                continue
            rb = Box(*self.g(i).bbox)
            size = self.g(i).size
            bar = None
            for k in self.bars:
                kb = Box(*self.page.lines[k].bbox)
                if abs(kb.x0 - rb.x1) < 0.4 * size and kb.y0 >= rb.cy and kb.y0 <= rb.y1 + 0.4 * size:
                    bar = k
                    break
            right = Box(*self.page.lines[bar].bbox).x1 if bar is not None else rb.x1 + 1.2 * size
            inside = [j for j in self.atoms if j != i and rb.x1 - 0.1 * size <= self.box[j].cx <= right
                      and self.box[j].y1 <= (rb.y1 + 0.3 * size) and self.box[j].y0 >= rb.y0 - 0.2 * size]
            if inside:
                out.append((i, inside, bar))
        return out

    # ------------------------------------------------------------ growth
    def grow(self, glyph_ids: set[int], line_ids: set[int], taken: set[int]) -> set[int]:
        """Add numbers, operators and lone letters on the same line, left and right."""
        changed = True
        while changed:
            changed = False
            region = _span(self.box, list(glyph_ids))
            for k in line_ids:
                region = region.union(Box(*self.page.lines[k].bbox))
            size = statistics.median(self.g(i).size for i in glyph_ids)
            for j in self.atoms:
                if j in glyph_ids or j in taken:
                    continue
                g = self.g(j)
                if g.ch is None or not (g.ch in DIGITS or g.ch in OPERATORS or g.ch in ".,"
                                        or (g.ch.isalpha() and not self.is_word_letter(j))):
                    continue
                b = self.box[j]
                if not region.y0 - 0.1 * size <= b.cy <= region.y1 + 0.1 * size:
                    continue
                gap = min(abs(b.x0 - region.x1), abs(region.x0 - b.x1))
                if b.x0 >= region.x0 and b.x1 <= region.x1:
                    gap = 0
                if gap > GAP_ROW * size:
                    continue
                if g.ch in ".," and not self._between_digits(j, glyph_ids):
                    continue
                if self._blocked(j, region, glyph_ids, size):
                    continue
                if g.ch not in OPERATORS and gap > 0.3 * size and not self._edge_is_operator(j, glyph_ids, line_ids):
                    continue   # two numbers side by side with only space between them are a list, not one expression
                glyph_ids.add(j)
                changed = True
        return glyph_ids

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
            kb = Box(*self.page.lines[k].bbox)
            gap = b.x0 - kb.x1 if kb.cx < b.cx else kb.x0 - b.x1
            if gap >= -0.5 and gap < best_gap:
                best, best_gap = ("l", k), gap
        return best is not None and best[0] == "g" and self.g(best[1]).ch in OPERATORS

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
        glyph_pool = set(glyph_ids)
        bar_pool = set(line_ids)
        items: list[tuple[Box, dict, float, float]] = []   # (box, node, baseline, size)
        # roots first (their radicands are claimed), then the longest bars
        for rad, inside, overbar in roots:
            inside = [j for j in inside if j in glyph_pool]
            if rad not in glyph_pool or not inside:
                continue
            glyph_pool -= set(inside) | {rad}
            used_bars = {overbar} if overbar is not None else set()
            bar_pool -= used_bars
            child = self.parse(inside, [], [])
            box = _span(pm.box, inside + [rad])
            g = pm.g(rad)
            items.append((box, {"t": "root", "c": child, "i": None, "g": [rad],
                                "bar": list(pm.page.lines[overbar].bbox) if overbar is not None else None,
                                **({"line": overbar} if overbar is not None else {})},
                          g.origin[1], g.size))
        for bar in sorted(bar_pool, key=lambda k: -pm.page.lines[k].bbox[2] + pm.page.lines[k].bbox[0]):
            if bar not in bar_pool:
                continue
            num, nb = pm.stack(bar, "n", glyph_pool, bar_pool)
            den, db = pm.stack(bar, "d", glyph_pool, bar_pool)
            if not num or not den:
                continue
            glyph_pool -= set(num) | set(den)
            bar_pool -= {bar} | set(nb) | set(db)
            bb = Box(*pm.page.lines[bar].bbox)
            node = {"t": "frac", "n": self.parse(num, nb, []), "d": self.parse(den, db, []),
                    "bar": [round(v, 2) for v in pm.page.lines[bar].bbox], "line": bar}
            box = _span(pm.box, num + den).union(bb)
            size = statistics.median(pm.g(i).size for i in num + den)
            items.append((box, node, bb.cy - 0.3 * size, size))   # baseline of the math axis line
        for i in glyph_pool:
            g = pm.g(i)
            items.append((pm.box[i], {"t": "_glyph", "i": i}, g.origin[1], g.size))
        items.sort(key=lambda it: (it[0].x0, it[0].y0))
        return self.row_of(items)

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
            if out and size <= SUP_RATIO * out[-1][3] and SUP_RAISE[0] * out[-1][3] <= raised <= SUP_RAISE[1] * out[-1][3] + 2:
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
                out.append((pb.union(_union_boxes(group)), {"t": "sup", "b": base, "e": exponent}, pbase, psize))
                continue
            if out and size <= SUP_RATIO * out[-1][3] and -SUP_RAISE[1] * out[-1][3] <= raised <= -0.15 * out[-1][3]:
                pb, pnode, pbase, psize = out.pop()
                out.append((pb.union(box), {"t": "sub", "b": self.finish(pnode), "s": self.row_of([items[k]])},
                            pbase, psize))
                k += 1
                continue
            out.append(items[k])
            k += 1
        nodes = self.tokens([(b, n) for b, n, _, _ in out])
        return row(nodes)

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
        for box, node in items:
            if node["t"] == "_glyph":
                g = pm.g(node["i"])
                ch = g.ch
                prev = out[-1] if out else None
                close = prev is not None and box.x0 - prev[0].x1 <= 0.3 * g.size
                if ch is None:
                    out.append((box, leaf("text", "\ufffd", [node["i"]])))
                elif (ch in DIGITS or ch in ".,") and close and prev[1]["t"] == "num" and _same_line(prev[0], box):
                    p = prev[1]
                    out[-1] = (prev[0].union(box), leaf("num", p["v"] + ch, p["g"] + [node["i"]]))
                elif ch in DIGITS:
                    out.append((box, leaf("num", ch, [node["i"]])))
                elif ch.isalpha() and close and prev[1]["t"] in ("id", "text") and _same_line(prev[0], box) \
                        and prev[0].x1 <= box.x0 + 0.05 * g.size:
                    p = prev[1]
                    out[-1] = (prev[0].union(box), leaf("text", p["v"] + ch, p["g"] + [node["i"]]))
                elif ch.isalpha():
                    out.append((box, leaf("id", ch, [node["i"]])))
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
        return [n for _, n in out]

    def finish(self, node: dict) -> dict:
        if node["t"] == "_glyph":
            return self.tokens([(self.pm.box[node["i"]], node)])[0]
        return node


def _same_line(a: Box, b: Box) -> bool:
    overlap = min(a.y1, b.y1) - max(a.y0, b.y0)
    return overlap > 0.4 * min(a.y1 - a.y0, b.y1 - b.y0)


def _union_boxes(items) -> Box:
    out = items[0][0]
    for it in items[1:]:
        out = out.union(it[0])
    return out


# ================================================================ page level

def find_expressions(page: PageContent) -> list[Expression]:
    pm = PageMath(page)
    seeds: list[tuple[set[int], set[int], set[int], str]] = []   # glyphs, lines, root glyphs, kind
    for bar in pm.bars:
        found = pm.fraction_seed(bar)
        if found:
            seeds.append((set(found[0]), set(found[1]), set(), "fraction"))
    for pair in pm.power_seeds():
        seeds.append((set(pair), set(), set(), "power"))
    roots = pm.root_seeds()
    for rad, inside, overbar in roots:
        seeds.append(({rad, *inside}, {overbar} if overbar is not None else set(), {rad}, "root"))

    # merge overlapping seeds, then grow sideways and merge again until stable
    groups = _merge(seeds)
    for _ in range(4):
        taken: set[int] = set()
        grown = []
        for gl, ln, rt, kinds in groups:
            others = set().union(*(o[0] for o in groups if o[0] is not gl)) if len(groups) > 1 else set()
            grown.append((pm.grow(set(gl), ln, taken | (others - gl)), ln, rt, kinds))
        merged = _merge([(g, l, r, k) for g, l, r, k in grown])
        if len(merged) == len(groups) and all(a[0] == b[0] for a, b in zip(merged, groups)):
            groups = merged
            break
        groups = merged

    parser = RegionParser(pm)
    expressions = []
    for gl, ln, rt, kinds in groups:
        glyph_list = sorted(gl)
        region_roots = [r for r in roots if r[0] in rt]
        tree = parser.parse(glyph_list, sorted(ln), region_roots)
        box = _span(pm.box, glyph_list)
        for k in ln:
            box = box.union(Box(*page.lines[k].bbox))
        expressions.append(Expression(page=page.page, glyphs=glyph_list, lines=sorted(ln), roots=sorted(rt),
                                      tree=tree, bbox=box, kinds=set(kinds)))
    expressions.sort(key=lambda e: (-round(e.bbox.y1 / 4), e.bbox.x0))
    for n, e in enumerate(expressions, start=1):
        e.id = f"p{page.page}-e{n}"
    return expressions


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
