"""Numbers with units or things behind them, inside a sum: "6.0 meters / 144 mm = 4.2 cm/mm", "3 boys + 5 girls = 8". (job 050)

A word is taken into the math only when the line proves it belongs there: it stands right after a number, and it is a
known unit, or a sign follows it, or it already stood like that earlier in the same line. Everything is read from one
printed line, left to right: [name =] number [word [/ word]] sign number [word [/ word]] sign ..."""
from __future__ import annotations

from dataclasses import dataclass, field

KNOWN = set("""cm mm km kg mg ml ft yd mi lb oz hr
    inch inches foot feet yard yards mile miles meter meters metre metres centimeter centimeters centimetre centimetres
    millimeter millimeters millimetre millimetres kilometer kilometers kilometre kilometres
    gram grams kilogram kilograms milligram milligrams ounce ounces pound pounds ton tons
    liter liters litre litres milliliter milliliters cup cups pint pints quart quarts gallon gallons
    second seconds minute minutes hour hours day days week weeks month months year years
    dollar dollars cent cents degree degrees""".split())
LINKS = {"so", "then", "thus", "therefore", "hence"}    # words that may stand before a name: "so Time = 40 hours"
SIGNS = set("=+-\u2212\u00d7\u00f7/<>\u2264\u2265")
SPACED = {"-", "\u2212", "x", "X"}     # signs that need a space on both sides here: "3-4 miles" is a range
WORD_GAP, SPACE, REACH = 0.17, 0.12, 1.2     # inside a word, a space, and the widest gap in one expression, em
STOPS = set(".,;:)?!")


@dataclass
class Tok:
    kind: str              # num, word, sign, open, other
    text: str
    g: list[int]
    x0: float
    x1: float


def rows(pm) -> list[list[int]]:
    """The marks of the page line by line (one baseline, one size), left to right, top line first."""
    out: list[list[int]] = []
    last = None
    for i in sorted((i for i in pm.atoms if i not in pm.labels and pm.g(i).size > 0.5), key=lambda i: (-round(pm.g(i).origin[1], 1), pm.box[i].x0)):
        g = pm.g(i)
        if last is None or abs(last.origin[1] - g.origin[1]) > 0.05 * g.size:
            out.append([])
        out[-1].append(i)
        last = g
    return [sorted(r, key=lambda i: pm.box[i].x0) for r in out]


def tokens(pm, row: list[int]) -> list[Tok]:
    out: list[Tok] = []
    for at, i in enumerate(row):
        ch, b, size = pm.g(i).ch or "\ufffd", pm.box[i], pm.g(i).size
        prev = out[-1] if out else None
        gap = (b.x0 - prev.x1) / size if prev and size > 0 else 9.0        # a letter of size 0 joins nothing
        if ch.isascii() and ch.isdigit():
            if prev and prev.kind == "num" and gap <= WORD_GAP:
                prev.text, prev.x1 = prev.text + ch, b.x1
                prev.g.append(i)
                continue
            kind = "num"
        elif ch in ".," and prev and prev.kind == "num" and gap <= WORD_GAP and at + 1 < len(row) and \
                (pm.g(row[at + 1]).ch or "").isdigit() and pm.box[row[at + 1]].x0 - b.x1 <= WORD_GAP * size:
            prev.text, prev.x1 = prev.text + ch, b.x1
            prev.g.append(i)
            continue
        elif ch.isalpha():
            if prev and prev.kind == "word" and gap <= WORD_GAP:
                prev.text, prev.x1 = prev.text + ch, b.x1
                prev.g.append(i)
                continue
            kind = "word"
        else:
            kind = "sign" if ch in SIGNS else "open" if ch == "(" else "other"
        out.append(Tok(kind, ch, [i], b.x0, b.x1))
    return out


def _gap(pm, a: Tok, b: Tok) -> float:
    size = pm.g(b.g[0]).size
    return (b.x0 - a.x1) / size if size > 0 else 9.0


def _word(t: Tok | None) -> bool:
    return t is not None and t.kind == "word" and len(t.text) >= 2 and t.text.isascii()


def _letter(pm, toks: list[Tok], k: int) -> bool:
    t = toks[k]
    return t.kind == "word" and len(t.text) == 1 and t.text not in "xX" and SPACE <= _gap(pm, toks[k - 1], t) <= REACH / 2


def _sign(pm, toks: list[Tok], k: int) -> bool:
    """Token k joins two parts: a sign, or the letter x with a space on both sides."""
    t = toks[k]
    if t.kind != "sign" and t.text not in ("x", "X") or not 0 < k < len(toks) - 1:
        return False
    before, after = _gap(pm, toks[k - 1], t), _gap(pm, t, toks[k + 1])
    return max(before, after) <= REACH and (t.text not in SPACED or min(before, after) >= SPACE)


@dataclass
class Quantities:
    g: set[int]
    words: list[list[int]]       # glyphs of every unit or thing, said as one word (and the slash of "km/hr")
    times: set[int]              # letters x that mean times
    name: list[int]
    bars: set[int] = field(default_factory=set)


