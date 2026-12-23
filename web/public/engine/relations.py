"""Trained relation model: for each pair of nearby marks, how the second mark sits relative to the first.

Marks are glyphs, fraction bars and radical signs. For an ordered pair (a, b) the model says one of RELATIONS:
  over        b is above a in the same fraction (a in the bottom, b on top; or a is the bar and b is on top)
  under       b is below a in the same fraction (a on top, b in the bottom; or a is the bar and b is in the bottom)
  power       b is in the exponent of something that holds a
  subscript   b is in the subscript of something that holds a
  inside_root a is a radical sign and b is under it
  next_to     a and b sit in the same row (siblings on one line of the expression)
  separate    no direct link (other expression, a word, or an indirect link such as exponent -> later baseline mark)

parse_region() turns the pair predictions into an expression tree: every mark goes to the innermost bar or radical
that claims it, each row is sorted left to right, and a mark joins the exponent (or subscript) of the row mark before
it when the model says "power" (or "subscript"). Digits are merged into numbers by the same token step the rules
engine uses. Only numpy is needed at run time (it runs in Pyodide). Training: engine/dev/train_relations.py.
"""
from __future__ import annotations

import json
import math
import statistics
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .glyphs import PageContent
from .rules import DIGITS, OPERATORS, RADICAL, Box, PageMath, RegionParser, _span
from .tree import children

RELATIONS = ("over", "under", "power", "subscript", "inside_root", "next_to", "separate")
REL = {r: k for k, r in enumerate(RELATIONS)}
TYPES = ("digit", "letter", "operator", "paren", "punct", "other", "bar", "radical")
PAIR_REACH = 3.0          # pairs further apart than this many font sizes are "separate" without asking the model
WEIGHTS = Path(__file__).with_name("model") / "relations.json"


@dataclass(frozen=True)
class Mark:
    kind: str                 # "glyph" | "bar" | "radical"
    ref: int                  # page glyph index (glyph, radical) or page line index (bar)
    box: Box
    size: float
    ch: str | None
    baseline: float | None
    font: str
    word: bool                # a letter that is part of a word

    @property
    def key(self) -> tuple[str, int]:
        return ("l", self.ref) if self.kind == "bar" else ("g", self.ref)


def mark_type(m: Mark) -> str:
    if m.kind in ("bar", "radical"):
        return m.kind
    ch = m.ch or ""
    if ch in DIGITS:
        return "digit"
    if ch.isalpha():
        return "letter"
    if ch in {"(", ")", "[", "]"}:
        return "paren"
    if ch in OPERATORS:
        return "operator"
    if ch in {".", ","}:
        return "punct"
    return "other"


# ------------------------------------------------------------------ marks

def root_overbars(pm: PageMath) -> dict[int, int]:
    """radical glyph -> the bar drawn over its radicand (found by the same rule as the rules engine)."""
    return {rad: bar for rad, _inside, bar in pm.root_seeds() if bar is not None}


def region_marks(pm: PageMath, glyph_ids, line_ids, overbars: dict[int, int] | None = None) -> list[Mark]:
    overbars = root_overbars(pm) if overbars is None else overbars
    skip_lines = set(overbars.values())
    out: list[Mark] = []
    for i in sorted(glyph_ids):
        g = pm.g(i)
        kind = "radical" if g.ch == RADICAL else "glyph"
        box = pm.box[i]
        if kind == "radical" and i in overbars:
            box = box.union(Box(*pm.page.lines[overbars[i]].bbox))   # the sign reaches as far as its overbar
        out.append(Mark(kind, i, box, g.size, g.ch, g.origin[1], g.font, pm.is_word_letter(i)))
    for k in sorted(line_ids):
        if k in skip_lines:
            continue
        bb = Box(*pm.page.lines[k].bbox)
        out.append(Mark("bar", k, bb, pm.size_near(bb), None, None, "", False))
    return out


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return min(a1, b1) - max(a0, b0)


