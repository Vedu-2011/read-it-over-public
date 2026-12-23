"""Made-up expressions rendered to real PDFs, so the answer for every glyph is known by construction.

Each "document" is one PDF page with 8-14 random expressions (fractions, mixed numbers, powers, subscripts, roots,
equations, nested fractions) set in one of several fonts, sizes and spacing styles, with ordinary words and number
lists around them. The page is then read back by the real glyph reader (engine/glyphs.py), and each expression tree
gets the page's glyph and line ids. Training only (uses pdfminer's font metrics); never imported at run time.

    python -m engine.dev.synth --docs 3 --seed 1 --out /tmp/synth   # writes PDFs + JSON trees to look at
"""
from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass, field
from pathlib import Path

from pdfminer.fontmetrics import FONT_METRICS
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject

from engine.glyphs import read_pages
from engine.tree import leaf

TEXT_FONTS = ["Helvetica", "Times-Roman", "Courier", "Helvetica-Bold", "Times-Bold"]
ITALIC = {"Helvetica": "Helvetica-Oblique", "Times-Roman": "Times-Italic", "Courier": "Courier-Oblique",
          "Helvetica-Bold": "Helvetica-BoldOblique", "Times-Bold": "Times-BoldItalic"}
SYMBOL_CODES = {"\u221a": 214, "\u2212": 45, "\u00d7": 180, "\u00f7": 184}
WORDS = ("Which fraction is equal to Find the value of Write your answer Solve for What is Use the model "
         "to show Choose one Each box has There are points Answer Part A Part B").split()
VARS = "xynabmcpkt"


def _font_obj(writer: PdfWriter, base: str):
    metrics = FONT_METRICS[base][1]
    if base == "Symbol":
        widths = [NumberObject(0)] * 224
        diffs = ArrayObject()
        for ch, code in SYMBOL_CODES.items():
            widths[code - 32] = NumberObject(metrics.get(ch, 549))
        for name, code in (("radical", 214), ("minus", 45), ("multiply", 180), ("divide", 184)):
            diffs += [NumberObject(code), NameObject("/" + name)]
        enc = DictionaryObject({NameObject("/Type"): NameObject("/Encoding"), NameObject("/Differences"): diffs})
    else:
        widths = []
        for code in range(32, 256):
            try:
                ch = bytes([code]).decode("cp1252")
            except UnicodeDecodeError:
                ch = ""
            widths.append(NumberObject(metrics.get(ch, 500)))
        enc = NameObject("/WinAnsiEncoding")
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/" + base), NameObject("/FirstChar"): NumberObject(32),
        NameObject("/LastChar"): NumberObject(255), NameObject("/Widths"): ArrayObject(widths),
        NameObject("/Encoding"): enc})
    return writer._add_object(font)


def width(base: str, ch: str, size: float) -> float:
    return FONT_METRICS[base][1].get(ch, 500) * size / 1000


@dataclass
class Style:
    text: str
    italic_vars: bool
    size: float
    op_gap: float          # em, space around operators
    frac_ratio: float      # numerator/denominator size relative to the line
    frac_gap: float        # em, bar to digits
    bar_thick: float
    bar_pad: float         # em, bar longer than its widest part on each side
    axis: float            # em, bar height above the baseline
    sup_ratio: float
    sup_raise: float
    sub_drop: float
    mixed_gap: float
    bar_as_rect: bool
    symbol_ops: bool       # minus/times/divide from the Symbol font (else from the text font)

    @classmethod
    def random(cls, rng: random.Random) -> "Style":
        return cls(text=rng.choice(TEXT_FONTS), italic_vars=rng.random() < 0.6, size=rng.choice([9, 10, 11, 12, 13, 14, 16]),
                   op_gap=rng.uniform(0.0, 0.35), frac_ratio=rng.choice([1.0, 1.0, 0.85, 0.7]),
                   frac_gap=rng.uniform(0.08, 0.4), bar_thick=rng.uniform(0.35, 1.2), bar_pad=rng.uniform(0.0, 0.25),
                   axis=rng.uniform(0.22, 0.36), sup_ratio=rng.uniform(0.55, 0.8), sup_raise=rng.uniform(0.3, 0.55),
                   sub_drop=rng.uniform(0.12, 0.35), mixed_gap=rng.uniform(0.0, 0.3), bar_as_rect=rng.random() < 0.5,
                   symbol_ops=rng.random() < 0.5)