def _quantity(pm, toks: list[Tok], k: int, seen: set[str]) -> tuple[int, list[Tok]]:
    """The number at k and what belongs to it: (next token, the words)."""
    n = len(toks)
    k += 1
    if k < n and _letter(pm, toks, k) and (toks[k].text in seen or k + 1 < n and toks[k + 1].text in ("x", "X") and _sign(pm, toks, k + 1)):
        seen.add(toks[k].text)
        return k + 1, [toks[k]] if toks[k].text == "m" else []      # "6 m x 3 m": meters, and the x between is times
    if k >= n or not _word(toks[k]) or _gap(pm, toks[k - 1], toks[k]) > REACH / 2:
        return k, []
    word, after = toks[k], toks[k + 1] if k + 1 < n else None
    rate = after is not None and after.text == "/" and k + 2 < n and _word(toks[k + 2]) and \
        max(_gap(pm, word, after), _gap(pm, after, toks[k + 2])) <= REACH / 2 and toks[k + 2].text.lower() in KNOWN
    end = k + 3 if rate else k + 1
    known = word.text.lower() in KNOWN or word.text.lower() in seen
    # letters the file marks as math letters ("5𝑛𝑜 − 6" in a Word equation) are variables, never an unknown unit
    variables = all(pm.g(i).math_letter for i in word.g)
    if not known and (variables or not (rate or end < n and _sign(pm, toks, end))):
        return k, []
    seen.add(word.text.lower())
    return end, toks[k:k + 3] if rate else [word]


def quantity_side(pm, ids: list[int]) -> list[list[int]] | None:
    """The words of the top or bottom of a stacked fraction when it is one number with its unit ("10 miles/hr")."""
    toks = tokens(pm, sorted(ids, key=lambda i: pm.box[i].x0))
    base = [pm.g(i).origin[1] for i in ids]
    if max(base) - min(base) > 0.05 * pm.g(ids[0]).size or not toks or toks[0].kind != "num":
        return None
    if len(toks) == 2 and _word(toks[1]):
        return [toks[1].g]
    if len(toks) == 4 and _word(toks[1]) and toks[2].text == "/" and _word(toks[3]) and toks[3].text.lower() in KNOWN:
        return [t.g for t in toks[1:]]
    return None


def add_units(pm, words: list[list[int]]) -> None:
    for word in words:
        at = len(pm.unit_of) + 1
        pm.unit_of.update({i: at for i in word if i not in pm.unit_of})


def find_quantities(pm) -> list[Quantities]:
    out = []
    lines = [tokens(pm, r) for r in rows(pm)]
    for at, toks in enumerate(lines):
        if not any(t.kind == "num" for t in toks) or not any(t.kind == "sign" or t.text in "xX" for t in toks):
            continue
        k = 0
        while k < len(toks):
            got, k = _from(pm, lines, at, k)
            if got:
                out.append(got)
    return out


def _from(pm, lines: list[list[Tok]], at: int, start: int) -> tuple[Quantities | None, int]:
    toks = lines[at]
    t, k = toks[start], start
    name: list[int] = []
    if _word(t) and len(t.text) >= 3 and start + 2 < len(toks) and toks[start + 1].text == "=" and \
            _sign(pm, toks, start + 1) and toks[start + 2].kind == "num" and _names(pm, toks, start):
        name, k = t.g, start + 2
    elif t.kind != "num":
        return None, start + 1
    seen: set[str] = set()
    words: list[Tok] = []
    signs: list[Tok] = [toks[start + 1]] if name else []
    first = k
    k, got = _quantity(pm, toks, k, seen)
    words += got
    while k + 1 < len(toks) and toks[k + 1].kind == "num" and _sign(pm, toks, k):
        signs.append(toks[k])
        k, got = _quantity(pm, toks, k + 1, seen)
        words += got
    if not (words or seen) or not signs or not name and not _starts(pm, lines, at, first) or not _ends(pm, lines, at, k):
        return None, max(k, start + 1)
    used = toks[start:k]
    return Quantities({i for u in used for i in u.g}, [w.g for w in words],
                      {s.g[0] for s in signs if s.text in ("x", "X")}, name), k


def _names(pm, toks: list[Tok], k: int) -> bool:
    """Word k is the whole left side of its "=": nothing, a stop, a bracket or "so" comes before it."""
    if k == 0:
        return True
    p = toks[k - 1]
    return _gap(pm, p, toks[k]) > REACH or p.kind == "open" or p.text in STOPS - {")"} or p.text.lower() in LINKS


def _starts(pm, lines: list[list[Tok]], at: int, k: int) -> bool:
    toks = lines[at]
    if k == 0 or _gap(pm, toks[k - 1], toks[k]) > 2 * REACH:
        above = lines[at - 1] if at else None
        near = above and 0 < pm.g(above[-1].g[0]).origin[1] - pm.g(toks[k].g[0]).origin[1] <= 2 * pm.g(toks[k].g[0]).size
        return not (near and (above[-1].kind in ("sign", "open") or above[-1].text in ("x", "X", "of")))
    p = toks[k - 1]
    return p.kind == "open" or p.text in STOPS - {")"} or _word(p) and p.text.lower() not in ("of", "minus", "plus", "times", "and")


def _ends(pm, lines: list[list[Tok]], at: int, k: int) -> bool:
    toks = lines[at]
    if k == len(toks) or _gap(pm, toks[k - 1], toks[k]) > 2 * REACH:
        below = lines[at + 1] if at + 1 < len(lines) else None
        near = below and 0 < pm.g(toks[k - 1].g[0]).origin[1] - pm.g(below[0].g[0]).origin[1] <= 2 * pm.g(toks[k - 1].g[0]).size
        return not (near and (below[0].kind == "sign" or below[0].text in ("x", "X")))
    return toks[k].text in STOPS or _word(toks[k])