def pair_features(a: Mark, b: Mark, bars: list[Box]) -> list[float]:
    s = max(a.size, b.size, 1.0)
    A, B = a.box, b.box
    aw, ah = max(A.w, 0.01), max(A.y1 - A.y0, 0.01)
    bw, bh = max(B.w, 0.01), max(B.y1 - B.y0, 0.01)
    hov = _overlap(A.x0, A.x1, B.x0, B.x1)
    vov = _overlap(A.y0, A.y1, B.y0, B.y1)
    lo, hi = (A, B) if A.cy < B.cy else (B, A)
    between = 0.0
    for bar in bars:
        if bar == A or bar == B:
            continue
        if lo.y1 - 0.5 <= bar.cy <= hi.y0 + 0.5 and _overlap(bar.x0, bar.x1, A.x0, A.x1) > 0 and \
                _overlap(bar.x0, bar.x1, B.x0, B.x1) > 0:
            between = 1.0
            break
    both_glyph = a.kind != "bar" and b.kind != "bar"
    f = [
        (B.x0 - A.x1) / s, (A.x0 - B.x1) / s, (B.cx - A.cx) / s, (B.cy - A.cy) / s,
        (B.y0 - A.y1) / s, (A.y0 - B.y1) / s,
        aw / s, ah / s, bw / s, bh / s,
        math.log(b.size / a.size) if both_glyph and a.size > 0 and b.size > 0 else 0.0,
        hov / min(aw, bw), hov / bw, hov / aw, vov / min(ah, bh),
        ((b.baseline - a.baseline) / s) if (a.baseline is not None and b.baseline is not None) else 0.0,
        between, float(a.word), float(b.word), float(a.font == b.font and both_glyph),
        float(A.x0 <= B.cx <= A.x1), float(B.x0 <= A.cx <= B.x1),
    ]
    f = [max(-10.0, min(10.0, v)) for v in f]
    ta, tb = mark_type(a), mark_type(b)
    return f + [float(ta == t) for t in TYPES] + [float(tb == t) for t in TYPES]


N_FEATURES = 22 + 2 * len(TYPES)


def near(a: Mark, b: Mark) -> bool:
    s = max(a.size, b.size, 1.0)
    gap = max(b.box.x0 - a.box.x1, a.box.x0 - b.box.x1, b.box.y0 - a.box.y1, a.box.y0 - b.box.y1, 0.0)
    return gap <= PAIR_REACH * s


# ------------------------------------------------------------------ the network (numpy only)

class RelationModel:
    def __init__(self, params: dict):
        self.mean = np.asarray(params["mean"], dtype=float)
        self.std = np.asarray(params["std"], dtype=float)
        self.layers = [(np.asarray(w, dtype=float), np.asarray(b, dtype=float)) for w, b in params["layers"]]
        self.temperature = float(params.get("temperature", 1.0))
        self.expr_calibration = params.get("expr_calibration")      # [w_logit_min, w_log_n, bias]
        self.cant_tell_cut = params.get("cant_tell_cut")
        self.meta = params.get("meta", {})

    @classmethod
    def load(cls, path: Path | str = WEIGHTS) -> "RelationModel":
        return cls(json.loads(Path(path).read_text()))

    def logits(self, x: np.ndarray) -> np.ndarray:
        h = (x - self.mean) / self.std
        for k, (w, b) in enumerate(self.layers):
            h = h @ w + b
            if k < len(self.layers) - 1:
                h = np.maximum(h, 0.0)
        return h

    def probs(self, x: np.ndarray) -> np.ndarray:
        z = self.logits(x) / self.temperature
        z = z - z.max(axis=1, keepdims=True)
        e = np.exp(z)
        return e / e.sum(axis=1, keepdims=True)

    def expression_confidence(self, min_p: float, n_decisions: int) -> float:
        if not self.expr_calibration:
            return min_p
        w1, w2, b = self.expr_calibration
        p = min(max(min_p, 1e-6), 1 - 1e-6)
        z = w1 * math.log(p / (1 - p)) + w2 * math.log(1 + n_decisions) + b
        return 1 / (1 + math.exp(-z))


_MODEL: RelationModel | None = None