@dataclass
class Lay:
    w: float
    asc: float
    desc: float
    glyphs: list = field(default_factory=list)   # (ch, font, x, y, size, leaf node)
    bars: list = field(default_factory=list)     # (x0, x1, y, thick, owner node)

    def shifted(self, dx: float, dy: float) -> "Lay":
        return Lay(self.w, self.asc, self.desc,
                   [(c, f, x + dx, y + dy, s, n) for c, f, x, y, s, n in self.glyphs],
                   [(a + dx, b + dx, y + dy, t, n) for a, b, y, t, n in self.bars])


class Renderer:
    def __init__(self, st: Style, rng: random.Random):
        self.st, self.rng = st, rng

    def font_for(self, node: dict, ch: str) -> str:
        st = self.st
        if ch in SYMBOL_CODES and (ch == "\u221a" or st.symbol_ops):
            return "Symbol"
        if node["t"] == "id" and st.italic_vars:
            return ITALIC[st.text]
        return st.text

    def text_char(self, ch: str) -> str:
        if ch in SYMBOL_CODES and not self.st.symbol_ops and ch != "\u221a":
            return {"\u2212": "-", "\u00d7": "\u00d7", "\u00f7": "\u00f7"}[ch]
        return ch

    def lay(self, node: dict, size: float) -> Lay:
        t = node["t"]
        st = self.st
        if t in ("num", "id", "text", "op"):
            out = Lay(0, 0.72 * size, 0.0)
            x = 0.0
            pad = st.op_gap * size if t == "op" and node["v"] not in "()" else 0.0
            x += pad
            for ch in node["v"]:
                f = self.font_for(node, ch)
                c = ch if f == "Symbol" else self.text_char(ch)
                out.glyphs.append((c, f, x, 0.0, size, node))
                x += width(f, c, size)
            out.w = x + pad
            if node["v"] in "()":
                out.desc = 0.2 * size
            return out
        if t == "row":
            return self.hcat([self.lay(c, size) for c in node["c"]], 0.0)
        if t == "mixed":
            return self.hcat([self.lay(node["w"], size), self.lay(node["f"], size)], st.mixed_gap * size)
        if t == "frac":
            fs = size * st.frac_ratio
            top, bot = self.lay(node["n"], fs), self.lay(node["d"], fs)
            pad = st.bar_pad * size
            w = max(top.w, bot.w) + 2 * pad
            axis = st.axis * size
            gap = st.frac_gap * size
            out = Lay(w, axis + gap + top.desc + top.asc, -(axis - gap - bot.asc - st.bar_thick))
            out.glyphs += top.shifted((w - top.w) / 2, axis + st.bar_thick / 2 + gap + top.desc).glyphs
            out.bars += top.shifted((w - top.w) / 2, axis + st.bar_thick / 2 + gap + top.desc).bars
            low = bot.shifted((w - bot.w) / 2, axis - st.bar_thick / 2 - gap - bot.asc)
            out.glyphs += low.glyphs
            out.bars += low.bars
            out.bars.append((0.0, w, axis, st.bar_thick, node))
            out.desc = max(0.0, -(axis - st.bar_thick / 2 - gap - bot.asc - bot.desc))
            return out
        if t in ("sup", "sub"):
            base = self.lay(node["b"], size)
            script_node = node["e"] if t == "sup" else node["s"]
            sc = self.lay(script_node, size * st.sup_ratio)
            dy = (st.sup_raise * size + max(0.0, base.asc - 0.72 * size)) if t == "sup" else -st.sub_drop * size
            x = base.w + self.rng.uniform(-0.03, 0.12) * size
            moved = sc.shifted(x, dy)
            return Lay(x + sc.w, max(base.asc, dy + sc.asc), max(base.desc, -dy + sc.desc),
                       base.glyphs + moved.glyphs, base.bars + moved.bars)
        if t == "root":
            inner = self.lay(node["c"], size)
            rs = max(size, (inner.asc + inner.desc) * 1.05)
            rad_w = width("Symbol", "\u221a", rs)
            y_rad = -inner.desc
            out = Lay(rad_w + inner.w + 0.15 * size, max(inner.asc, y_rad + 0.85 * rs) + 1, inner.desc)
            out.glyphs.append(("\u221a", "Symbol", 0.0, y_rad, rs, node))
            out.glyphs += inner.shifted(rad_w + 0.05 * size, 0).glyphs
            out.bars += inner.shifted(rad_w + 0.05 * size, 0).bars
            top_y = max(y_rad + 0.8 * rs, inner.asc + 0.12 * size)
            out.bars.append((rad_w - 0.02 * size, out.w, top_y, max(0.4, st.bar_thick * 0.8), ("overbar", node)))
            return out
        raise ValueError(t)

    def hcat(self, parts: list[Lay], gap: float) -> Lay:
        out = Lay(0, 0, 0)
        x = 0.0
        for k, p in enumerate(parts):
            if k:
                x += gap
            q = p.shifted(x, 0)
            out.glyphs += q.glyphs
            out.bars += q.bars
            out.asc, out.desc = max(out.asc, p.asc), max(out.desc, p.desc)
            x += p.w
        out.w = x
        return out


