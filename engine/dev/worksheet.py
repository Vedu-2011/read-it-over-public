"""Made-up worksheet pages for the finder: math set inside ordinary school text, with every mark's answer known.

Each page mixes numbered questions, answer choices, instructions, dates, prices, times, unit facts and page numbers
with one-line equations, fractions, powers and roots. The looks vary in font, size and spacing around operators
(tight like typed text, wide like a formula editor). Training only.
"""
from __future__ import annotations

import io
import random

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from engine.dev.synth import ITALIC, SYMBOL_CODES, I, N, O, R, Renderer, Style, Trees, _esc, _font_obj, width
from engine.glyphs import read_pages

NAMES = "Ana Ben Carla Diego Emma Farah Greg Hana Ivan Jada".split()
THINGS = "apples books cards stickers pencils marbles seats pages tickets shells".split()
UNITS = "inches feet miles cups pints pounds grams liters meters minutes hours".split()


class Worksheet:
    def __init__(self, seed: int):
        self.r = random.Random(f"worksheet-{seed}")
        self.st = Style.random(self.r)
        self.trees, self.rend = Trees(self.r), Renderer(self.st, self.r)
        self.space = self.r.uniform(0.25, 0.42)

    # -------------------------------------------------------- math
    def var(self) -> dict:
        return I(self.r.choice("xynabmcpktwzdhrs"))

    def side(self) -> list[dict]:
        r, k = self.r, self.r.random()
        if k < 0.3:
            return [self.trees.num()]
        if k < 0.45:
            return [self.var()]
        if k < 0.6:
            return [N(str(r.randint(2, 40))), self.var()]
        if k < 0.75:
            return [N(str(r.randint(2, 40))), self.var(), self.trees.op(), self.trees.num()]
        if k < 0.88:
            return [N(str(r.randint(2, 9))), O("("), self.var(), self.trees.op(), self.trees.num(), O(")")]
        return [self.trees.num(), self.trees.op(), self.trees.num()]

    def line_math(self) -> dict:
        r = self.r
        k = r.random()
        if k < 0.3:
            tree = self.trees.expression()
            while tree["t"] in ("num", "id"):      # a lone number or letter is not an expression to mark
                tree = self.trees.expression()
            return tree
        if k < 0.4:
            f, x = r.choice("fghP"), r.choice("xtn")
            return R(I(f), O("("), I(x), O(")"), O("="), *self.side())
        if k < 0.6:
            parts = self.side()
            while len(parts) < 2:
                parts += [self.trees.op(), *self.side()]
            return R(*parts)
        if k < 0.65:
            sign = lambda: [O("\u2212")] if r.random() < 0.4 else []
            return R(O("("), *sign(), N(str(r.randint(0, 12))), O(","), *sign(), N(str(r.randint(0, 12))), O(")"))
        if k < 0.70:
            return R(self.trees.num(), self.trees.op(), self.trees.num(), O("="), O(r.choice(["?", "_"])))
        return R(*self.side(), O(r.choice(["=", "=", "=", "<", ">"])), *self.side())

    # -------------------------------------------------------- lines: str = plain text, dict = math
    def lines(self) -> list[list]:
        r, n = self.r, self.r.randint
        q = n(1, 40)
        name, thing, unit = r.choice(NAMES), r.choice(THINGS), r.choice(UNITS)
        m = self.line_math
        pick = r.random()
        if pick < 0.16:
            marks = r.choice([["A", "B", "C", "D"], ["A.", "B.", "C.", "D."], ["a)", "b)", "c)", "d)"]])
            plain = r.random() < 0.35
            body = lambda: r.choice([f"{n(1, 90)}", f"{n(2, 60)} {unit}", f"{name} has more {thing}"]) if plain else m()
            return [[f"{q}. Which " + r.choice(["expression is equal to", "equation is true?", "answer is correct?"])]
                    ] + [[a, body()] for a in marks]
        if pick < 0.30:
            return [[f"{q}.", r.choice(["What is the value of", "Solve for", "Simplify", "Find", "Look at"]), m(),
                     r.choice(["?", ".", "", "? Show your work."])]]
        if pick < 0.44:
            return [[r.choice(["The equation", "A student wrote", "The function", "The expression"]), m(),
                     r.choice(["is shown.", "models the cost in dollars.", "is true when", "represents the number of"]),
                     ], ]
        if pick < 0.52:
            return [[m()]]
        if pick < 0.60:
            return [[f"{name} has {n(2, 90)} {thing}. {r.choice(NAMES)} has {n(2, 90)} more. How many in all?"]]
        if pick < 0.68:
            return [[f"The store opens at {n(1, 12)}:{n(10, 59)} on {r.choice(['May', 'June', 'March'])} {n(1, 30)}, "
                     f"20{n(10, 30)}."]]
        if pick < 0.75:
            return [[f"Each ticket costs ${n(1, 40)}.{n(10, 99)} for {n(2, 9)}-{n(10, 14)} year olds."]]
        if pick < 0.80:
            return [[f"Grade {n(3, 8)} Mathematics  Page {n(1, 60)}"], [f"{n(1, 80)}"]]
        if pick < 0.87:
            return [[f"The points are at {n(0, 9)}, {n(0, 9)}, and {n(10, 40)} on the number line."]]
        if pick < 0.93:
            return [[f"Part {r.choice('ABCD')} Write your answer in the box. (Use {n(2, 8)} {unit}.)"]]
        return [[f"Question {q} has {n(2, 4)} parts. This question is worth {n(1, 4)} points."]]