def default_model() -> RelationModel:
    global _MODEL
    if _MODEL is None:
        _MODEL = RelationModel.load()
    return _MODEL


# ------------------------------------------------------------------ pair labels from a known tree (training)

def relations_from_tree(tree: dict) -> dict[tuple, str]:
    """{(key_a, key_b): relation} for every linked pair in a tree with glyph ids; unlisted pairs are "separate".
    Keys: ("g", glyph index) or ("l", line index). Root overbars are left out (found by rule, not by the model)."""
    rel: dict[tuple, str] = {}
    rows: list[list[tuple]] = []

    def deep(node: dict) -> list[tuple]:
        out = []
        t = node["t"]
        if t in ("num", "id", "op", "text"):
            out += [("g", i) for i in node.get("g", [])]
        elif t == "frac" and node.get("line") is not None:
            out.append(("l", node["line"]))
        elif t == "root":
            out += [("g", i) for i in node.get("g", [])]
        for c in children(node):
            out += deep(c)
        return out

    def walk(node: dict, row: list[tuple]) -> None:
        t = node["t"]
        if t in ("num", "id", "op", "text"):
            row.extend(("g", i) for i in node.get("g", []))
        elif t in ("row", "mixed"):
            for c in children(node):
                walk(c, row)
        elif t == "frac":
            if node.get("line") is not None:
                bar = ("l", node["line"])
                row.append(bar)
                for m in deep(node["n"]):
                    rel[(bar, m)] = "over"
                for m in deep(node["d"]):
                    rel[(bar, m)] = "under"
            top, bottom = deep(node["n"]), deep(node["d"])
            for a in top:
                for b in bottom:
                    rel[(a, b)] = "under"
                    rel[(b, a)] = "over"
            for part in (node["n"], node["d"]):
                inner: list[tuple] = []
                rows.append(inner)
                walk(part, inner)
        elif t == "root":
            rads = [("g", i) for i in node.get("g", [])]
            row.extend(rads)
            for r in rads:
                for m in deep(node["c"]):
                    rel[(r, m)] = "inside_root"
            for part in [node["c"]] + ([node["i"]] if node.get("i") else []):
                inner = []
                rows.append(inner)
                walk(part, inner)
        elif t in ("sup", "sub"):
            walk(node["b"], row)
            script = node["e"] if t == "sup" else node["s"]
            name = "power" if t == "sup" else "subscript"
            for a in deep(node["b"]):
                for m in deep(script):
                    rel[(a, m)] = name
            inner = []
            rows.append(inner)
            walk(script, inner)

    top_row: list[tuple] = []
    rows.append(top_row)
    walk(tree, top_row)
    for r in rows:
        for a in r:
            for b in r:
                if a != b:
                    rel.setdefault((a, b), "next_to")
    return rel


# ------------------------------------------------------------------ parsing with the model

@dataclass
class ModelReading:
    tree: dict
    min_p: float
    n_decisions: int
    confidence: float
    unused_lines: list[int]