# ------------------------------------------------------------------ random trees

def N(v): return leaf("num", v, [])
def I(v): return leaf("id", v, [])
def O(v): return leaf("op", v, [])
def F(n, d): return {"t": "frac", "n": n, "d": d, "bar": []}
def R(*c): return {"t": "row", "c": list(c)}


class Trees:
    def __init__(self, rng: random.Random):
        self.r = rng

    def num(self, small: bool = False) -> dict:
        r = self.r
        if small:
            return N(str(r.choice([r.randint(1, 9)] * 3 + [r.randint(10, 20), r.randint(1, 100)])))
        k = r.random()
        if k < 0.5:
            return N(str(r.randint(0, 9)))
        if k < 0.8:
            return N(str(r.randint(10, 99)))
        if k < 0.9:
            return N(str(r.randint(100, 9999)))
        return N(f"{r.randint(0, 99)}.{r.randint(0, 99)}")

    def atom(self) -> dict:
        return I(self.r.choice(VARS)) if self.r.random() < 0.3 else self.num()

    def op(self) -> dict:
        return O(self.r.choice(["+", "\u2212", "\u00d7", "\u00f7", "+", "\u2212"]))

    def frac(self, depth: int) -> dict:
        r = self.r
        if depth <= 0 or r.random() < 0.65:
            top = self.num(small=True) if r.random() < 0.8 else self.atom()
            bot = self.num(small=True) if r.random() < 0.85 else self.atom()
            return F(top, bot)
        side = lambda: self.term(depth - 1) if r.random() < 0.5 else R(self.atom(), self.op(), self.atom())
        return F(side(), side())

    def term(self, depth: int) -> dict:
        r = self.r
        k = r.random()
        if k < 0.30:
            return self.frac(depth)
        if k < 0.40:
            return {"t": "mixed", "w": N(str(r.randint(1, 20))), "f": F(self.num(True), self.num(True))}
        if k < 0.55:
            base = self.atom() if r.random() < 0.75 else R(O("("), self.atom(), self.op(), self.atom(), O(")"))
            exp = self.num(True) if r.random() < 0.7 else (I(r.choice(VARS)) if r.random() < 0.5
                                                          else R(self.atom(), self.op(), N(str(r.randint(1, 9)))))
            return {"t": "sup", "b": base, "e": exp}
        if k < 0.60:
            return {"t": "sub", "b": I(r.choice(VARS)), "s": N(str(r.randint(0, 9)))}
        if k < 0.68:
            inner = self.atom() if r.random() < 0.6 else R(self.atom(), self.op(), self.atom())
            if depth > 0 and r.random() < 0.15:
                inner = self.frac(0)
            return {"t": "root", "c": inner, "i": None}
        return self.atom()

    def expression(self) -> dict:
        r = self.r
        k = r.random()
        if k < 0.35:
            return self.term(2) if r.random() < 0.5 else self.frac(1)
        parts = [self.term(1)]
        for _ in range(r.choice([1, 1, 2, 3])):
            parts += [self.op(), self.term(1)]
        if r.random() < 0.5:
            parts += [O(r.choice(["=", "=", "<", ">"])), self.atom() if r.random() < 0.7 else self.term(1)]
        return R(*parts)


# ------------------------------------------------------------------ one document