def make_worksheet(seed: int) -> tuple[bytes, list[tuple[float, float]]]:
    """One PDF page and the drawing origin of every mark that is math."""
    w = Worksheet(seed)
    st, r = w.st, w.r
    fonts = {f: f"/F{k}" for k, f in enumerate(sorted({st.text, ITALIC[st.text], "Symbol"}))}
    ops, origins = [], []
    y = 750.0

    def text(s: str, x: float) -> float:
        ops.append(b"BT %s %.2f Tf %.3f %.3f Td (%s) Tj ET" % (fonts[st.text].encode(), st.size, x, y,
                                                               _esc(s.encode("cp1252"))))
        return x + sum(width(st.text, c, st.size) for c in s)

    while y > 70:
        for line in w.lines():
            lays = {k: w.rend.lay(p, st.size) for k, p in enumerate(line) if isinstance(p, dict)}
            y -= max([lay.asc for lay in lays.values()] + [st.size]) + r.uniform(0.2, 0.9) * st.size
            low, x = 0.0, 60.0 + r.choice([0, 0, 12, 24])
            for k, part in enumerate(line):
                if isinstance(part, str):
                    if part:
                        x = text(part, x) + (w.space if part[0] not in "?." else 0) * st.size
                    continue
                lay = lays[k]
                if x + lay.w > 590:
                    break
                placed = lay.shifted(x, y)
                for c, f, gx, gy, s, _node in placed.glyphs:
                    code = bytes([SYMBOL_CODES[c]]) if f == "Symbol" else c.encode("cp1252")
                    ops.append(b"BT %s %.2f Tf %.3f %.3f Td (%s) Tj ET" % (fonts[f].encode(), s, gx, gy, _esc(code)))
                    origins.append((gx, gy))
                for x0, x1, by, th, _n in placed.bars:
                    ops.append(b"%.3f %.3f %.3f %.3f re f" % (x0, by - th / 2, x1 - x0, th))
                following = line[k + 1] if k + 1 < len(line) else ""
                x += lay.w + (0.02 if following and following[0] in "?." else w.space) * st.size
                low = max(low, lay.desc)
            y -= low + r.uniform(0.2, 0.7) * st.size
            if y < 60:
                break
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject(
        {NameObject(name): _font_obj(writer, base) for base, name in fonts.items()})})
    stream = DecodedStreamObject()
    stream.set_data(b"\n".join(ops))
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue(), origins


def worksheet_page(seed: int):
    """(PageContent, set of glyph ids that are math)."""
    pdf, origins = make_worksheet(seed)
    page = read_pages(pdf, [1])[0]
    want = {(round(x, 1), round(y, 1)) for x, y in origins}
    return page, {g.i for g in page.glyphs if (round(g.origin[0], 1), round(g.origin[1], 1)) in want}