class ModelParser:
    def __init__(self, pm: PageMath, model: RelationModel | None = None):
        self.pm = pm
        self.model = model or default_model()
        self.overbars = root_overbars(pm)
        self.tok = RegionParser(pm)

    def parse(self, glyph_ids, line_ids) -> ModelReading:
        marks = region_marks(self.pm, glyph_ids, line_ids, self.overbars)
        self.marks = marks
        n = len(marks)
        bars = [m.box for m in marks if m.kind == "bar"]
        pairs, feats = [], []
        for a in range(n):
            for b in range(n):
                if a != b and near(marks[a], marks[b]):
                    pairs.append((a, b))
                    feats.append(pair_features(marks[a], marks[b], bars))
        self.P: dict[tuple[int, int], np.ndarray] = {}
        if feats:
            probs = self.model.probs(np.asarray(feats, dtype=float))
            self.P = {p: probs[k] for k, p in enumerate(pairs)}
        self.decisions: list[float] = []
        parent = self._containment()
        kids: dict = {}
        for m in range(n):
            kids.setdefault(parent[m], []).append(m)
        self.kids = kids
        self.used_lines: set[int] = set()
        tree = self._build(kids.get(None, []))
        min_p = min(self.decisions) if self.decisions else 1.0
        conf = self.model.expression_confidence(min_p, len(self.decisions))
        unused = [m.ref for m in marks if m.kind == "bar" and m.ref not in self.used_lines]
        return ModelReading(tree, min_p, len(self.decisions), conf, unused)

    def rel(self, a: int, b: int) -> np.ndarray:
        p = self.P.get((a, b))
        if p is None:
            p = np.zeros(len(RELATIONS))
            p[REL["separate"]] = 1.0
        return p

    def _containment(self) -> list:
        marks = self.marks
        claims: dict[int, list[tuple[int, str, float]]] = {}   # mark -> [(claimer, slot, p)]
        count: dict[int, int] = {}
        for c, mc in enumerate(marks):
            if mc.kind not in ("bar", "radical"):
                continue
            for m in range(len(marks)):
                if m == c:
                    continue
                p = self.rel(c, m)
                r = RELATIONS[int(np.argmax(p))]
                slot = {"over": "n", "under": "d", "inside_root": "r"}.get(r)
                if slot is None or (slot == "r") != (mc.kind == "radical"):
                    continue
                claims.setdefault(m, []).append((c, slot, float(p[REL[r]])))
                count[c] = count.get(c, 0) + 1
        slot_of = {(c, m): slot for m, cl in claims.items() for c, slot, _p in cl}
        parent: list = [None] * len(marks)
        for m, cl in claims.items():
            # consistency: if an outer container holds both c and m but in different slots, m is not inside c
            ok = [t for t in cl if not any(slot_of.get((c2, t[0])) not in (None, s2)
                                           for c2, s2, _ in cl if c2 != t[0])]
            cl = ok or cl
            # innermost: a claimer that no other remaining claimer sits inside of; then fewest claims, narrowest
            held = {t[0] for t in cl}
            cl.sort(key=lambda t: (any(slot_of.get((t[0], c2)) for c2 in held if c2 != t[0]),
                                   count[t[0]], marks[t[0]].box.w))
            c, slot, p = cl[0]
            parent[m] = (c, slot)
            self.decisions.append(p)
        # break cycles (a claims b and b claims a): the mark that claims more stays outside
        for m in range(len(marks)):
            path, cur = [], m
            while parent[cur] is not None:
                if cur in path:           # only marks ON the cycle may be cut loose, not the ones leading into it
                    cycle = path[path.index(cur):]
                    worst = max(cycle, key=lambda x: count.get(x, 0))
                    parent[worst] = None
                    break
                path.append(cur)
                cur = parent[cur][0]
        return parent

    # -------------------------------------------------- building
    def _build(self, members: list[int]) -> dict:
        items = []
        members = list(members)
        k = 0
        while k < len(members):          # a bar with nothing above or below is not a fraction: its marks rejoin
            m = members[k]                # this row instead of being lost
            if self.marks[m].kind == "bar":
                top, bottom = self.kids.get((m, "n"), []), self.kids.get((m, "d"), [])
                if not top or not bottom:
                    members[k:k + 1] = top + bottom
                    continue
            k += 1
        for m in members:
            mk = self.marks[m]
            if mk.kind == "bar":
                top, bottom = self.kids.get((m, "n"), []), self.kids.get((m, "d"), [])
                self.used_lines.add(mk.ref)
                node = {"t": "frac", "n": self._build(top), "d": self._build(bottom),
                        "bar": [round(v, 2) for v in self.pm.page.lines[mk.ref].bbox], "line": mk.ref}
                box = self._span_marks([m] + self._deep(m))
            elif mk.kind == "radical":
                inside = self.kids.get((m, "r"), [])
                if not inside:
                    items.append((mk.box, {"t": "_glyph", "i": mk.ref}, m))
                    continue
                bar = self.overbars.get(mk.ref)
                node = {"t": "root", "c": self._build(inside), "i": None, "g": [mk.ref],
                        "bar": list(self.pm.page.lines[bar].bbox) if bar is not None else None,
                        **({"line": bar} if bar is not None else {})}
                if bar is not None:
                    self.used_lines.add(bar)
                box = self._span_marks([m] + self._deep(m))
            else:
                node = {"t": "_glyph", "i": mk.ref}
                box = mk.box
            items.append((box, node, m))
        items.sort(key=lambda it: (it[0].x0, it[0].y0))
        return self._row(items)

    def _deep(self, m: int) -> list[int]:
        out = []
        for slot in ("n", "d", "r"):
            for k in self.kids.get((m, slot), []):
                out.append(k)
                out.extend(self._deep(k))
        return out

    def _span_marks(self, ms: list[int]) -> Box:
        b = self.marks[ms[0]].box
        for m in ms[1:]:
            b = b.union(self.marks[m].box)
        return b

    def _row(self, items) -> dict:
        """items: (box, node, mark). Scripts join the previous baseline item when the model says power/subscript."""
        entries: list[dict] = []
        for box, node, m in items:
            if entries:
                anchor = entries[-1]
                p = self.rel(anchor["mark"], m)
                choice = max(("power", "subscript", "next_to"), key=lambda r: p[REL[r]])
                self.decisions.append(float(p[REL[choice]]))
                if choice in ("power", "subscript"):
                    anchor["exp" if choice == "power" else "sub"].append((box, node, m))
                    continue
            entries.append({"box": box, "node": node, "mark": m, "exp": [], "sub": []})
        base_items = [(e["box"], e["node"]) for e in entries]
        tokens = self.tok.tokens(base_items)
        # attach scripts to the token holding each anchor
        for e in entries:
            if not e["exp"] and not e["sub"]:
                continue
            k = self._token_of(tokens, e["node"])
            if k is None:
                continue
            base = tokens[k]
            start = k
            if base["t"] == "op" and base["v"] == ")":
                start = self._matching_open(tokens, k)
                base = {"t": "row", "c": tokens[start:k + 1]} if start is not None else base
                start = k if start is None else start
            if e["sub"]:
                base = {"t": "sub", "b": base, "s": self._row(e["sub"])}
            if e["exp"]:
                base = {"t": "sup", "b": base, "e": self._row(e["exp"])}
            tokens[start:k + 1] = [base]
        if len(tokens) == 1:
            return tokens[0]
        return {"t": "row", "c": tokens}

    def _token_of(self, tokens: list[dict], node: dict) -> int | None:
        if node["t"] == "_glyph":
            for k, t in enumerate(tokens):
                if t["t"] in ("num", "id", "op", "text") and node["i"] in t.get("g", []):
                    return k
            return None
        for k, t in enumerate(tokens):
            if t is node or (t["t"] == "mixed" and t["f"] is node):
                return k
        return None

    @staticmethod
    def _matching_open(tokens: list[dict], k: int) -> int | None:
        depth = 0
        for j in range(k, -1, -1):
            t = tokens[j]
            if t["t"] == "op" and t["v"] == ")":
                depth += 1
            elif t["t"] == "op" and t["v"] == "(":
                depth -= 1
                if depth == 0:
                    return j
        return None


def parse_region(page: PageContent, glyph_ids, line_ids, model: RelationModel | None = None,
                 pm: PageMath | None = None) -> ModelReading:
    return ModelParser(pm or PageMath(page), model).parse(glyph_ids, line_ids)


def tree_glyphs_and_lines(tree: dict) -> tuple[list[int], list[int]]:
    gl, ln = [], []

    def walk(node):
        if node["t"] in ("num", "id", "op", "text", "root"):
            gl.extend(node.get("g", []))
        if node.get("line") is not None:
            ln.append(node["line"])
        for c in children(node):
            walk(c)
    walk(tree)
    return gl, ln


def median_size(pm: PageMath, glyph_ids) -> float:
    sizes = [pm.g(i).size for i in glyph_ids]
    return statistics.median(sizes) if sizes else 12.0


__all__ = ["RELATIONS", "RelationModel", "ModelParser", "parse_region", "relations_from_tree", "region_marks",
           "pair_features", "near", "default_model", "Mark", "N_FEATURES"]