def _esc(s: bytes) -> bytes:
    return s.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def make_document(seed: int) -> tuple[bytes, list[dict]]:
    """One PDF page and its expressions: [{"tree": engine-format tree, "glyph_ids": [...], "line_ids": [...]}]
    with page-level glyph/line ids filled in after reading the page back."""
    rng = random.Random(seed)
    st = Style.random(rng)
    rend, trees = Renderer(st, rng), Trees(rng)
    fonts = {f: f"/F{k}" for k, f in enumerate(sorted({st.text, ITALIC[st.text], "Symbol"}))}
    ops: list[bytes] = []
    exprs = []
    y = 740.0
    while y > 80:
        tree = trees.expression()
        lay = rend.lay(tree, st.size)
        x = 72.0
        line_words = rng.sample(WORDS, rng.randint(0, 4))
        prefix = " ".join(line_words)
        if prefix:
            ops.append(b"BT %s %.2f Tf %.3f %.3f Td (%s) Tj ET" % (
                fonts[st.text].encode(), st.size, x, y, _esc(prefix.encode("cp1252"))))
            x += sum(width(st.text, c, st.size) for c in prefix) + rng.uniform(0.3, 1.0) * st.size
        if x + lay.w > 560:
            x = 72.0
        placed = lay.shifted(x, y)
        exprs.append({"tree": tree, "lay": placed})
        for c, f, gx, gy, s, _node in placed.glyphs:
            code = bytes([SYMBOL_CODES[c]]) if f == "Symbol" else c.encode("cp1252")
            ops.append(b"BT %s %.2f Tf %.3f %.3f Td (%s) Tj ET" % (fonts[f].encode(), s, gx, gy, _esc(code)))
        for x0, x1, by, th, _n in placed.bars:
            if st.bar_as_rect:
                ops.append(b"%.3f %.3f %.3f %.3f re f" % (x0, by - th / 2, x1 - x0, th))
            else:
                ops.append(b"%.3f w %.3f %.3f m %.3f %.3f l S" % (th, x0, by, x1, by))
        tail_x = x + lay.w + rng.uniform(0.4, 1.5) * st.size
        if rng.random() < 0.4 and tail_x < 480:
            tail = rng.choice(["?", "Answer", "3, 4, 5", "points", "and 12"])
            ops.append(b"BT %s %.2f Tf %.3f %.3f Td (%s) Tj ET" % (
                fonts[st.text].encode(), st.size, tail_x, y, _esc(tail.encode("cp1252"))))
        y -= max(lay.asc + lay.desc, st.size) + rng.uniform(1.2, 2.6) * st.size
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    font_dict = DictionaryObject({NameObject(name): _font_obj(writer, base) for base, name in fonts.items()})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): font_dict})
    stream = DecodedStreamObject()
    stream.set_data(b"\n".join(ops))
    page[NameObject("/Contents")] = writer._add_object(stream)
    import io
    buf = io.BytesIO()
    writer.write(buf)
    pdf = buf.getvalue()
    return pdf, _attach_ids(pdf, exprs)


def _attach_ids(pdf: bytes, exprs: list[dict]) -> list[dict]:
    page = read_pages(pdf, [1])[0]
    by_origin = {}
    for g in page.glyphs:
        if g.ch and g.ch.strip():
            by_origin.setdefault((round(g.origin[0], 1), round(g.origin[1], 1)), []).append(g.i)
    lines = [(k, ln) for k, ln in enumerate(page.lines) if ln.kind == "hbar"]
    out = []
    for e in exprs:
        ok = True
        for node in _leaves_and_owners(e["tree"]):
            node["g"] = []
        glyph_ids, line_ids = [], []
        for c, f, gx, gy, s, node in e["lay"].glyphs:
            ids = by_origin.get((round(gx, 1), round(gy, 1)), [])
            if len(ids) != 1:
                ok = False
                break
            node["g"].append(ids[0])
            glyph_ids.append(ids[0])
        for x0, x1, by, th, owner in e["lay"].bars:
            match = [k for k, ln in lines if abs(ln.bbox[0] - x0) < 0.6 and abs(ln.bbox[2] - x1) < 0.6
                     and ln.bbox[1] - 0.6 <= by <= ln.bbox[3] + 0.6]
            if len(match) != 1:
                ok = False
                break
            if isinstance(owner, tuple):           # root overbar
                owner[1]["line"] = match[0]
                owner[1]["bar"] = list(page.lines[match[0]].bbox)
            else:
                owner["line"] = match[0]
                owner["bar"] = [round(v, 2) for v in page.lines[match[0]].bbox]
            line_ids.append(match[0])
        if ok:
            out.append({"tree": e["tree"], "glyph_ids": sorted(glyph_ids), "line_ids": sorted(line_ids)})
    return out


def _leaves_and_owners(node: dict):
    if node["t"] in ("num", "id", "op", "text", "root"):
        yield node
    for key in ("c", "n", "d", "b", "e", "s", "w", "f", "i"):
        v = node.get(key)
        if isinstance(v, dict):
            yield from _leaves_and_owners(v)
        elif isinstance(v, list) and key == "c":
            for c in v:
                yield from _leaves_and_owners(c)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", type=int, default=3)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for k in range(a.docs):
        pdf, exprs = make_document(a.seed * 100003 + k)
        (a.out / f"synth{k}.pdf").write_bytes(pdf)
        (a.out / f"synth{k}.json").write_text(json.dumps([e["tree"] for e in exprs], indent=1))
        print(f"synth{k}.pdf: {len(exprs)} expressions")


if __name__ == "__main__":
    main()
