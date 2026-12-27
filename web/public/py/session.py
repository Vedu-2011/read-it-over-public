"""One open PDF, read a page at a time. Runs in the browser worker (web/public/engine-worker.js), around the
unchanged engine: each page is parsed once and kept, so reading page 12 does not parse pages 1 to 11 again and
writing the fixed PDF does not parse the file again."""
import io
import re
from dataclasses import replace
from fractions import Fraction

import engine.added
import engine.fix
import engine.glyphs
import engine.reader
from engine.drawings import unread_drawings
from engine.glyphs import PageContent, read_page, read_pages as _fresh_read_pages
from engine.glyphnames import GLYPH_NAMES
from engine.structure import MAX_UP, StructEditor
from pypdf import PdfReader, PdfWriter
from pypdf._codecs.core_font_metrics import CORE_FONT_METRICS
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject, NumberObject
from unread import unread_spots


NOT_SURE = "letters_not_sure"         # nobody can say which letters stand at a spot
_load_font = engine.glyphs.load_font
_STANDARD = {k: k for k in CORE_FONT_METRICS if "," not in k}


def _standard(name: str) -> str | None:
    """Which of the 14 standard fonts a font name stands for ("ArialMT", "Times New Roman,Bold"), as the page library has it."""
    name = "".join(name.lstrip("/").split()).replace(",", "-").replace("_", "-")
    if name in _STANDARD:
        return name
    for family, plain in (("Arial", "Helvetica"), ("Helvetica", "Helvetica"), ("CourierNew", "Courier"), ("Courier", "Courier"),
                          ("TimesNewRoman", "Times"), ("Times", "Times"), ("Symbol", "Symbol")):
        rest = name[len(family):]
        if name.startswith(family) and re.fullmatch(r"(PS)?(MT)?(-?(Bold)?(Italic|Oblique)?(MT)?)?", rest):
            if plain == "Symbol":
                return plain
            bold, slanted = "Bold" in rest, "Italic" in rest or "Oblique" in rest
            style = ("Bold" if bold else "") + (("Italic" if plain == "Times" else "Oblique") if slanted else "")
            return f"{plain}-{style}" if style else ("Times-Roman" if plain == "Times" else plain)
    return None


def _with_widths(font, font_obj, unknown: set):
    """The engine's font, with the letter widths a viewer uses when the file gives none. unknown gets the names it can't help."""
    listed = font_obj.get("/Widths") is not None
    if font.kind == "Type0" and str(font_obj.get("/Encoding", "")) != "/Identity-H":
        unknown.add(font.name)            # its own way to cut the text into letters, or letters printed downwards: the engine follows neither
        return font
    if font.kind in ("Type0", "Type3") or listed and font_obj.get("/FontDescriptor") is not None:
        return font
    name = _standard(str(font_obj.get("/BaseFont", "")))
    if name is None:
        if not listed:
            unknown.add(font.name)
        return font
    rest = 0.6 if name.startswith("Courier") else 0.79 if name == "ZapfDingbats" else 0.0   # most of its signs are about this wide
    if listed:
        return replace(font, default_width=rest) if rest else font
    of = CORE_FONT_METRICS[name].character_widths
    wide = {}
    for code, glyph in font.encoding.items():
        ch = GLYPH_NAMES.get(glyph)
        ch = {"\u00a0": " ", "\u00ad": "-", "\u03bc": "\u00b5"}.get(ch, ch)
        if ch in of:
            wide[code] = of[ch] / 1000
    return replace(font, widths=wide, default_width=rest)


def _read_page(reader, n: int, unknown: set) -> PageContent:
    """The engine's own page reader, with letter widths for the fonts that come without. unknown gets the fonts nobody has them for."""
    def load(resource, font_obj):
        font = _load_font(resource, font_obj)
        try:
            return _with_widths(font, font_obj, unknown)
        except Exception as err:  # noqa: BLE001 (the engine can read by this font, only not say where its letters stand)
            print("No letter widths for", font.name, repr(err))
            unknown.add(font.name)
            return font

    engine.glyphs.load_font = load
    try:
        return read_page(reader, reader.pages[n - 1], n)
    finally:
        engine.glyphs.load_font = _load_font


def _sets_a_font_apart(resources, seen: set, deep: int = 0) -> bool:
    """Does a graphics state here choose a font? The engine does not follow that, so its letters may stand elsewhere."""
    resources = resources.get_object() if resources is not None else None
    if not hasattr(resources, "get") or id(resources) in seen or deep > 8:
        return False
    seen.add(id(resources))
    states, drawn = (resources.get(key) for key in ("/ExtGState", "/XObject"))
    states, drawn = (d.get_object() if d is not None else None for d in (states, drawn))
    if hasattr(states, "values") and any("/Font" in (v.get_object() or {}) for v in states.values()):
        return True
    return hasattr(drawn, "values") and any(
        _sets_a_font_apart(x.get("/Resources"), seen, deep + 1) for x in (v.get_object() for v in drawn.values())
        if hasattr(x, "get") and x.get("/Subtype") == "/Form")


MARK_WIDE, MARK_TALL, MARK_REACH = 4.0, 0.7, 0.45      # a mark drawn over letters is at most this wide, tall and far from them, em


def _on_its_line(g, box) -> bool:
    """Does this box touch the line the letter is on? The line runs the way the text does: up or down a page that is turned."""
    a, b = g.matrix[0], g.matrix[1]
    if not a and not b:
        a = 1.0

    def across(r):      # how far to the side of the line the four corners are
        return [a * y - b * x for x in (r[0], r[2]) for y in (r[1], r[3])]

    mine, its = across(box), across(g.bbox)
    return min(its) < max(mine) and max(its) > min(mine)


def _printed_over(page: PageContent, reading: dict) -> bool:
    """Is a letter that is not in this reading printed partly over it? A small 2 set over the corner of the 3 in 13 is one
    the engine's own check can miss: it stands too high to be inside and too low to be on top."""
    x0, y0, x1, y1 = reading["bbox"]
    used = {g["i"] for g in reading["glyphs"]} | set(page.labels)
    for g in page.marks_near(y0, y1):
        if g.i not in used and g.visible and (not g.ch or g.ch.strip()):
            b, least = engine.check.vbox(g), 0.08 * g.size
            if min(b.x1, x1) - max(b.x0, x0) > least and min(b.y1, y1) - max(b.y0, y0) > least:
                return True
    return False


def _mark_beside(page: PageContent, reading: dict, others: list) -> bool:
    """Is a small mark drawn just above a letter of this reading, or right under a sign like <? The engine asks about a thin
    straight bar there and about anything drawn inside the reading. But an arc, a hat or an arrow that stays above it was
    dropped (arc AB was read as "a b"), and so was a thick bar under a big < ("less than or
    equal to") and a short one under a + ("plus or minus")."""
    x0, y0, x1, y1 = reading["bbox"]
    marks = [ln for ln in page.lines + page.drawn + page.pieces if ln.visible and ln.kind != "vbar"
             and (ln.bbox[3] > y1 or ln.bbox[1] < y0) and ln.bbox[0] < x1 and ln.bbox[2] > x0 and not any(_holds(b, ln.bbox) for b in others)]
    for g in (page.glyphs[g["i"]] for g in reading["glyphs"]) if marks else ():
        if not (g.ch or "").strip():
            continue
        b, size, letter = engine.check.vbox(g), g.size, g.ch.isalnum()
        for left, low, right, high in (ln.bbox for ln in marks if not letter or ln.kind != "hbar"):
            near = low - b.y1 if letter else b.y0 - high
            wide = MARK_WIDE * size if letter else 1.6 * (b.x1 - b.x0)
            if right - left <= wide and high - low <= MARK_TALL * size and -0.3 * size <= near <= MARK_REACH * size \
                    and min(right, b.x1) - max(left, b.x0) >= 0.4 * min(right - left, b.x1 - b.x0):
                return True
    return False


INVERSE = re.compile(r"\b(?:[a-z] to the power of minus one end power (?:close parenthesis )?open parenthesis|[fgh] to the power of minus one\b)")      # said "f inverse of x", not a power
TO_X = ("for", "find", "of", "let", "if", "when", "where", "is", "solve", "and")      # words that stand right before a letter x, not before a times sign


def _x_word(page: PageContent, x) -> bool:
    """Does this x stand for a number in a sentence ("Solve for x.", "x is")? Then it is next to a word, and no part of one."""
    row = sorted((g for g in page.marks_near(x.bbox[1], x.bbox[3]) if g.visible and (g.ch or "").strip()), key=lambda g: g.bbox[0])
    k = next((k for k, g in enumerate(row) if g.i == x.i), None)
    if k is None:
        return False
    before, after = row[k - 1] if k else None, row[k + 1] if k + 1 < len(row) else None
    if before and after and before.ch.isdigit() and after.ch in "=:" and x.bbox[0] - before.bbox[2] > x.size:      # "6x2 = 12     x ="
        return True
    for other, gap in ((before, before and x.bbox[0] - before.bbox[2]), (after, after and after.bbox[0] - x.bbox[2])):
        if other and (other.ch.isdigit() or other.ch == "_" or (other.ch.isalpha() and gap < 0.12 * x.size)):
            return False
    if after and after.ch in "=:":      # "x =" with room for the answer
        return True
    if before and before.ch.isalpha() and after and after.ch.isalpha():      # "length x width" is a times sign
        word = ""
        for g in reversed(row[:k]):
            if not g.ch.isalpha() or (word and last - g.bbox[2] >= 0.12 * x.size):
                break
            word, last = g.ch + word, g.bbox[0]
        return word.lower() in TO_X
    return any(o and o.ch.isalpha() for o in (before, after))


def _false_sum(text: str) -> bool:
    """Is it wrong as a sum when every x is a times sign? 6x2 + 3 = 27 is, so the x is more likely a letter."""
    return _holds_true(text) is False


def _holds_true(text: str) -> bool | None:
    """Is this sum right when every x is a times sign? None when it is no sum of numbers with an answer."""
    text = re.sub(r"(?<=[0-9]),(?=[0-9]{3}(?![0-9]))", "", text.replace("$", ""))
    for sign, plain in (("X", "x"), ("\u2212", "-"), ("\u2013", "-"), ("\u00d7", "x"), ("\u00f7", "/"), ("[", "("), ("]", ")")):
        text = text.replace(sign, plain)
    sides = re.split(r"([=<>])", text)
    if len(sides) < 3 or len(text) > 60 or re.search(r"[0-9]{13}", text) or not all(re.fullmatch(r"[-+x/().0-9]+", side) for side in sides[::2]):
        return None
    try:
        worth = [_value(side) for side in sides[::2]]
    except (ValueError, ZeroDivisionError, IndexError):
        return None
    holds = {"=": lambda a, b: a == b, "<": lambda a, b: a < b, ">": lambda a, b: a > b}
    return all(holds[sign](a, b) for a, sign, b in zip(worth, sides[1::2], worth[1:]))


def _value(sum_: str) -> Fraction:
    """What a sum of numbers, + - x / and brackets comes to. Two things side by side, as in 4(3), are multiplied."""
    bits = re.findall(r"[0-9]+(?:\.[0-9]+)?|[-+x/()]", sum_)
    if "".join(bits) != sum_:
        raise ValueError(sum_)

    def one() -> Fraction:
        bit = bits.pop(0)
        if bit == "-":
            return -one()
        if bit != "(":
            return Fraction(bit)      # a sign with no number after it is a ValueError
        inside = plus()
        if bits.pop(0) != ")":
            raise ValueError(sum_)
        return inside

    def times() -> Fraction:
        worth = one()
        while bits and bits[0] not in "+-)":
            sign = bits.pop(0) if bits[0] in "x/" else "x"
            worth = worth / one() if sign == "/" else worth * one()
        return worth

    def plus() -> Fraction:
        worth = times()
        while bits and bits[0] in "+-":
            worth = worth + times() if bits.pop(0) == "+" else worth - times()
        return worth

    worth = plus()
    if bits:
        raise ValueError(sum_)
    return worth


ALGEBRA = re.compile(r"factor(?:ing|by|each|the|these|completely|out|fully|if|and|every)|simplif|expand(?:each|the|these|and|ing)|(?:poly|mono|bi|tri)nomial"
                     r"|quadratic|variable|algebra|exponent|liketerms|coefficient|function|parabola|derivative|differentiate")


def _about_letters(page: PageContent) -> bool:
    """Does the page say it is about algebra ("Factor each expression.")? Then a flat 4x2 - 9 more likely lost a raised 2."""
    if "about_letters" not in page.__dict__:      # asked for every sum on the page
        page.__dict__["about_letters"] = bool(ALGEBRA.search("".join(g.ch for g in page.glyphs if g.visible and (g.ch or "").isalpha()).lower()))
    return page.__dict__["about_letters"]


def _x_twice(page: PageContent, reading: dict, others: list) -> bool:
    """Is a letter x read as "multiplied by" where it may be a letter that stands for a number? Under "Solve for x", 6x2 = 24 most
    likely lost a raised 2, and "six multiplied by two" would be wrong. Nobody can tell from flat print, so the teacher is asked."""
    if "multiplied by" not in (reading["speech"] or ""):
        return False
    own = sorted((page.glyphs[g["i"]] for g in reading["glyphs"] if (page.glyphs[g["i"]].ch or "").strip()), key=lambda g: g.bbox[0])
    # with spaces, as in "7 x 45 = 21 x x", it is a times sign for sure
    flat = [(a, b) for a, b, c in zip(own, own[1:], own[2:]) if b.ch in ("x", "X") and a.ch.isdigit() and c.ch.isdigit()
            and max(b.bbox[0] - a.bbox[2], c.bbox[0] - b.bbox[2]) < 0.12 * b.size]
    if not flat:
        return False
    if any(a.font != b.font for a, b in flat) or any(re.search(r"(?<!blank )\bx\b(?! blank)", r["speech"] or "", re.I) for r in others):
        return True      # set in a type of its own, as letters in math are, or a letter elsewhere on the page
    if any(g.ch.isalpha() and g.ch not in ("x", "X") for g in own):
        return True      # "y = 3x2": the line is about letters
    if _false_sum("".join(g.ch for g in own)):
        return True
    if not any(g.ch in "=<>" for g in own) and _about_letters(page):      # a true sum like 3x4 = 12 is a sum on any page
        return True
    mine = {g["i"] for r in others for g in r["glyphs"]}
    return any(g.ch in ("x", "X") and g.visible and g.i not in mine and _x_word(page, g) for g in page.glyphs)


RELATIONS = set("=<>\u2260\u2264\u2265\u2248\u2261\u2245\u223c\u221d")


def _parts(node) -> list:
    """This piece of the engine's tree and every piece in it."""
    found, todo = [], [node]
    while todo:
        node = todo.pop()
        if isinstance(node, dict):
            found.append(node)
            todo += node.values()
        elif isinstance(node, list):
            todo += node
    return found


def _two_ways(page: PageContent, reading: dict) -> bool:
    """Shapes that are drawn alike and mean two things, where the engine takes the one that is less likely on a worksheet:
    an underlined step with the next step under it, read as a fraction ("x + 3 = 7 over x = 4");
    8 1/2 with only the 1 raised, read as a power ("eight to the power of one divided by two");
    a times sign typed as an x in 4x10^3 or 5x$3, read as a letter ("four x ten cubed")."""
    for node in _parts(reading.get("tree")):
        if node.get("t") == "frac" and (_underlined(page, node) or any(p.get("t") == "op" and p.get("v") in RELATIONS for p in _parts([node.get("n"), node.get("d")]))):
            return True
        row = [p for p in node.get("c") or () if isinstance(p, dict)] if node.get("t") == "row" else []
        for k, (a, b, c) in enumerate(zip(row, row[1:], row[2:])):
            if a.get("t") == "sup" and a["b"].get("t") == a["e"].get("t") == "num" and b.get("v") in ("/", "\u2044", "\u2215") and c.get("t") == "num":
                if not _holds_true(_typed(reading["tree"])):      # 10^2/5 = 20 is right as a power
                    return True
            if b.get("t") == "id" and b.get("v") in ("x", "X") and _is_number(a, ")]%") and _is_number(c, "([$"):
                if c.get("v") not in ("(", "[") or not any(p.get("t") == "id" for p in _bracket(row[k + 2:])):      # 5x(x + 1) is about a letter, 5x(3 + 4) may not be
                    return True
    own = "".join(g.ch for g in _in_order(page, reading))
    if re.search(r"[0-9][xX][a-wA-W](?![a-zA-Z])", own):      # 5xn = 45 may be five times n; 5xy is about two letters
        return True
    low_dot = re.fullmatch(r"([0-9]{1,3})\.([0-9]{1,3})=([0-9]{1,6})", own)
    if low_dot and int(low_dot[1]) * int(low_dot[2]) == int(low_dot[3]):      # 2.4 = 8, a times dot typed as a point
        return True
    if any(p.get("t") == "id" and p.get("v") in ("x", "X") for p in _parts(reading.get("tree"))):
        # five times minus three, typed 5x-3: with room for its answer, or with the right one
        return bool(re.fullmatch(rf"{SIGN}[0-9]+[xX][-\u2212\u2013][0-9]+=_*", own)) and _is_tight(page, reading) or bool(_holds_true(own))
    return False


def _is_tight(page: PageContent, reading: dict) -> bool:
    """No space on either side of the sign after its x."""
    own = _in_order(page, reading)
    k = next(k for k, g in enumerate(own) if g.ch in "xX")
    return all(b.bbox[0] - a.bbox[2] < 0.12 * a.size for a, b in zip(own[k - 1:k + 2], own[k:k + 3]))


def _underlined(page: PageContent, frac: dict) -> bool:
    """Is its bar more likely a line under one step, with the next step below? A line under words sits right under them, and the
    next line starts well below it. A fraction's bar stands about as far from the top as from the bottom."""
    if not frac.get("bar"):
        return False
    top, low = ([page.glyphs[i] for p in _parts(frac.get(half)) for i in p.get("g") or ()] for half in ("n", "d"))
    if not top or not low:
        return False
    bar, size = (frac["bar"][1] + frac["bar"][3]) / 2, max(g.size for g in top)
    over = min(g.origin[1] for g in top if g.size > 0.8 * size) - bar
    under = bar - max(g.origin[1] + 0.72 * g.size for g in low)
    return over < 0.17 * size and under > 1.6 * max(over, 0.0)


def _bars(readings: list) -> set:
    """Every fraction bar that some reading on the page uses."""
    return {tuple(round(v, 1) for v in p["bar"]) for r in readings for p in _parts(r.get("tree")) if p.get("bar")}


def _other_half(page: PageContent, reading: dict, bars: set) -> bool:
    """Is this only the top or the bottom of a fraction? Then it stands right at a bar of its own width that no reading uses, with something
    on the other side of the bar: "m + 3" for (m + 3)/x."""
    mine = {g["i"] for g in reading["glyphs"]}
    own = [page.glyphs[g["i"]] for g in reading["glyphs"] if (page.glyphs[g["i"]].ch or "").strip()]
    for line in page.lines:
        if not line.visible or line.kind != "hbar" or tuple(round(v, 1) for v in line.bbox) in bars:
            continue
        x0, y0, x1, y1 = line.bbox
        near = [g for g in own if x0 - 1 < (g.bbox[0] + g.bbox[2]) / 2 < x1 + 1 and abs((g.bbox[1] + g.bbox[3]) / 2 - (y0 + y1) / 2) < 1.8 * g.size]
        if not near:
            continue
        size = max(g.size for g in near)
        above = min(g.bbox[1] for g in near) > y0 - 0.35 * size
        if not above and max(g.bbox[3] for g in near) > y1 + 0.35 * size:
            continue
        low, high = (y0 - 1.3 * size, y0) if above else (y1, y1 + 1.3 * size)
        far = [g for g in page.marks_near(low, high) if g.visible and g.bbox[1] < high and g.bbox[3] > low and (g.ch is None or g.ch.strip()) and g.i not in mine
               and x0 - 0.5 * size < (g.bbox[0] + g.bbox[2]) / 2 < x1 + 0.5 * size and ((g.bbox[1] + g.bbox[3]) / 2 < y0) == above]
        sides = [(min(g.bbox[0] for g in half), max(g.bbox[2] for g in half)) for half in (near, far) if half]
        if far and all(abs(a + b - x0 - x1) < 0.8 * size for a, b in sides) and abs(max(b - a for a, b in sides) - (x1 - x0)) < size \
                and not any(o.kind == "vbar" and o.visible and min(abs(o.bbox[0] - x0), abs(o.bbox[0] - x1)) < 2 and o.bbox[1] < y1 + 2 and o.bbox[3] > y0 - 2 for o in page.lines):
            return True      # both halves in the middle of the bar, and no line of a table at its ends
    return False


JOINS = set("+-\u2212\u2013\u00d7\u00f7=<>\u2264\u2265\u2260")


def _ratio_goes_on(own: list, beside: list, way: int) -> bool:
    """2:3 = 8:___ read as "two to three equals eight": a colon right beside it, and then a line to write on, a "?" or an empty box."""
    colon = beside[0] if beside else None
    end = own[-1] if way > 0 else own[0]
    gap = lambda a, b: max(a.bbox[0], b.bbox[0]) - min(a.bbox[2], b.bbox[2])
    if not colon or colon.ch != ":" or not (any(g.ch == ":" for g in own) or any(g.ch == "=" for g in own) and _holds_true(_spaced(own).replace(" ", "")) is not True) or gap(end, colon) > 1.1 * end.size:
        return False
    more = beside[1] if len(beside) > 1 and gap(colon, beside[1]) < 1.5 * end.size else None
    if way < 0 and not any(g.ch == ":" for g in own):
        return bool(more) and (more.ch or "?") in "_?\u25a1"      # ___:8 = 3/4, not "Solve (show steps): 3x = 6"
    return not more.ch.isalnum() if more else any(g.ch in ":=" for g in own)


def _cut_short(page: PageContent, reading: dict) -> bool:
    """Does the same line go on right beside this reading, over a sign that joins two things? "4a - 7 = 2" read as "- 7 = 2"."""
    mine = {g["i"] for g in reading["glyphs"]}
    own = sorted((page.glyphs[i] for i in mine if (page.glyphs[i].ch or "").strip()), key=lambda g: g.bbox[0])
    if not own:
        return False
    first, last = own[0], own[-1]
    row = sorted((g for g in page.marks_near(min(first.bbox[1], last.bbox[1]), max(first.bbox[3], last.bbox[3])) if g.visible and (g.ch or "").strip() and g.i not in mine), key=lambda g: g.bbox[0])
    if first.ch in JOINS:
        left = [g for g in row if g.bbox[2] <= first.bbox[0] + 1 and abs(g.origin[1] - first.origin[1]) < 0.2 * first.size]
        word, at = "", first.bbox[0]
        for g in reversed(left):
            if at - g.bbox[2] > (0.12 if word else 1.1) * first.size:
                break
            word, at = g.ch + word, g.bbox[0]
        if re.fullmatch(r"[0-9.,]*[0-9]|[0-9]*[a-zA-Z]", word):      # a number or a letter, not a word or "4)"
            return True
    else:      # "2) + 4x - 1", the end of (x + 3)(x - 2) + 4x - 1 on a line of its own
        left = [g for g in row if g.bbox[2] <= first.bbox[0] + 1 and abs(g.origin[1] - first.origin[1]) < 0.2 * first.size][-2:]
        if len(left) == 2 and left[1].ch in "+-\u2212\u00d7\u00f7=" and left[0].ch == ")" and first.bbox[0] - left[1].bbox[2] < 0.5 * first.size and left[1].bbox[0] - left[0].bbox[2] < 0.5 * first.size:
            return True
    base = max((g for g in own if g.size > 0.9 * max(o.size for o in own)), key=lambda g: g.bbox[2])
    after = [g for g in row if g.bbox[0] >= last.bbox[2] - 1 and abs(g.origin[1] - base.origin[1]) < 0.2 * base.size]
    if _ratio_goes_on(own, after, 1) or _ratio_goes_on(own, [g for g in row if g.bbox[2] <= first.bbox[0] + 1 and abs(g.origin[1] - first.origin[1]) < 0.2 * first.size][::-1], -1):
        return True
    return len(after) > 1 and after[0].ch in JOINS and after[0].bbox[0] - last.bbox[2] < 1.1 * base.size and (after[1].ch.isalnum() or after[1].ch in "([") \
        and after[1].bbox[0] - after[0].bbox[2] < 1.1 * base.size


def _bracket(row: list) -> list:
    """Everything in the bracket this row starts with."""
    deep, found = 0, []
    for node in row:
        found += _parts(node)
        deep += (node.get("v") in ("(", "[")) - (node.get("v") in (")", "]"))
        if not deep:
            break
    return found


def _typed(node) -> str:
    """This piece of the tree as one line, a power of a number written out: 10^2/5 = 20 gives (10x10)/5=20. "?" where it is no number."""
    kind = node.get("t")
    if kind == "row":
        return "".join(_typed(p) for p in node["c"])
    if kind in ("num", "op"):
        return str(node.get("v"))
    if kind == "frac":
        return f"(({_typed(node['n'])})/({_typed(node['d'])}))"
    if kind == "sup" and node["b"].get("t") == "num" and re.fullmatch("[2-6]", str(node["e"].get("v"))):
        return "(" + "x".join([node["b"]["v"]] * int(node["e"]["v"])) + ")"
    return "?"


def _is_number(node: dict, brackets: str) -> bool:
    """A number, a fraction of numbers or a power of one, or one of these signs."""
    if node.get("t") == "op":
        return node.get("v") in tuple(brackets)
    if node.get("t") == "sup":
        node = node["b"]      # 10^n is a number too
    return node.get("t") in ("num", "sup", "frac") and not any(p.get("t") == "id" for p in _parts(node))


LABEL = re.compile(r"([1-9][0-9]?)(?:(\.)(?=[0-9])|([-\u2212\u2013])(?=.)|([*/])(?=.)|[a-h](?=[0-9])|(?=[a-zA-Z(\[|]))")      # what may be a question's number, stuck to the math


UNIT = re.compile(r"in|ft|yd|mi|mm|cm|dm|km|oz|lbs?|mg|kg|m[lL]|k[lL]|c[lL]|pt|qt|gal|hrs?|mins?|secs?|doz|(?:"
                  r"inch(?:es)?|foot|feet|yard|mile|(?:milli|centi|deci|deka|hecto|kilo)?(?:meter|metre|gram|liter|litre)|ounce|pound|ton|tonne|cup|pint|quart|gallon|"
                  r"second|minute|hour|day|week|month|year|decade|century|centuries|dozen|gross|cent|penny|pennies|nickel|dime|quarter|dollar|pair|score|unit|whole|"
                  r"million|thousand|hundred|billion|tenth|hundredth|thousandth|half|third|fourth|degree|mole|byte|teaspoon|tablespoon|tsp|tbsp|bag|box|boxes|pack|apple|orange)s?")      # 1 yd = 3 ft
STARTS = {".": re.compile(r"([1-9][0-9]?)(?: ?[.)] |[.)][^0-9 ])"), "-": re.compile(r"([1-9][0-9]?) ?[-\u2212\u2013] ?[A-Za-z(]")}      # a question's number that is sure to be one
STARTS[" "] = STARTS["m"] = re.compile(r"([1-9][0-9]?) (?![-\u2212\u2013] |[+\u00d7\u00f7=<>\u2264\u2265\u2260*/.,:)%])")      # 2 5 + 6 = 11, with only room after the number
STARTS["a"] = re.compile(r"([a-h])(?: ?[-\u2212\u2013.):] ?| (?![-+\u2212\u2013\u00d7\u00f7=<>\u2264\u2265\u2260*/]))")      # b \u2013 3x = 9, c y + 6
STARTS["n"] = re.compile(r"([1-9][0-9]?) ?[-\u2212\u2013] ?[^ ]")      # 4 \u2013 \u221a16, 5 \u2013 2 + 3
STARTS["+"] = re.compile(r"([a-h]) ?[+\u00d7\u00f7=<>\u2264\u2265*/]")      # letters of the math: a + 3 = 5


def _stands_before(page: PageContent, own: list, taken: dict) -> bool:
    """Is a question's number, or a word, printed on the same line right before these glyphs? The question to the left of them is neither.
    taken: which reading each glyph is in."""
    first, used = own[0], {g.i for g in own}
    row = sorted((g for g in page.marks_near(first.bbox[1], first.bbox[3]) if g.visible and (g.ch or "").strip() and g.i not in used and abs(g.origin[1] - first.origin[1]) < 0.6 * first.size
                  and first.bbox[0] - 6 * first.size < g.bbox[0] < first.bbox[0]),
                 key=lambda g: -g.bbox[2])
    if not row or taken.get(row[0].i, taken.get(first.i)) != taken.get(first.i):
        return False
    if any(o.visible and o.kind == "vbar" and row[0].bbox[2] - 1 < o.bbox[0] < first.bbox[0] + 1 and o.bbox[1] < first.origin[1] + 0.3 * first.size < o.bbox[3] for o in page.lines):
        return False      # the line of a table between them
    word, at = "", row[0].bbox[2]
    for g in row:
        if at - g.bbox[2] > 0.12 * first.size:
            break
        word, at = g.ch + word, g.bbox[0]
    return first.bbox[0] - row[0].bbox[2] < 1.5 * first.size or bool(re.fullmatch(r"[(\[]?(?:[0-9]{1,3}|[a-zA-Z]|[ivx]{1,4})[.):\]]*|.*[:]", word))


def _starts(page: PageContent, kind: str, taken: dict) -> list:
    """(number, its left side, its line) of every question number on the page that is not stuck to a digit: "1. 3x", "1.Solve", "1) 3x"."""
    found = []
    for g in page.glyphs:
        if not (g.visible and g.ch and g.ch in ("abcdefgh" if kind in "a+" else "123456789")) or _stands_before(page, [g], taken):
            continue
        text, end = "", None
        for o in sorted((o for o in page.marks_near(g.bbox[1], g.bbox[3]) if o.visible and (o.ch or "").strip() and o.bbox[0] >= g.bbox[0] and abs(o.origin[1] - g.origin[1]) < 0.2 * g.size), key=lambda o: o.bbox[0])[:6]:
            text += (" " if end is not None and o.bbox[0] - end > 0.12 * g.size else "") + o.ch
            end = o.bbox[2]
        near = page.glyphs[g.i - 1] if g.i else None
        if kind in "a+" and near and (near.ch or "").isalpha() and abs(near.origin[1] - g.origin[1]) < 1 and abs(near.bbox[2] - g.bbox[0]) < 0.1 * g.size:
            continue      # inside a word
        if match := STARTS[kind].match(text):
            found.append((int(match[1]) if match[1].isdigit() else ord(match[1]), g.bbox[0], g.origin[1]))
    return found


def _lettered(page: PageContent, reading: dict, starts: dict, taken: dict) -> bool:
    """Is its first letter the question's own? Then the letters go on, a, b, c, down the page or along the line, and none of them is added to:
    "b \u2013 3x = 9" under "a \u2013 2x = 4" and over "c \u2013 5x = 10". starts: what _starts found, kept for the next reading."""
    own = _in_order(page, reading)
    if len(own) < 2 or own[0].ch not in "abcdefgh" or own[1].ch not in "-\u2212\u2013" and own[1].bbox[0] - own[0].bbox[2] < 0.18 * own[0].size or own[1].ch in "+=<>\u00d7\u00f7*/":
        return False
    if own[1].ch in "-\u2212\u2013" and re.fullmatch("[0-9./]+=[0-9./]*", "".join(g.ch for g in own[2:])):
        return False      # a \u2013 4 = 5
    first = own[0]
    for kind in "a+":
        if kind not in starts:
            starts[kind] = _starts(page, kind, taken)
    beside = [(k, line, left) for k, left, line in starts["a"] if abs(left - first.bbox[0]) < 0.7 * first.size or abs(line - first.origin[1]) < 0.3 * first.size]
    if any(abs(left - first.bbox[0]) < 0.7 * first.size for _, left, _ in starts["+"]):
        return False
    after = {k - ord(first.ch) for k, line, left in beside if line < first.origin[1] - 1 or left > first.bbox[0] + 1}
    before = {ord(first.ch) - k for k, line, left in beside if line > first.origin[1] + 1 or left < first.bbox[0] - 1}
    return {1, 2} <= after or {1, 2} <= before or 1 in after and 1 in before


NAMED = re.compile(r"(?:station|team|row|level|group|set|question|problem|card|task|box|part|step|number|no|day|exercise|example|ex|round|table|player|partner|column|item|week"
                   r"|lesson|unit|section|stage|clue|door|room|sheet|page|puzzle|riddle|challenge|case|lane|stop|trial|version|form|test|quiz|activity|center|centre|corner|slide|poster|turn|now|up|ringer|try|solution|out|warmup|hw|homework|per|gr|pt|les|vol|sect|quest|asgn|prop|thm|fig|figure|prob|ques|eqn?|ch|chap|chapter|sec|lvl|grp|wk|pg|diagram|triangle|square|rectangle|circle|angle|shape)\.?#?", re.I)
A_NAME = re.compile(r"(?!(?:solve|simplify|evaluate|find|calculate|compute|what|whats|is|are|if|when|where|let|for|of|the|by|to|from|with|and|or|but|then|write|factor|expand|show|check|use|add|"
                    r"subtract|multiply|divide|does|do|did|why|how|since|so|as|true|false|answer|answers|solution|work|given|expression|equals|because|thus|hence|therefore|now|draw|fill|circle|compare|order|"
                    r"estimate|think|explain|complete|rewrite|plug|substitute|reduce|distribute|combine|isolate|note|remember|recall|suppose|assume|see|try|get|only|also|note|total|sum|product|difference|"
                    r"first|next|last|finally|on|in|at|it|we|you|this|that|take|start|begin|convert|round|change|express|determine|prove|verify|notice|between|than|not|yes|plot|locate|shade|label|mark|place|model|represent|regroup|regrouping|rearrange|break|decompose|choose|select|pick|apply|make|build|sketch|identify|describe|justify|"
                    r"again|which|can|could|should|would|will|using|hint|area|perimeter|volume|circumference|cost|solving|simplifying|evaluating|finding|adding|subtracting|multiplying|dividing|factoring|expanding|"
                    r"distributing|rearranging)$)"
                    r"[A-Z\u00c0-\u024f](?:[A-Za-z\u00c0-\u024f-]*[A-Za-z\u00c0-\u024f])", re.I)      # Homework 7, Warm-up 1, but not "Solve 5 \u2013 3x = 2"


def _named(page: PageContent, reading: dict) -> bool:
    """"Station 12 \u2013 3x + 5 = 20", "Group 2 1/2 + 1/4": the number belongs to the word before it."""
    own = _in_order(page, reading)
    count = 0
    while count < len(own) and own[count].ch.isdigit() and (not count or own[count].bbox[0] - own[count - 1].bbox[2] < 0.12 * own[0].size):
        count += 1
    if not 0 < count < len(own) or own[count].bbox[0] - own[count - 1].bbox[2] < 0.15 * own[0].size and own[count].ch not in "-\u2212\u2013.:)" + DOT:
        return False
    if own[count].ch in "+=<>\u2264\u2265\u00d7\u00f7/%" or _holds_true("".join(g.ch for g in own)):
        return False
    for p in _parts(reading.get("tree")):
        if p.get("t") == "mixed" and own[0].i in ((p.get("w") or {}).get("g") or ()):
            bar = next((q["bar"] for q in _parts(p) if q.get("bar")), None)
            if bar and bar[0] - own[count - 1].bbox[2] < 0.2 * own[0].size:
                return False      # Plot 2 1/2, with the fraction close to its whole number
    word = _word_before(page, own, 0.8)
    return bool(NAMED.fullmatch(word) or own[count].ch != "." and word[:1].isupper() and A_NAME.fullmatch(word))


def _word_before(page: PageContent, own: list, reach: float) -> str:
    """The word that ends at most this many ems before these glyphs, on their line."""
    first, used = own[0], {g.i for g in own}
    word, at = "", first.bbox[0]
    for g in sorted((g for g in page.marks_near(first.bbox[1], first.bbox[3]) if g.visible and (g.ch or "").strip() and g.i not in used and g.bbox[2] <= first.bbox[0] + 1
                     and abs(g.origin[1] - first.origin[1]) < 0.2 * first.size), key=lambda g: -g.bbox[2]):
        if at - g.bbox[2] > (0.12 if word else reach) * first.size:
            break
        word, at = g.ch + word, g.bbox[0]
    return word


def _spaced(own: list) -> str:
    """These glyphs as one line, with a space where the print leaves room, every dash a "-" and every dot for times a "\u2022"."""
    text = ""
    for before, g in zip([None, *own], own):
        text += (" " if before and g.bbox[0] - before.bbox[2] > 0.13 * g.size else "") + (g.ch if len(g.ch) == 1 else "?")
    return re.sub(f"[{DOT}]", "\u2022", re.sub("[\u2212\u2013\u2014]", "-", text))


SOLVES = re.compile(r"(?:solve|simplify|evaluate|find|calculate|compute|what|whats|is|are|if|when|where|let|for|of|the|by|to|from|with|and|or|but|then|write|factor|expand|show|use|add|subtract|multiply|"
                    r"divide|does|do|did|why|how|since|so|as|given|expression|equation|expressions|equals|because|thus|hence|therefore|graph|than|that|this|like|inequality|function|value|a|an|in|on|at|get|gives|have|has|"
                    r"plot|locate|shade|label|mark|place|model|represent|regroup|regrouping|rearrange|choose|select|pick|apply|make|identify|describe|justify|again|can|could|should|would|will|using|which|"
                    r"solving|simplifying|evaluating|finding|adding|subtracting|multiplying|dividing|factoring|expanding|distributing|rearranging|area|perimeter|volume|circumference|cost)", re.I)


def _own_label(page: PageContent, reading: dict, taken: dict) -> bool:
    """Does it start with what is likely the question's own name: "7 \u2013 3x = 9", "A \u2013 5x = 30", "1.2 \u2013 \u221a16", "1b (x + 1)", "(9) \u2013 5x"? A
    subtraction that starts like that looks the same, so the teacher is asked, unless the question's number stands before it, or "Solve"."""
    own = _in_order(page, reading)
    if len(own) < 3:
        return False
    text, parts = _spaced(own), _parts(reading.get("tree"))
    numbered = re.search(r"(?:^|\()[0-9]{1,3}[.)]$", _word_before(page, own, 4.0))
    known = re.match(r"1 [xX] [0-9_]|1 [a-zA-Z]{1,3} ?= ?[0-9.,]+ ?[a-zA-Z]{1,3}$|[fgh] \([a-z0-9]\)", text)      # 1 x 5 = 5, 1 m = 100 cm, f (x) = 2x + 1
    if not (numbered and known) and re.match(r"\( ?\)|\[ ?\]|(?:\( ?_+ ?\)|\[ ?_+ ?\]) (?![-+*x/\u00d7\u00f7=<>] )|[1-9][0-9]?\([a-h]\) (?:- )?[0-9a-z(\u221a]|\([0-9]{1,2}\) ?-|\[[0-9]{1,2}\] ?-|\[[0-9]{1,2}(?:\.5)?\] [0-9a-z(\u221a|]|\([1-9][0-9]?[a-h]\) |i -|[1-9][0-9]?(?:st|nd|rd|th) ?-|_+ [0-9a-z(\u221a]", text) or re.match(r"(?:[1-9][0-9]?[a-hA-H]|[a-hA-H]) (?=[0-9(\[|\u221aa-z])(?!(?:and|or)\b)", text) and not re.match("[a-hA-H] [a-z] [a-z]", text) and not (numbered and known) \
            or not (numbered and known) and re.match(r"1 [a-z]\b", text) or re.match(r"[a-hA-H]/ ", text) or re.match(r"[1-9][0-9]?-[1-9a-h] [0-9a-z(\u221a]", text):
        return True      # ( ) for true or false, ____ \u221a16, 1b (x + 1), a x\u00b2 = 25, 1 x + 5: nobody prints a one before x, 1-1 x + 5
    first = next((p for p in (reading.get("tree") or {}).get("c") or () if isinstance(p, dict)), {}) if (reading.get("tree") or {}).get("t") == "row" else {}
    mixed = first.get("t") == "mixed" and _apart_from_its_fraction(own, first, any(p.get("t") == "id" for p in parts)) and re.match("[1-9][0-9]?$", str((first.get("w") or {}).get("v") if isinstance(first.get("w"), dict) else first.get("w")))
    word = _word_before(page, own, 4.0)
    if re.match(r"[1-9][0-9]?/ [0-9a-z(\u221a]", text) and NAMED.fullmatch(word):
        return True      # Station 1/ 3x = 9
    found = re.match(r"([1-9][0-9]?\.[0-9]{1,2}|[1-9][0-9]{0,2}[a-iA-H]?|[A-Za-z]) ?- ?", text)
    if not mixed and (not found or not re.search(" -|- ", found[0])):
        return False
    label = found[1] if found else ""
    rest = text[found.end():] if found else ""
    more = bool(re.search("[a-zA-Z\u221a]", rest)) or any(p.get("t") in ("root", "sup") for p in parts)
    if label.isalpha():
        if not (label.isupper() or label in "abcdefgh" and (re.search("[xyz]", rest) or rest[:1] == "\u221a") or label in "abcdefghv" and not RELATIONS & set(rest) and any(p.get("t") == "frac" for p in parts)):
            return False
    elif not mixed and re.fullmatch("[0-9]+[a-iA-H]", label):
        return re.fullmatch("1[a-i]|[0-9]+[A-H]", label) is not None or re.match("[0-9]+[a-h] -[^ ]", text) is not None or bool(re.search("[xyz\u221a]", rest)) or any(p.get("t") in ("frac", "mixed") for p in parts) \
            or bool(_holds_true(re.sub(" ", "", rest)))      # not 3a \u2013 5b, 3a \u2013 5 = 1
    elif not mixed and not (more or "." in label and (any(p.get("t") in ("frac", "mixed") for p in parts) or re.search("[*x\u00d7\u00f7]", rest) or _false_sum(re.sub(" ", "", text)))):
        return False
    if _holds_true(re.sub(" ", "", re.sub(rf"(?<=[0-9]) ?(?:[gLmhs]|{UNIT.pattern})$", "", text))) or _holds_true(re.sub("[ *\u2022]", "x", _typed(reading["tree"]))):
        return False      # 20 - 3x4 = 8 is right, 10 - 3 = 7 g too
    if label.isalpha() and _no_question(rest):
        return False      # A - 5 = 10
    if label.isdigit() and int(label) >= 60:
        return False      # 180 \u2013 x = 40; a card with such a number has its word (_named)
    if taken.get(own[0].i) is None:
        return False
    before = [g for g in page.marks_near(own[0].bbox[1], own[0].bbox[3]) if g.visible and (g.ch or "").strip() and own[0].bbox[0] - 4.0 * own[0].size < g.bbox[2] <= own[0].bbox[0] + 1
              and abs(g.origin[1] - own[0].origin[1]) < 0.2 * own[0].size]
    near = max(before, key=lambda g: g.bbox[2], default=None)
    if near is not None and near.i in taken:
        return True      # the question beside it, or the one before it on the line
    if word.endswith(";") or NAMED.fullmatch(word.rstrip(".:")) or word.lower() in ("ch.", "p.", "pg.", "pp."):
        return True      # "1 \u2013 3x = 9; 2 \u2013 5x = 30", "Station: 1 \u2013"
    return not word or bool(re.fullmatch("[A-Za-z\u00c0-\u024f'\u2019-]{2,}", word)) and not SOLVES.fullmatch(word)


def _no_question(rest: str) -> bool:
    """What stands after the dash in "8 - 3 =", "11 - 5 = 6" or "A - 5 = 10": one number and an answer that isn't its own. Nobody asks "3 =" or "5 = 6". "1/2 = 2/4" may be asked."""
    return bool(re.fullmatch(r"[0-9][0-9.,]*(?: ?/ ?[0-9]+)? ?[=<>] ?(?:[0-9][0-9.,]*(?: ?/ ?[0-9]+)?|_*)", rest)) and not _holds_true(rest.replace(" ", ""))


def _apart_from_its_fraction(own: list, mixed: dict, more: bool) -> bool:
    """Is there a word's room between the whole number and its fraction? In "7 1/2" as one number there is less. more: a letter comes after it, as in "7 1/2 x"."""
    whole = [g.bbox[2] for g in own if g.i in (mixed["w"].get("g") or ())]
    rest = [g.bbox[0] for p in _parts(mixed.get("f")) for g in own if g.i in (p.get("g") or ())] + [p["bar"][0] for p in _parts(mixed.get("f")) if p.get("bar")]
    return bool(whole and rest) and min(rest) - max(whole) > (0.15 if more else 0.2) * own[0].size


NOTE = re.compile(r"(?<=[0-9a-zA-Z)\]=_%\u00b0]) (?:\((?:[-+x*/\u00d7\u00f7\u2022]? ?[0-9_][0-9_./]*(?:-[0-9]+)?(?:[a-zA-Z]|%| ?min)?|\*+|[ivx]{2,4}|/[0-9]+)\)|\[[-+x*/\u00d7\u00f7\u2022]? ?[0-9_][0-9_./]*\]|\{[-+x*/\u00d7\u00f7\u2022]? ?[0-9_][0-9_./]*\})$")


BESIDE = re.compile(r"(?<=[0-9a-zA-Z)\]_]) ?(?:\[ ?_* ?/ ?[0-9]+ ?\]|\[ ?_* ?\]|\( ?\))$"      # 5 + 6 = 11 [ /2], 5 + 6 ( )
                    r"|=.*(?:[0-9)]|(?<![fgh])[a-z]) \([a-z]{1,2}\)$|=.*[0-9)] (?:EC|HW|CW|OK|ii|iii)$"      # y = mx + b (c), 5 + 6 = 11 (ok)
                    r"|(?:[0-9]|=.*[a-z)]) [(\[{][^(){}\[\]]*,[^(){}\[\]]*[)\]}]$"      # m = 4 (-2, 3), x + 3 = 8 {3, 4, 5}
                    r"|[0-9][^=]* = [^=]*[0-9a-z)_] [-+\u00d7\u00f7][0-9]*\.?[0-9]+$"      # 3x = 15 \u00f73
                    r"|= ?_+ [0-9]|=.*[0-9_)|] \|[^|]+\| ?="      # 5 + 6 = ___ 2. 7 + 8 =, |-8| = 8 |5| = 5
                    r"|\) -[0-9]*[a-z] [-+] |\) [x\u00d7*] [0-9]+ \([^()]*\) [x\u00d7*] ")      # -(x - 3) -x + 3, (3 + 4) x 2 (3 + 2) x 4


def _beside_the_math(page: PageContent, reading: dict) -> bool:
    """Is something printed right beside it that belongs to no sign: the answer in "3x + 2x 5x" and "2(3 + 4) 14", the note in "3x = 15 (-5)", the score
    in "= 20 (1/2)", the tag in "y = mx + b (2.4)", the next problem in "\u221a16 \u221a25"? Nobody prints a number after a letter to multiply them."""
    own = _in_order(page, reading)
    text = _spaced(own)
    note = NOTE.search(text)
    if note and RELATIONS & set(text[:note.start()]) and ("/" in note[0] or not _holds_true(text.replace(" ", ""))) or BESIDE.search(text):
        return True
    if re.search(r"\) [-+\u00d7][1-9][0-9]*$", text) and re.search(r"[0-9a-zA-Z)] [-+\u00d7\u00f7*\u2022] [0-9a-zA-Z(]", text) or re.search(r"(?:\)|=.*[0-9a-z)]) [a-z] ?=", text) or re.search(r"\([^()]*,[^()]*\) \([^()]*,[^()]*\)", text) or re.search(r"=.*[0-9a-z)] [fgh]\([0-9a-z]\)$", text) and re.match(r"[fgh]\(", text):
        return True      # -3 + (-4) -7, (x + 1)(x - 2) x = 2, (2, 3) (4, 5)
    if re.search(r"[0-9a-zA-Z)] \([a-z] ?= ?[^()]*\)$|[\[(][-+0-9. ]*(?:pts?|points?|marks?)[\])]|=.* \([A-Z][0-9]\)$|[0-9)] \([0-9]+(?:\.[0-9]|/[0-9]+)\)$|^[1-9][0-9]? -[0-9]*[a-z]|^1 (?:[ny](?![a-z])|x(?! ?[0-9(] | [0-9(_]))", text) or re.search("^[1-9][0-9]? [a-z] ?[-+=].*[0-9][a-z]", text):
        return True      # 2x + 3 (x = 4), [0.5 pt] 3x + 5 = 20, 1 -4x = 12, 1 x^2 = 25, 3 y = 2x
    given = re.search(r"[0-9a-z)] ([a-z]) ?= ?[-+]?[0-9./]+$", text)
    if given and given[1] in text[:given.start(1)] and re.search("[0-9][a-z]", text[:given.start(1)]):
        return True      # 2x + 3 x = 4, 5n n = 6: what the letter is, after the question
    size = max((g.size for g in own), default=0)
    where = {g.i: g.bbox for g in own}

    def ends(node, k):
        """The left (0) or right (2) side of what this piece of the tree draws."""
        at = [where[i][k] for p in _parts(node) for i in p.get("g") or () if i in where] + [p["bar"][k] for p in _parts(node) if p.get("bar")]
        return (max if k else min)(at) if at else None

    for node in _parts(reading.get("tree")):
        row = [p for p in node.get("c") or () if isinstance(p, dict)] if node.get("t") == "row" else []
        signs = [k for k, p in enumerate(row) if p.get("t") == "op" and p.get("v") not in RELATIONS and k]
        for k, (a, b) in enumerate(zip(row, row[1:])):
            if _new_start(row, k, signs) and None not in (ends(a, 2), ends(b, 0)) and ends(b, 0) - ends(a, 2) > 0.18 * size:
                return True
            base = b["b"] if b.get("t") == "sup" and isinstance(b.get("b"), dict) else b
            if not (base.get("t") in ("num", "frac", "mixed") and (a.get("t") in ("num", "id", "sup", "frac", "mixed", "root") or a.get("v") == ")") or a.get("t") == base.get("t") == "root"):
                continue
            left, right = ends(a, 2), ends(b, 0)
            if left is None or right is None or right - left < 0.15 * size:
                continue
            if a.get("t") == "num" and (base.get("t") in ("frac", "mixed") or re.fullmatch("[0-9]{3}", str(base.get("v")))):
                continue      # 3 1/2, 10 000
            after = row[k + 2] if k + 2 < len(row) else {}
            if a.get("t") == "id" and k and row[k - 1].get("t") in ("num", "mixed", "frac") and after.get("t") in ("id", "text") and (len(str(a.get("v"))) > 1 or str(a.get("v")) in "mhgLs") and (len(str(after.get("v"))) > 1 or str(after.get("v")) in "mhgLs"):
                continue      # 2 m 35 cm, 3 h 20 min
            return True
        for a, b, c in zip(row, row[1:], row[2:]):
            signs = [page.glyphs[i].ch for i in b.get("g") or ()]
            left, x, right = ends(a, 2), (ends(b, 0), ends(b, 2)), ends(c, 0)
            if None in (left, *x, right):
                continue
            if b.get("t") == "op" and signs in (["x"], ["X"]) and x[0] - left < 0.1 * size and right - x[1] > 0.18 * size:
                return True      # 3x + 2x 5x: the x stands at its number, and what follows is something new
            if (a.get("t") == "root" or a.get("t") == "frac" and any(p.get("t") == "id" for p in _parts(a))) and b.get("t") == "id" and c.get("v") in RELATIONS and x[0] - left > 0.15 * size:
                return True      # \u221a16 x = 3, x/4 x = 20
            if b.get("t") == "id" and b.get("v") in ("x", "X") and "root" in (a.get("t"), c.get("t")) and all(n.get("t") in ("root", "num", "frac", "mixed") and not any(p.get("t") == "id" for p in _parts(n)) for n in (a, c)):
                if min(x[0] - left, right - x[1]) > 0.12 * size:
                    return True      # \u221a4 x \u221a9, with an x for times
    return False


A_UNIT = r"(?:in|ft|yd|mi|mm|cm|dm|km|m|oz|lbs?|mg|kg|g|mL|kL|L|pts?|qts?|gal|hrs?|h|mins?|secs?|s|days?|weeks?|wks?)"
UNIT_WORD = (r"(?:feet|foot|inch(?:es)?|yards?|miles?|(?:centi|milli|kilo)?met(?:er|re)s?|(?:kilo|milli)?grams?|(?:milli)?lit(?:er|re)s?|cups?|pints?|quarts?|gallons?|ounces?|pounds?|tons?"
             r"|hours?|minutes?|seconds?|days?|weeks?|months?|years?|cents?|dollars?|dozens?|degrees?)")
APART = re.compile(r"[%\u00b0!] (?!of )(?:[0-9a-zA-Z(\u221a|$_]|[-+][0-9a-zA-Z(\u221a|$]|/ ?[0-9]|[\u00d7\u00f7][0-9])"      # 180 - 125 55 with degrees, 10% + 35% 45%
                   r"|[0-9a-zA-Z)_\]] \$|[0-9)_] \|[^|]+\|"      # 5 + 3 = ___ $4 + $2, 5 |-5|
                   r"|^T ?/? ?F |^_+ [-+][0-9a-zA-Z(\u221a|$]|_ [-]?[0-9a-z(\u221a|$][^_=<>]*_"      # T F -4 + 6 = 2, ___ -4 + 6 = 2, 3x + ___ 2x + ___
                   r"|^[(\[][0-9]{1,2}(?:\.[0-9]+)?[)\]] (?:[-+][0-9a-zA-Z(\u221a|$]|[0-9a-zA-Z\u221a|$_(\[])"      # [1.5] -3 + 8, (1) |-7|
                   r"|[^ ] \[[0-9.]+\]$|[\[(][-+0-9. ]*(?:p|ea|each|EC|ec)\.?[\])]| \([A-Z]{2,}\)$| \[[a-z] ?=[^\]]*\]$"      # (0.5 ea), (FOIL), [x = 5]
                   r"|^[^()=<>]*[0-9], [^()=<>]*[0-9], [^()]*[0-9_] ?(?:[-+\u00d7\u00f7] ?[0-9]|n |mean|median|mode)"      # 3, 6, 9, 12 \u00d7 3
                   r"|[0-9a-zA-Z)] [-+\u00d7\u00f7*\u2022] [^=]*[0-9a-zA-Z)] [-+][0-9]*[0-9a-z(\u221a|$]"      # -4 \u00d7 5 -20, 5x - 8x -3x
                   r"|\) [-+][0-9]|\) -[a-z]|^[a-z] ?= ?-?[0-9]+ [-+][0-9]|= ?[0-9]+ [-+][0-9]+/[0-9]"      # -2(3) -6, x = 5 -1, 11 -1/2
                   r"|(?:^|=.*)[0-9.]+ (?:mean|median|mode|range|sin|cos|tan|log|ln|area|volume|perimeter)\b.*="      # mean = 5 median = 4
                   r"|[-+\u00d7\u00f7*\u2022=<>] ?_+ -?[0-9]|[_\u25a1\u2610\u25cb] -?[0-9a-z./]+ -[0-9]+ [_\u25a1\u2610\u25cb]"      # 10 = 4 + ___ 6, -5 \u25a1 3 -2 \u25a1 7
                   r"|[-+\u00d7\u00f7] \([^()]*\) \(|\) \([^()]*\) [-+\u00d7\u00f7]|\)\(.*\) \(|\) \([^()]*,|\) [-+\u00d7\u00f7] [0-9]+ \([^()]*\) [-+\u00d7\u00f7]|[0-9a-z] [-+\u00d7\u00f7*\u2022] [0-9]+ \([^ ()][^()]*\) [-+\u00d7\u00f7*\u2022]"      # 8 - (3 + 2) (8 - 3) + 2
                   r"|^[-\u221a(][^=<>]*[0-9a-z)] [-+][0-9]|\u221a([a-z]) \1|=.*[0-9] ?" + A_UNIT + r" [A-Za-z] ?="      # -2x -3x -4x, 5 cm \u00d7 3 cm A = 15 cm
                   r"|=.* ?" + A_UNIT + r" [0-9,.]+ " + A_UNIT + r" ?="      # 1 yd = 3 ft 1 mi = 5,280 ft
                   r"|=.*" + A_UNIT + r" [0-9,.]+ ?" + A_UNIT + r" ?[-+\u00d7\u00f7=]"      # 5 cm + 3 cm = 8 cm 6 cm + 2 cm = 8 cm
                   r"|(?<![a-zA-Z])[0-9]*[a-z] [0-9]+[a-z(](?![a-z])|([a-fi-ln-ru-z]) [-+] [0-9]+ \2(?![a-z(])"      # 9m + 4n - 2m 7m + 4n, n + 3 n - 2
                   r"|=.*[0-9]" + A_UNIT + r"? [a-z] ?=")      # x = 50 y = 130

A_WORD = re.compile(r"(?<![A-Za-z])(?:A(?:dd|ll|sk|nd|ny)|Try|O(?:dd|ff|ut|ne)|Why|How|Who|Put|M(?:ax|in)|Use|Get|Now|So|If|Is|In|On|Do|At|To|(?<![-+] )(?:By|My))(?![A-Za-z(])")


def _side_by_side(page: PageContent, reading: dict) -> bool:
    """Do two things stand beside each other with a space and no sign between them, where the second isn't a unit or a factor? The answer, the
    next problem, a score. The print can't say which, so I ask. The brackets must pair up in order too: ")(...(" is the end of one and the start of another."""
    own = _in_order(page, reading)
    text, deep = _spaced(own), 0
    for c in text:
        deep += (c in "([{") - (c in ")]}")
        if deep < 0:
            return True
    if deep or APART.search(text):
        return True
    twice = re.search(r"(?:[0-9a-z)]|^)( ?)([a-z]) \2(?= ?[=<>\u2264\u2265]|$)", text) or re.match(r"([a-z]) ?= ?-?[0-9./]+ (?:.*[^a-z])?\1(?![a-z(])", text)
    if twice:
        return True      # 5 + n n = 8, 24 \u00f7 k k = 6, x = 5 x + 7
    answer = re.match(r"((?:[^a-zA-Z=<>?]|% of (?=[0-9]))*[0-9)%!|]) (?:[A-Za-z]{1,12}|[a-zA-Z]\([^()]*\)) ?[=<>\u2264\u2265] ?([-+]?\$?[0-9][0-9.,/]*%?|_+)$", text)
    if answer and (re.search("[0-9)%!|] ?(?:[-+\u00d7\u00f7*\u2022,x]|of) ?[-($0-9|]", answer[1]) or _holds_true(f"{answer[1]}={answer[2]}".replace(" ", "").replace("$", ""))):
        return True      # 12 \u00f7 4 n = 3, 180 - 60 - 40 x = 80, 2, 5, 8, 11 d = 3: a problem and what the letter is, or one with 4n in it
    if own and re.match(r"-?\$?[0-9./]+ (?:[A-Za-z]{1,12}(?:\([^()]*\))? ?=|[-+\u00d7\u00f7] ?[0-9])", text):      # 8, 11 d = 3 is read from the 11 on
        first = own[0]
        left = [g for g in page.marks_near(first.bbox[1], first.bbox[3]) if g.visible and g.ch and g.ch in ",;" and abs(g.origin[1] - first.origin[1]) < 0.2 * first.size and -0.1 * first.size < first.bbox[0] - g.bbox[2] < 0.6 * first.size]
        before = "".join(g.ch or "?" for g in sorted((g for g in page.marks_near(first.bbox[1], first.bbox[3]) if g.visible and abs(g.origin[1] - first.origin[1]) < 0.2 * first.size and g.bbox[2] <= first.bbox[0] + 1), key=lambda g: g.bbox[0]))
        item = re.sub(UNIT_WORD, "", re.split("[,;]", re.sub("[,;]$", "", before))[-1])
        item = re.sub("^.*(?::|[A-Za-z]{3})(?=[-\u2212\u2013]?[$]?[0-9.]+$)", "", item)      # Legs: 6, 8 c = 10
        if left and item and not re.search(r"[-+\u2212\u2013\u00d7\u00f7*=<>]|[A-Za-z]{3}", item[1:] if item[0] in "-\u2212\u2013" else item):      # one thing of a list, not a sum of its own or a word
            return True
    if re.search(r"[0-9], ?[0-9]+, ?[0-9]+ [-+\u00d7\u00f7] ?[0-9]+$", text):
        return True      # 3, 9, 27, 81 \u00d73
    if re.search(rf"^[A-Za-z]{{1,12}} ?=.*[0-9)%\u00b0!] ?(?:{A_UNIT})? [A-Z][a-zA-Z]{{0,12}} ?=|=.*[0-9a-zA-Z)%\u00b0!] (?!{A_UNIT} ?=)[A-Z][a-zA-Z]{{0,12}} ?=|^[A-Za-z]{{1,12}} ?=.*[0-9)%\u00b0!] ?(?:{A_UNIT})? (?!{A_UNIT} ?=|{UNIT_WORD} ?=.*[0-9] ?(?:{A_UNIT}|{UNIT_WORD})$)[a-z]{{2,12}} ?=", text):
        return True      # A = 8 \u00d7 5 A = 40, Area = 9 \u00d7 2 Perimeter = 22
    if re.match(rf"({A_UNIT}) ?= ?[0-9.,]+ ?\1$", text):
        return True      # 12 cm + 8 cm + 15 and then cm = 35 cm on the next line
    if re.match(r"\(-?[0-9.]+\) ?= ?-?[0-9.,]+$", text) and _holds_true(text.replace(" ", "")) is False:
        return True      # (-10)(-5)(2) and then (-3) = -300 on the next line
    if own and re.match(r"\$?[0-9.,]+ ?= ?\$?[0-9.,]+$", text) and _holds_true(text.replace(" ", "")) is False and not re.match(r"(?i)(?:\(?(?:[1-9][0-9]?|[a-z])[.)]|is|are|does|do|if|not|t/f|true|false|_+|)$", _word_before(page, own, 0.6)):
        return True      # 6% tax on $25 = $1.50 is read from the $25 on
    given = re.search(r"([0-9a-z)]) ([a-z]) ?= ?(?:[-+]?[0-9./]+|_+)$", text)
    if given and given[2] in text[:given.start(2)] and not re.search("[0-9] [a-z]", text[:given.start(2) - 2]) and re.search("[-+\u00d7\u00f7/*\u2022=]", text[:given.start(2)]):
        return True      # x + 3 x = 4
    if re.search(r"[0-9)] [xX]$", text) and re.search(r"[0-9)] [xX] [0-9(]", text) or re.search(r"[/\u00f7].*= ?[0-9,.]+ ?[rR]$", text):
        return True      # 7 x 6 + 8 x 9 x, and the 2 is on the next line
    if re.search(r"[0-9a-z)] /[0-9]+ /[0-9]+$|^\{[0-9]+\} [-+(]?[0-9a-z]", text):
        return True      # 3x = 12 /3 /3: each side is to be divided; {2} 5 + 6: the points
    if A_WORD.search(text) or any(p.get("t") == "mixed" and _apart_from_its_fraction(own, p, False) for p in _parts(reading.get("tree"))):
        return True      # -20 + 16 Add -20, 4x = 3 3/4 with the answer beside it
    where = {g.i: g.bbox for g in own}

    def ends(node, k):
        at = [where[i][k] for p in _parts(node) for i in p.get("g") or () if i in where] + [p["bar"][k] for p in _parts(node) if p.get("bar")]
        return (max if k else min)(at) if at else None

    size = max((g.size for g in own), default=0)
    letter = lambda p: str(p.get("v")) if p.get("t") == "id" and len(str(p.get("v"))) == 1 else None
    tree = reading.get("tree") or {}
    side = [p for p in tree.get("c") or () if isinstance(p, dict)] if tree.get("t") == "row" else []
    lead = 1 if side and side[0].get("v") in ("-", "\u2212", "\u2013") else 0
    if len(side) > lead + 3 and side[lead].get("t") in ("frac", "mixed") and letter(side[lead + 1]) and side[lead + 2].get("v") == "=":
        whole = side[lead].get("w") if side[lead].get("t") == "mixed" else None
        part = f"({_typed(whole)}+{_typed(side[lead].get('f') or {})})" if isinstance(whole, dict) else _typed(side[lead])
        said = "".join(map(_typed, side[lead + 3:])).replace("\u2212", "-").replace("\u2013", "-").replace("$", "")
        try:
            worth, answer = _value(("-" if lead else "") + part), _value(said.rstrip("%")) / (100 if said.endswith("%") else 1)
        except (ValueError, ZeroDivisionError, IndexError):
            worth = answer = None
        if worth is not None and abs(worth - answer) <= abs(worth) / 100 or _holds_true(f"{part}={said}"):
            return True      # 12/4 x = 3 or 5/6 x = 0.83, stacked: what the fraction comes to, not twelve fourths of x
    side = side[:next((k for k, p in enumerate(side) if p.get("v") in RELATIONS), 0)]
    if len(side) > 1 and letter(side[-1]) and None not in (ends(side[-2], 2), ends(side[-1], 0)) and ends(side[-1], 0) - ends(side[-2], 2) > 0.18 * size \
            and (side[-2].get("t") != "op" or side[-2].get("v") in (")", "|")) and not any(p.get("t") in ("id", "text") for q in side[:-1] for p in _parts(q)) \
            and any(p.get("t") in ("sup", "root") or p.get("t") == "op" and k and p.get("v") not in ("(", ")", "/") for k, p in enumerate(side[:-1])):
        return True      # the same with a power, a root or stacked fractions: 3/4 \u00d7 2/9 n = 1/6
    for node in _parts(reading.get("tree")):
        row = [p for p in node.get("c") or () if isinstance(p, dict)] if node.get("t") == "row" else []
        for k, (a, b) in enumerate(zip(row, row[1:])):
            left, right = ends(a, 2), ends(b, 0)
            if left is None or right is None or right - left < 0.18 * size:
                continue
            base = b["b"] if b.get("t") == "sup" and isinstance(b.get("b"), dict) else {}
            under = a["b"] if a.get("t") == "sup" and isinstance(a.get("b"), dict) else a
            if letter(base) and letter(base) == letter(under):
                return True      # x^3 \u00b7 x x^4, n \u00b7 n \u00b7 n n^3
            if a.get("t") == "sup" and not letter(under) and under.get("t") != "num" and b.get("t") in ("num", "id", "sup"):
                return True      # (x + 3)^2 x^2 + 6x + 9
            if a.get("t") == "sup" and letter(under) == letter(b) is not None:
                return True      # x^2 x = 3
            if b.get("v") == "(" and a.get("t") in ("num", "id") and re.search("[0-9][a-z]", text) and any(p.get("t") == "op" and p.get("v") not in RELATIONS for p in row[1:k]) and re.search(r"\([a-z] [-+] [0-9]+\)", text):
                return True      # x^2 + 6x + 9 (x + 3)^2
            if b.get("t") == "sup" and base.get("t") not in ("num", "id") and a.get("t") in ("num", "id") and any(p.get("t") == "op" and p.get("v") not in RELATIONS for p in row[1:k]):
                return True
    return False


def _next_number(page: PageContent, reading: dict) -> bool:
    """Is what stands after its last equals sign the number of the next question? In "1. 5 + 6 = 2. 7 + 8 =" nobody says six and five are two."""
    own = _in_order(page, reading)
    said = _spaced(own)
    found = re.search(r"= ?([1-9][0-9]?[a-h]?|[b-z])$", said)
    inside = None if found else re.search(r"[-+\u00d7\u00f7] ?([1-9][0-9]{0,3})$", said)      # 3x + 5 = 20 - 4x + 11. 2x + 7: a line that wrapped, and then number 11
    found = found or inside
    if not found:
        return False
    last, first, used = own[-1], own[0], {g.i for g in own}
    line = sorted((g for g in page.marks_near(last.bbox[1], last.bbox[3]) if g.visible and (g.ch or "").strip() and g.i not in used and abs(g.origin[1] - last.origin[1]) < 0.2 * last.size), key=lambda g: g.bbox[0])
    after, reach = [g for g in line if g.bbox[0] >= last.bbox[2] - 0.1 * last.size], 0.3
    if len(after) > 2 and after[0].ch == "." and after[1].ch == ")":      # 1.) and 2.)
        after, reach = after[1:], 0.7
    if len(after) < 2 or after[0].ch not in (".", ")") or after[0].bbox[0] - last.bbox[2] > reach * last.size or after[1].bbox[0] - after[0].bbox[2] < 0.1 * last.size:
        return False
    before = "".join(g.ch for g in line if g.bbox[2] <= first.bbox[0] + 0.1 * first.size)
    if after[0].ch == ")" and before.endswith("("):
        return False      # (2 + 3 = 5) and
    number = re.search(r"(?:^|[^0-9])([1-9][0-9]?|[a-y])\.?[.)]$", before)
    more = "".join(g.ch for g in after[1:4] if len(g.ch) == 1)
    if not found[1].isalpha() and _holds_true(_spaced(own).replace(" ", "")) is not True and (re.match(r"[-\u2212\u2013]?[0-9(\u221a|$_]|[a-z](?![a-z]{2})", more) or not found[1].isdigit()):
        return True      # 3 ft = 4. 5 yd =, x = 5. y =: the numbers run down the columns
    if inside:
        return False
    if found[1].isalpha():
        return bool(number) and number[1].isalpha() and ord(found[1]) == ord(number[1]) + 1
    return bool(number) and number[1].isdigit() and int(found[1]) == int(number[1]) + 1 or _holds_true(_spaced(own).replace(" ", "").replace("|", "")) is False


def _hangs(page: PageContent, sign, run: list, top: list) -> bool:
    """Is the line that starts with this sign the end of the line above it (top), not a problem of its own like "-4 + 2" under "-3 + 5"?"""
    minus = len(run) > 2 and run[1].ch in "-\u2212\u2013" and run[2].ch.isalnum()      # + -6
    if len(run) < 2 or not (minus or run[1].ch.isalnum() or run[1].ch in "($_\u221a[|") or run[1].bbox[0] - sign.bbox[2] > 1.1 * sign.size:
        return False
    word = "".join(g.ch for g in run[1:5] if len(g.ch) == 1)
    left = "".join(g.ch or "?" for g in sorted((g for g in page.marks_near(sign.bbox[1], sign.bbox[3]) if g.visible and abs(g.origin[1] - sign.origin[1]) < 0.2 * sign.size and 0 < sign.bbox[0] - g.bbox[2] < 3 * sign.size), key=lambda g: g.bbox[0]))
    if re.search(r"(?:^|[^-+\u2212\u2013\u00d7\u00f7*/=0-9a-zA-Z])(?:[0-9]{1,2}|[a-zA-Z])[.)]$", left):
        return False
    if sign.ch in "xX" and not (run[1].ch.isdigit() and run[1].bbox[0] - sign.bbox[2] > 0.12 * sign.size and re.search("[0-9)][xX][0-9(]|^[0-9,.]+=[0-9,.]+$", "".join(g.ch or "?" for g in top))):
        return False      # a typed x for times: 8 x 12 = 8 x 10 + 8 and then x 2
    if re.match("(?!sin|cos|tan|cot|sec|csc|log|lim|abs|gcd|gcf|lcm)[A-Za-z]{3}", word) or len(top) < 3 or not re.match(r"[0-9a-zA-Z)\]_%|\u00b0!]", top[-1].ch or "?"):
        return False
    said = "".join(g.ch if len(g.ch) == 1 else "?" for g in top)
    if RELATIONS & set(said) and RELATIONS & {g.ch for g in run} and sign.ch not in "xX" and not (sign.ch in "\u00d7\u00f7" and run[1].bbox[0] - sign.bbox[2] > 0.12 * sign.size) or not re.search(rf"[0-9a-zA-Z)\]%|_\u00b0!][-+\u2212\u2013x\u00d7\u00f7*/=<>{DOT}]\$?[-\u2212\u2013]?[0-9a-zA-Z(|_\u221a]", said) and not re.search(r"\([^()]*\)\(", said) or sign.ch in DOT and said[0] in DOT:
        return False
    low, high = sign.origin[1] + 0.8 * sign.size, min(g.origin[1] for g in top) - 0.8 * sign.size
    if min(g.bbox[1] for g in top) - sign.origin[1] > 1.7 * sign.size and (sign.ch != "(" and run[1].bbox[0] - sign.bbox[2] < 0.12 * sign.size
                                                                        or any(g.visible and (g.ch or "").strip() and low < g.origin[1] < high and top[0].bbox[0] < g.bbox[2] and g.bbox[0] < top[-1].bbox[2] for g in page.marks_near(low, high))):
        return False      # two lines down, and another line in between
    label = re.match(r"\(?(?:[0-9]{1,2}|[a-zA-Z])[.)]", said)      # "6. 3a + 4b" with "-5" under the 3, not under the 6
    ahead = "" if label or sign.bbox[0] <= top[0].bbox[0] - 0.3 * sign.size else "".join(g.ch if len(g.ch or "") == 1 else "?" for g in sorted(
        (g for g in page.marks_near(top[0].origin[1] - sign.size, top[0].origin[1] + 1.5 * sign.size) if g.visible and (g.ch or "").strip() and abs(g.origin[1] - top[0].origin[1]) < 0.8 * sign.size and 0 < top[0].bbox[0] - g.bbox[2] < 3.5 * sign.size), key=lambda g: g.bbox[0]))
    numbered = bool(label) or bool(re.search(r"(?:^|[^0-9a-zA-Z])(?:[0-9]{1,2}|[a-zA-Z])[.)]$", ahead))      # its number may stand a tab before it
    if sign.ch == "(":      # under one that ends in a fraction, 1/2(4x - 6) = 1/3, or in brackets side by side, (10)(-5)(2) with (-3) below
        if re.match(r"\((?:[a-zA-Z]|[0-9]{1,2})\)(?=[0-9a-zA-Z$])|\([0-9.]+(?:p|,)", "".join(g.ch or "?" for g in run)):
            return False      # (a) 2, (A) 12, (2 pts), (0, 1)
        if re.search(r"\([^()]*\)\(", said) and said.endswith(")") and (numbered or run[1].ch in "-\u2212\u2013" and re.search(r"\([-\u2212\u2013]?[0-9]+\)$", said) and re.match(r"\([^()]*\)(?!\()", "".join(g.ch or "?" for g in run))):
            return True
        line = max({round(g.origin[1], 1) for g in top}, key=[round(g.origin[1], 1) for g in top].count)
        return any(line - g.origin[1] > 0.2 * sign.size and g.ch.isalnum() for g in top[-2:]) or top[-1].origin[1] - line > 0.2 * sign.size and any(
            g.visible and (g.ch or "").isalnum() and 0.2 * sign.size < line - g.origin[1] < 1.2 * sign.size and g.origin[1] - sign.origin[1] > 0.5 * sign.size and g.bbox[0] < top[-1].bbox[2] and top[-1].bbox[0] < g.bbox[2]
            for g in page.marks_near(line - 1.3 * sign.size, line))
    if numbered and not label:
        return True
    return sign.ch not in "-\u2212\u2013" or run[1].bbox[0] - sign.bbox[2] > 0.12 * sign.size or bool(label) and sign.bbox[0] > top[label.end()].bbox[0] - 0.3 * sign.size


def _run(page: PageContent, g, way: int, size: float = 0) -> list:
    """The marks of g's line that stand to its right (way 1) or left (-1), up to a gap as wide as between two columns, left to right. Powers and
    the two parts of a stacked fraction stand a little higher or lower and are on the line too."""
    size = max(size, g.size)
    line = sorted((h for h in page.marks_near(g.origin[1] - 0.8 * size, g.origin[1] + 1.4 * size) if h.visible and (h.ch or "").strip() and abs(h.origin[1] - g.origin[1]) < 0.8 * size), key=lambda h: h.bbox[0])
    out, at = [], g
    for h in line if way > 0 else line[::-1]:
        if (h.bbox[0] - g.bbox[0]) * way < 0:
            continue
        if (h.bbox[0] - at.bbox[2] if way > 0 else at.bbox[0] - h.bbox[2]) > 0.7 * size:
            break
        out, at = [*out, h], h
    return out[::way]


def _unit_below(page: PageContent, own: list, top: list, low: float, size: float) -> bool:
    """Does the line end at a number whose unit stands on the next line: "12 cm x 5 cm x 3" and then "cm", "245 / 12 = 20" and then "R 5"?"""
    text = _spaced(own)
    if not re.search("[0-9]%?$", text):
        return False
    near = sorted((g for g in page.marks_near(low - 1.9 * size, low) if g.visible and (g.ch or "").strip() and low - 1.7 * size < g.origin[1] < low - 0.2 * size and top[0].bbox[0] - 2.5 * size < g.bbox[0]), key=lambda g: (-round(g.origin[1]), g.bbox[0]))
    if not near or near[0].bbox[0] > top[0].bbox[0] + 2.5 * size:
        return False
    line = [near[0]]
    for g in near[1:]:
        if abs(g.origin[1] - line[0].origin[1]) > 0.2 * size or g.bbox[0] - line[-1].bbox[2] > 0.7 * size:
            break
        line.append(g)
    below = _spaced(line)
    if re.match("[Rr] ?[0-9]", below) and re.search("[/\u00f7]", text) or text.endswith("%") and below.startswith("of "):
        return True
    word = rf"(?:{UNIT_WORD}|(?:one|ten|hundred|thousand|million|tenth|hundredth|thousandth|penn(?:y|ie)|nickel|dime|quarter)s?)"
    unit = re.match(rf"({A_UNIT}|{word})(?![a-zA-Z(])", below)
    after = below[unit.end():] if unit else ""
    if unit and len(unit[1]) == 1 and re.match(r"[.)] ?(?:[-+(\u2212\u2013$|\u221a]|[0-9]|[a-zA-Z](?![a-zA-Z]))", after) and not re.search("[A-Za-z]{3}", after):
        return False      # "m. 4 + 5", the label of the next problem, not "m. A second rug"
    if unit and re.search(rf"[0-9]{unit[1]}(?![a-zA-Z])", text) and re.match(r"[.,;?)]*$|[.,;?)]+ ?.*[A-Za-z]{3}| [a-z]{2}", after):
        return True      # 5m + 8m + 3 and then m
    if not unit or not re.search(rf"[0-9] (?:{A_UNIT}|[a-z]{{3,}})(?![a-zA-Z])|[0-9](?:{A_UNIT})(?<=[a-zA-Z][a-zA-Z])(?![a-zA-Z])", text):
        return False      # "3m + 5 = 20" with "m + 4 = 9" below, "f) 2g + 5" with "g) 3h" below
    return len(unit[1]) > 1 or not re.match(" ?=", after) or bool(re.match(rf" ?= ?(?:[0-9.,]+|_+) ?{unit[1]}(?![a-zA-Z])", after))      # 1.5 L + 0.5 and then L = 2 L


def _wraps(page: PageContent, reading: dict) -> bool:
    """Is it one part of a problem too long for its column: "3a + 4b - 2a + 7b" with "+ 5" on the next line? No equals sign says that it goes on."""
    own = _in_order(page, reading)
    if len(own) < 2:
        return False
    first, last, used = own[0], own[-1], {g.i for g in own}
    size = max(g.size for g in own)
    signs = "+-\u2212\u2013\u00d7\u00f7*/=(<>\u2264\u2265\u2260xX" + DOT
    main = max((g for g in own if g.size > 0.9 * size), key=lambda g: g.bbox[2])
    if first.ch in signs:      # the second line, read on its own
        for g in page.marks_near(first.origin[1] + 0.8 * size, first.origin[1] + 3.4 * size):
            if g.visible and (g.ch or "").strip() and g.i not in used and g.bbox[2] > first.bbox[0] and _run(page, g, 1, size) == [g]:
                top = _run(page, g, -1, size)
                if top[0].bbox[0] - 2.5 * size < first.bbox[0] and first.origin[1] > min(h.bbox[1] for h in top) - 2.3 * size and _run(page, first, -1, size) == [first] and _hangs(page, first, _run(page, first, 1, size), top):
                    return True
    if {g.i for g in _run(page, first, -1, size)} <= used:      # "2a + 7b + 5" under a line that stops at a sign
        high = max(g.origin[1] for g in own if g.bbox[0] < first.bbox[2] + 0.5 * size)      # it may start with a stacked fraction
        for g in page.marks_near(first.origin[1] + 0.8 * size, high + 3.4 * size):
            if g.i not in used and g.ch and g.ch in "+-\u2212\u2013\u00d7\u00f7=<>\u2264\u2265\u2260xX" and 0.8 * size < g.origin[1] - first.origin[1] and g.origin[1] - high < 2.7 * size and first.bbox[0] < g.bbox[0]:
                if any(h.i != g.i and abs(h.origin[1] - g.origin[1]) < 0.9 * size and -0.1 * size < h.bbox[0] - g.bbox[2] < 0.35 * size for h in page.marks_near(g.origin[1] - size, g.origin[1] + size)):
                    continue      # the line goes on after this sign
                top, on = _run(page, g, -1, size), "".join(h.ch or "?" for h in _run(page, g, 1, size)[1:])
                if len(top) > 2 and abs(top[0].bbox[0] - first.bbox[0]) < 2.5 * size and re.match(r"[0-9a-zA-Z)\]]", top[-2].ch or "?") and (not on or re.match(r"\(?(?:[1-9][0-9]?|[a-zA-Z])[.)]", on)) and not (g.ch == "=" and "=" in {h.ch for h in own}) \
                        and (g.ch not in "xX" or first.ch.isdigit() and re.match("[0-9)]", top[-2].ch or "?") and g.bbox[0] - top[-2].bbox[2] > 0.12 * size and re.search("[0-9)][xX][0-9(]", "".join(h.ch or "?" for h in top))):
                    return True
    alone = lambda g: _run(page, g, -1, size) == [g] and not any(h.i != g.i and abs(h.origin[1] - g.origin[1]) < 0.9 * size and g.bbox[0] - 0.7 * size < h.bbox[2] <= g.bbox[0] + 0.1 * size for h in page.marks_near(g.origin[1] - size, g.origin[1] + size))
    beside = "".join(g.ch or "?" for g in _run(page, main, 1, size) if g.i not in used)
    if beside and not re.match(r"\(?(?:[1-9][0-9]?|[a-zA-Z])[.)]", beside):      # the number of the problem in the next column may stand close
        return False
    top = _run(page, main, -1, size)
    low = min(g.bbox[1] for g in own)
    if not beside and _unit_below(page, own, top, low, size):
        return True
    for g in page.marks_near(low - 2.6 * size, low):
        if g.visible and g.i not in used and g.ch and g.ch in signs and low - 2.3 * size < g.origin[1] < low - 0.2 * size and top[0].bbox[0] - 2.5 * size < g.bbox[0] < last.bbox[2] and alone(g) \
                and _hangs(page, g, _run(page, g, 1, size), top):
            return True
    return False


def _new_start(row: list, k: int, signs: list) -> bool:
    """Would the piece after row[k], printed with room before it, start something new: the answer in "x^2 x^3 x^5", "a + b b + a", "x^2 - 9 (x + 3)(x - 3)"?"""
    a, b = row[k], row[k + 1]
    letter = lambda p: p.get("t") == "id" and len(str(p.get("v"))) == 1
    power = lambda p: p.get("t") == "sup" and isinstance(p.get("b"), dict) and (letter(p["b"]) or p["b"].get("t") == "num")
    before, after = any(j < k for j in signs), any(j > k + 1 for j in signs)
    if b.get("v") == "(":      # room before this bracket, and a bracket right after it: a product of its own
        close = next((j for j in range(k + 1, len(row) - 1) if row[j].get("v") == ")"), None)
        before = any(j < k and row[j].get("v") != "/" and row[j - 1].get("v") not in RELATIONS for j in signs)      # y = -2 (x + 1)(x - 3) is one line
        return before and a.get("t") in ("num", "id", "sup") and close is not None and row[close + 1].get("v") == "("
    if not (letter(b) or power(b)):
        return False
    if a.get("v") == ")":
        return power(b) or after or k + 2 < len(row) and row[k + 2].get("v") in RELATIONS
    if power(a) and power(b):
        return before
    return (letter(a) or power(a)) and before and after


def _own_marks(page: PageContent, reading: dict) -> bool:
    """Does it end in what a teacher prints after a question: the points, a score, the letter of the answer?"""
    own = _in_order(page, reading)
    if len(own) < 4:
        return False
    text = _spaced(own)
    if re.search(r"[0-9a-zA-Z)\]=_%\u00b0\u25a1] \((?:\+ ?[0-9]{1,2}|[0-9]{1,2}\.5|[0-9] ?\+ ?[0-9]|\+?[0-9]{1,2} ?(?:m|p|pts?))\)$", text) and re.search("[-+=\u00d7\u00f7]", text[:-5]):
        return True      # 3x + 5 = 20 (+2), 2x + 3 (1.5), 4x + 3y (2m)
    if re.search(r"\( ?/ ?[0-9]+ ?\)", text) or re.search(r"[0-9a-zA-Z)] ?_+ ?/ ?[0-9]+$", text) or re.search(r"_ ?/ ?[0-9]+$", text) and not re.search("/.*/", text) and not any(p.get("t") == "frac" and p.get("bar") for p in _parts(reading.get("tree"))):
        return True      # ( /2), 3x + 5 = 20 ___/2, 5 + 6 = ____ / 2
    if re.search(r"[_\u25a1\u2610] ?\([1-9][0-9]?\)$|=.* / 1$| (?:pts?|marks?)$|[xyz].* - [0-9]+ ?min$|\u221a.* - [A-Z]$|\u00f7[0-9]+ \u00f7[0-9]+$|=.*[a-z)] T$", text):
        return True      # 3 + ___ (1), 5 + 6 = 11 / 1, 3x = 15 \u00f73 \u00f73
    if re.search(r"[0-9a-zA-Z)] [-+\u00d7][1-9][0-9]?$", text) and re.search(r"[0-9a-zA-Z)] [-+\u00d7\u00f7*\u2022] [0-9a-zA-Z(]", text) and re.search("[a-zA-Z=]", text):
        return True      # 3x + 5 = 20 +2: every other sign in it has room on both sides
    ends = re.search(r"([0-9)]) ([A-Za-z])$", text)
    if ends:
        body = text[:-2]
        right = _holds_true(re.sub(r"[ ]", "", body))
        if right and ends[2] in "gLmhs":
            return False      # 5 + 7 = 12 L, 10 - 3 = 7 g
        if right or ends[2].isupper() and re.search("[a-z=]", body) and not re.search("[A-Z]", body) or ends[2] in "abcdefiknov" and "=" in body and ends[2] not in body and not re.fullmatch(r"[0-9.]+ ?(?:qt|pt|gal|oz) ?= ?[0-9.]+", body):
            return True      # 5 + 6 = 11 S, 3x + 5 = 20 R, 3x = 9 c
    plain = lambda part: re.sub("[*\u2022]", "x", part.replace(" ", ""))
    ends = re.search(r" ?(?:/|[-+\u00d7]|\u2022) ?[1-9][0-9]?$", text)
    return bool(ends and "=" in text[:ends.start()] and _holds_true(plain(text)) is False and _holds_true(plain(text[:ends.start()])))      # 5 \u00d7 6 = 30 / 2


def _more_facts(page: PageContent, reading: dict) -> bool:
    """Two facts with a dash between them: "3x = 15 \u2013 x = 5", "5 > 3 \u2013 2 < 4", "\u221a16 = 4 \u2013 \u221a25 = 5", "... = 20 \u2013 B"."""
    text = _spaced(_in_order(page, reading))
    if re.search("=.* - [A-Z]$", text) and not re.match("(?:[A-Z] ?=|[a-z] ?= ?(?:90|180|360) )(?!.*=)", text) or re.search("= ?_+ - .*=", text):
        return True
    ends = [k for k, c in enumerate(text) if c in RELATIONS]
    for a, b in zip(ends, ends[1:]):
        middle = text[a + 1:b].strip()
        for dash in re.finditer("(?<=[0-9a-zA-Z)_]) - (?=[0-9a-zA-Z(\u221a_])", middle):
            up, down = "<\u2264", ">\u2265"
            if text[a] in up and text[b] in down or text[a] in down and text[b] in up:
                return True
            if re.search("[a-zA-Z\u221a]", middle[dash.end():]) and not text[b + 1:].strip().startswith(middle[:dash.end()].strip()):
                return True      # y = 5 \u2013 x = 5 \u2013 2 = 3 is one fact
    return False


def _counted(page: PageContent, reading: dict, starts: dict, taken: dict) -> bool:
    """Is it one of three lines or more that start with a number and a dash and count up, one by one: "3 \u2013 \u22123 + 5", "4 \u2013 \u221a16", "5 \u2013 2 + 3"?"""
    own = _in_order(page, reading)
    found = re.match(r"([1-9][0-9]?) ?- ?[^ ]", _spaced(own)) if len(own) > 2 else None
    if not found or _no_question(_spaced(own)[found.end() - 1:]):
        return False      # 8 - 3 =, 9 - 3 =
    if "n" not in starts:
        starts["n"] = _starts(page, "n", taken)
    k, first = int(found[1]), own[0]
    beside = {(k2 - k, (line < first.origin[1] - 1) - (line > first.origin[1] + 1)) for k2, left, line in starts["n"] if abs(left - first.bbox[0]) < 0.7 * first.size}
    return {(1, 1), (2, 1)} <= beside or {(-1, -1), (-2, -1)} <= beside or {(1, 1), (-1, -1)} <= beside


def _section(page: PageContent, reading: dict) -> bool:
    """"1.2 x + 5 = 9" may be question 1.2: nobody leaves room between a decimal and its letter, bracket or root. "1.2 m = 120 cm" is a length."""
    tree = reading.get("tree") or {}
    row = [p for p in tree.get("c") or () if isinstance(p, dict)] if tree.get("t") == "row" else []
    if len(row) < 2 or row[0].get("t") != "num" or not re.fullmatch(r"[1-9][0-9]?\.[0-9]{1,2}", str(row[0].get("v"))):
        return False
    start, after = [page.glyphs[i] for i in row[0].get("g") or ()], row[1]
    if not (after.get("t") in ("id", "num", "mixed", "frac", "root", "sup") or after.get("v") in ("(", "[", "|")):
        return False
    rest = [page.glyphs[i].bbox[0] for p in _parts(after) for i in p.get("g") or ()] + ([after["bar"][0]] if after.get("bar") else [])
    if not start or not rest or min(rest) - max(g.bbox[2] for g in start) < 0.15 * start[0].size:
        return False
    if _holds_true("".join(g.ch for g in _in_order(page, reading))):
        return False      # 2.5 (4) = 10
    name = str(after.get("v") if after.get("t") == "id" else (after.get("b") or {}).get("v") if after.get("t") == "sup" else "")
    return not (UNIT.fullmatch(name) or name in ("m", "g", "L", "l", "h", "s"))


def _letter_before(page: PageContent, reading: dict) -> bool:
    """Does it start with a letter and then a number, a fraction or a root? Nobody writes "a 1/2" or "d 3x" for a product: the letter is the
    question's own. So is the 1 in "1 \u221a16"."""
    tree = reading.get("tree") or {}
    row = [p for p in tree.get("c") or () if isinstance(p, dict)] if tree.get("t") == "row" else []
    if len(row) < 2:
        return False
    first, after = row[0], row[1]
    start = [page.glyphs[i] for i in first.get("g") or ()]
    rest = [page.glyphs[i].bbox[0] for p in _parts(after) for i in p.get("g") or ()] + ([after["bar"][0]] if after.get("bar") else [])
    if not start or not rest:
        return False
    size = max(g.size for g in start)
    gap = min(rest) - max(g.bbox[2] for g in start)
    if first.get("t") == "id" and re.fullmatch("[a-zA-Z]", str(first.get("v"))):
        return after.get("t") in ("num", "mixed") or after.get("t") == "sup" and (after.get("b") or {}).get("t") == "num" or after.get("t") == "frac" and (gap > 0.2 * size or not any(p.get("t") == "id" for p in _parts(after))) or after.get("t") == "root" and gap > 0.15 * size
    return after.get("t") == "root" and first.get("t") == "num" and bool(re.fullmatch("[1-9][0-9]?", str(first.get("v")))) and (gap > 0.15 * size or first["v"] == "1")


DOT = "\u2022\u00b7\u2219\u22c5"      # typed for times, or a bullet


def _right_without_its_start(page: PageContent, reading: dict) -> bool:
    """"3/7 + 2 = 9" is wrong and 7 + 2 = 9 is right, so the 3/ is more likely the question's number. So with 1 -3 + 5 = 2, 2:4 + 6 = 10 and
    a -3 + 5 = 8. One sign alone, as in 5 - 4 = 4 with its answer wrong, is a sum."""
    text = "".join(g.ch if len(g.ch) == 1 else "?" for g in _in_order(page, reading)).replace("\u2212", "-").replace("\u2013", "-")
    text = re.sub(f"[{DOT}*]", "x", text)
    if any(p.get("t") in ("frac", "root", "mixed") and (p.get("t") != "frac" or p.get("bar")) for p in _parts(reading.get("tree"))):
        return False      # stacked, so this line of text is not the sum
    colon = re.match("[1-9][0-9]?:(?=[0-9a-zA-Z(-])(?!.*:)", text)
    if colon and re.search(r"[-+\u00d7\u00f7]", text[colon.end() + 1:]):
        return True      # 2:4 + 6 = 10, 5:2x + 1 = 9: nobody adds to a ratio
    found = re.match(r"([1-9][0-9]?)([.:/)-])|[a-hA-H](?=-)", text)
    if not found or "=" not in text or found[1] and _holds_true(text) is not False:
        return False
    rest = text[found.end():].lstrip("-")
    joined = found[2] in ("-", None)      # a minus after it may be the sum's own, or the dash of the number
    return bool(re.search(r"[0-9)][-+x/\u00d7\u00f7]", rest.split("=")[0])) and (_holds_true(rest) is True or joined and _holds_true("-" + rest) is True)


def _worth_after(page: PageContent, own: list) -> bool:
    """"2x + 3 \u2013 2 pts": the word right after the last number, on its line."""
    last, used = own[-1], {g.i for g in own}
    after = sorted((g for g in page.marks_near(last.bbox[1], last.bbox[3]) if g.visible and (g.ch or "").strip() and g.i not in used and g.bbox[0] >= last.bbox[2] - 1
                    and abs(g.origin[1] - last.origin[1]) < 0.2 * last.size), key=lambda g: g.bbox[0])
    word, at = "", last.bbox[2]
    for g in after[:7]:
        if g.bbox[0] - at > (0.12 if word else 0.8) * last.size:
            break
        word, at = word + g.ch, g.bbox[2]
    tail = "".join(g.ch for g in own[-6:] if len(g.ch) == 1)
    return bool(re.fullmatch(r"(?:pts?|points?|marks?|credits?|stars?|extra)[.)]?", word, re.I) or re.search("[0-9]pts?$|[0-9]p$", tail) and (word in ("", "t", "ts", "ts.", "t.") and not tail.endswith("p") or word[:1] == "t"))


def _marks_after(page: PageContent, reading: dict) -> bool:
    """Does it end in a number in brackets that stands apart? The (1) of "5 \u00d7 6   (1)" is what the question is worth, not a factor."""
    own = _in_order(page, reading)
    text = "".join(g.ch if len(g.ch) == 1 else "?" for g in own)
    last = own[-1] if len(own) > 2 else None
    if last and text[-1] in "ABCDEFGHTY" and not re.search("[A-Z]", text[:-1]) and re.search("[0-9a-z)]", text[-2]) and last.bbox[0] - own[-2].bbox[2] > 0.15 * last.size:
        return True      # "5 + 6 = 11 T", "3x + 5 = 20 A": the answer's letter, or true
    if text[:1] and text[0] in DOT + "*" and len(text) > 1:      # a bullet: nothing stands before it to multiply
        return True
    if "(\u00d7" in text or re.search("[0-9]\\(x[1-9]\\)$", text) or re.search("[-\u2212\u2013][1-9][0-9]?(?:p|pts?|points?|marks?)?$", text) and _worth_after(page, own):
        return True
    found = re.search(r"(?<=[0-9a-zA-Z)\]=_%\u00b0])(?:\([1-9][0-9]?\)|\[[1-9][0-9]?\]|\{[1-9][0-9]?\})$", text)
    return bool(found) and (re.search("[-+\u2212\u2013\u00d7\u00f7=]", text[:found.start()]) is not None or any(p.get("t") in ("sup", "root", "frac") for p in _parts(reading.get("tree")))) \
        and own[found.start()].bbox[0] - own[found.start() - 1].bbox[2] > 0.2 * own[found.start()].size


def _two_sums(reading: dict) -> bool:
    """"3 + 4 = 7 \u2013 4 + 3 = 7" and "2 + 3 = 5 \u2022 4 + 1": wrong as one line, and right on both sides of the sign, or up to it."""
    tree = reading.get("tree") or {}
    row = [p for p in tree.get("c") or () if isinstance(p, dict)] if tree.get("t") == "row" else []
    text = [re.sub(f"[{DOT}*]", "x", _typed(p)) for p in row]
    ends = [k for k, t in enumerate(text) if t == "="]
    if not ends or _holds_true("".join(text)) is not False:
        return False
    for k in range(ends[0] + 2, len(row) - 1):
        if row[k].get("t") == "op" and row[k].get("v") in tuple("-\u2212\u2013\u00d7*" + DOT) and _holds_true("".join(text[:k])):
            rest = "".join(text[k + 1:])
            if _holds_true(rest) or "=" not in rest and text[k] == "x":
                return True
    return False


def _two_facts(page: PageContent, reading: dict) -> bool:
    """Two things on one line with a dot, a star or a slash between them: "x = 3 \u2022 x = 5" is not three times x. The sign has room on both
    sides, stands between two equal signs, and what is there does not come to the same as what is beside it."""
    own = _in_order(page, reading)
    text = "".join(g.ch if len(g.ch) == 1 else "?" for g in own)
    if "\u00d7" in text and re.search(f"[{DOT}]", text):      # 3 \u00d7 4 \u2022 4 \u00d7 5
        return True
    alone = [k for k in range(1, len(own) - 1) if text[k] in DOT + "*/" and min(own[k].bbox[0] - own[k - 1].bbox[2], own[k + 1].bbox[0] - own[k].bbox[2]) > 0.13 * own[k].size]
    if len(alone) > 1 and len({text[k] for k in alone}) == 1:
        between = [text[a + 1:b] for a, b in zip([-1, *alone], [*alone, len(text)])]
        if len(alone) > 2 and text[alone[0]] == "/" or all(re.search("[0-9a-zA-Z)][-+\u2212\u2013]", part) for part in between):
            return True      # 1/2 / 2/4 / 3/6, 4 + 5 \u2022 3 + 6 \u2022 2 + 7
    if re.match(r"[a-zA-Z](?:\([a-z]\))?=[^=]+[-\u2212\u2013][a-zA-Z](?:\([a-z]\))?=", text) or re.match(rf"[a-zA-Z]=[0-9.,/]+[{DOT}][a-zA-Z]=", text) or _two_sums(reading):      # x = 3 \u2013 y = 5
        return True
    ends = [k for k, c in enumerate(text) if c in RELATIONS]
    for a, b in zip(ends, ends[1:]):
        for k in range(a + 2, b - 1):
            if k in alone and not (text[k] == "/" and re.search("[a-zA-Z].*/|/.*[a-zA-Z]", text[:a])):      # 6 m / 144 mm = 600 cm / 144 mm = ...
                left, mid = text[:a].split("=")[-1], text[a + 1:b]
                right = re.split("[^0-9a-zA-Z.,()+/*x\u00d7\u00f7\u2212-]", re.sub(f"[{DOT}*]", "x", text[b + 1:]))[0]
                mid = re.sub(f"[{DOT}*]", "x", mid)
                count = lambda part, sign="/" if text[k] == "/" else "x": len(re.findall(sign, part))
                after = re.sub(f"[{DOT}*]", "x", text[k + 1:b])
                if right and count(right) == count(mid) and not re.search("[a-zA-Z]", re.split("[^0-9a-zA-Z.,()+/*\u00d7\u00f7\u2212" + DOT + "-]", text[b + 1:])[0]) and not re.search("[-+]", mid + right) and not (_holds_true(f"{mid}={right}") is False and _holds_true(f"{after}={right}") is None) \
                        or re.fullmatch("[0-9.,]+", after) and _holds_true(f"{after}={right}") is False:
                    continue      # b x h and then 5 x 3; or "20 / 3 = 6.67", where "3 = 6.67" is no fact
                if not (_holds_true(f"{mid}={right}") or _holds_true(f"{left}={mid}")):
                    return True
    return False


def _label(page: PageContent, reading: dict, taken: dict) -> tuple | None:
    """(number, kind of sign after it, its left side, its line, sure) when this reading starts its line with what may be a question's number:
    "1.3x + 5 = 20" is number 1 or one point three x, "2 y = 3x" is number 2 or two y."""
    own = _in_order(page, reading)
    tree = reading.get("tree") or {}
    start = (tree.get("c") or [tree])[0] if tree.get("t") == "row" else tree
    if isinstance(start, dict) and start.get("t") == "mixed" and own and re.fullmatch("[1-9][0-9]?", str((start.get("w") or {}).get("v"))) and own[0].i in (start["w"].get("g") or ()):
        first = own[0]
        return None if _stands_before(page, own, taken) else (int(start["w"]["v"]), "m", first.bbox[0], first.origin[1], False, first.size)      # 1 and then 1/2 x, or one and a half x
    found = LABEL.match("".join(g.ch if len(g.ch) == 1 else "?" for g in own))
    if not found:
        return None
    first, k = own[0], found.end()
    kind = found[2] or found[3] and "-" or found[4] and "*" or " "
    before, after = own[k - 1], own[k]
    space = after.bbox[0] - before.bbox[2]
    if kind == " " and space < 0.15 * first.size or kind == "*" and (space < 0.18 * first.size or before.bbox[0] - own[k - 2].bbox[2] > 0.1 * first.size):
        return None      # 2y, or 12 / 3 with room on both sides
    if kind == " ":
        word = after.ch
        for a, b in zip(own[k:], own[k + 1:]):
            if not b.ch.isalpha() or b.bbox[0] - a.bbox[2] > 0.12 * a.size:
                break
            word += b.ch
        if UNIT.fullmatch(word):
            return None
    if _stands_before(page, own, taken):
        return None      # so its number is somewhere else
    sure = kind == "*" and before.bbox[0] - own[k - 2].bbox[2] < 0.1 * first.size or kind == " " and found[1] == "1" and after.ch.isalpha() \
        or kind == "." and own[k - 2].font != after.font or kind == " " and after.ch.isdigit()
    return int(found[1]), kind, first.bbox[0], first.origin[1], sure, first.size


def _minus_of_its_own(page: PageContent, reading: dict, k: int) -> bool:
    """Is there room before the first minus and none after it? "1 -5 + 3 =" is number 1 and then minus five."""
    own = _in_order(page, reading)[len(str(k)) - 1:len(str(k)) + 2]
    if len(own) < 3:
        return False
    before, after = own[1].bbox[0] - own[0].bbox[2], own[2].bbox[0] - own[1].bbox[2]
    return before > 0.12 * own[1].size and before > 2 * after


def _numbered(page: PageContent, readings: list) -> set:
    """Readings that start with what is likely the question's own number: they count up down the page or along a line."""
    taken = {g["i"]: r["id"] for r in readings for g in r["glyphs"]}
    labels = {r["id"]: found for r in readings if (found := _label(page, r, taken))}
    by_id = {r["id"]: r for r in readings}
    out, starts = set(), {}
    out |= {r["id"] for r in readings if _lettered(page, r, starts, taken) or _counted(page, r, starts, taken) or _own_label(page, r, taken)}
    for i, (k, kind, left, line, sure, size) in labels.items():
        if kind in STARTS and kind not in starts:
            starts[kind] = _starts(page, kind, taken)
        others = starts.get(kind, ())
        beside = [(k2, line2) for k2, left2, line2 in others if abs(left2 - left) < 0.7 * size]
        sure = sure or not any(k2 == k for k2, _ in beside) and any(abs(k2 - k) == 1 and (k2 > k) == (line2 < line) for k2, line2 in beside) \
            or any(abs(line2 - line) < 0.3 * size and k2 - k == (1 if left2 > left else -1) for k2, left2, line2 in others)
        text = "".join(g.ch for g in _in_order(page, by_id[i]))
        if kind != "*" and _holds_true(text) or kind == "-" and not (re.search("[a-zA-Z]", text) or _false_sum(text) or _minus_of_its_own(page, by_id[i], k)):
            continue      # right as it stands, or a plain 5 - 3 = __
        step = 1 if kind in "-m" else 3
        if sure or any(o != i and kind2 == kind and 0 < abs(k2 - k) <= step and (k2 > k) == (line2 < line) and abs(left2 - left) < 0.7 * size
                       or o != i and kind2 == kind and abs(line2 - line) < 0.3 * size and k2 - k == (1 if left2 > left else -1)
                       for o, (k2, kind2, left2, line2, _, _) in labels.items()):
            out.add(i)
    return out


SIGN = r"[-+\u2212\u2013]?"
POINT = re.compile(rf"[(\[{{](?:{SIGN}[0-9./]+,)*{SIGN}[0-9./]*[0-9],[0-9]{{3}}(?![0-9])[0-9a-z./%\u00b0]*(?:,{SIGN}[0-9./]+)*[)\]}}]")

POINT_LETTER = re.compile(r"[(\[{][^()\[\]{}=,]*[a-zA-Z][^()\[\]{}=,]*,[0-9]{3}(?![0-9])")      # (x + 1,150)


def _in_order(page: PageContent, reading: dict) -> list:
    return sorted((page.glyphs[g["i"]] for g in reading["glyphs"] if (page.glyphs[g["i"]].ch or "").strip()), key=lambda g: g.bbox[0])


def _point_or_thousand(page: PageContent, reading: dict) -> bool:
    """(1,150) with no space is a point or a range as often as it is one thousand one hundred fifty."""
    own = "".join(g.ch for g in _in_order(page, reading))
    return bool(re.search("thousand|million", reading["speech"] or "")) and bool(POINT.search(own) or POINT_LETTER.search(own))


def _number_before(page: PageContent, reading: dict) -> bool:
    """Does a number stand right before this reading, left out of it as a question number? In "3 x 4 = 12" the 3 may be part of
    the math, and "x four equals twelve" would be wrong."""
    own = _in_order(page, reading)
    if not own:
        return False
    first, used = own[0], {g.i for g in own}
    row = [g for g in page.marks_near(first.bbox[1], first.bbox[3]) if g.visible and (g.ch or "").strip() and g.i not in used and g.bbox[0] < first.bbox[0]]
    before = max(row, key=lambda g: g.bbox[0], default=None)
    if before is None or not before.ch.isdigit():
        return False
    gap = first.bbox[0] - before.bbox[2]
    if first.ch in ("x", "X") and len(own) > 1 and (own[1].ch.isdigit() or own[1].ch in "(["):
        return gap < 2.0 * first.size
    return (first.ch in "([{|" or first.ch.isalpha()) and gap < 0.5 * first.size


def _letters(page: PageContent, reading: dict) -> set:
    """The letters that stand for something in it, as A does in A = 40 and in A = bh."""
    own = _in_order(page, reading)
    alone = set()
    for k, g in enumerate(own):
        near = [o for o, gap in ((own[k - 1], g.bbox[0] - own[k - 1].bbox[2]) if k else (None, 0), (own[k + 1], own[k + 1].bbox[0] - g.bbox[2]) if k + 1 < len(own) else (None, 0))
                if o and o.ch.isalpha() and gap < 0.12 * g.size]
        if g.ch.isalpha() and g.ch.isascii() and not near:
            alone.add(g.ch)
    parts = _parts(reading.get("tree"))
    if not any(p.get("t") == "op" and p.get("v") in RELATIONS for p in parts):      # "(CC BY-NC)" is no math
        return alone
    return alone | {p["v"] for p in parts if p.get("t") == "id" and len(p.get("v") or "") == 1 and p["v"].isascii() and p["v"].isalpha()}


def _big_and_small(page: PageContent, readings: list) -> set:
    """Readings with a letter that is on this page both big and small. My words are the same for angle A and side a."""
    has = {r["id"]: _letters(page, r) for r in readings}
    every = set().union(*has.values()) if has else set()
    both = {c for c in every if c.swapcase() in every}
    return {i for i, letters in has.items() if letters & both}


def _holds(box, small) -> bool:
    return box[0] <= (small[0] + small[2]) / 2 <= box[2] and box[1] <= (small[1] + small[3]) / 2 <= box[3]


def _from_branch(page, key: str):
    """What this page takes from a branch above it."""
    for _ in range(101):
        page = page["/Parent"].get_object() if "/Parent" in page else None
        if not isinstance(page, DictionaryObject):
            return None
        if key in page:
            return page.raw_get(key)
    return None


def _each_page_once(data: bytes) -> bytes:
    """The same file, where a page that is listed twice is two pages. The engine writes into each page of its list, and the second
    copy of one page would write over the marks of the first."""
    refs = [p.indirect_reference and (p.indirect_reference.idnum, p.indirect_reference.generation) for p in PdfReader(io.BytesIO(data)).pages]
    if len(set(refs)) == len(refs):
        return data
    reader = PdfReader(io.BytesIO(data))
    for ref in set(refs) - {None}:      # before pypdf takes the page list apart: what a page has from its own branch goes on the page
        page = reader.get_object(IndirectObject(*ref, reader))
        for key in ("/Resources", "/MediaBox", "/CropBox", "/Rotate"):
            if key in page:
                continue
            kept = _from_branch(page, key)
            if kept is None and key == "/CropBox":
                kept = page.get("/MediaBox")
            if kept is None and key == "/Rotate":
                kept = NumberObject(0)      # said out loud, so the other branch it is listed in cannot turn it
            if kept is not None:
                page[NameObject(key)] = kept
    writer = PdfWriter(clone_from=reader)
    writer.pdf_header = reader.pdf_header
    seen, todo = set(), [writer._root_object["/Pages"]]
    while todo:
        branch = todo.pop()
        kids = branch["/Kids"].get_object()
        fresh = ArrayObject()
        for kid in kids:
            ref, page = getattr(kid, "indirect_reference", None) or kid, kid.get_object()
            if "/Kids" in page:
                if ref.idnum in seen:      # a whole branch listed twice
                    page = DictionaryObject({**dict(dict.items(page)), NameObject("/Kids"): ArrayObject(page["/Kids"].get_object())})
                    page[NameObject("/Parent")] = getattr(branch, "indirect_reference", None) or page.raw_get("/Parent")
                    ref = writer._add_object(page)
                todo.append(page)
            elif ref.idnum in seen:
                copy = DictionaryObject({k: v for k, v in dict.items(page) if k not in ("/StructParents", "/B")})
                copy[NameObject("/Parent")] = getattr(branch, "indirect_reference", None) or page.raw_get("/Parent")
                ref = writer._add_object(copy)
            seen.add(ref.idnum)
            fresh.append(ref)
        branch[NameObject("/Kids")] = fresh
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


class Session:
    def __init__(self, data: bytes, name: str = "", skip=()):
        """skip: 1-based pages that stopped the reader before. They are never parsed again and never changed."""
        try:
            data = _each_page_once(data)
        except Exception as err:  # noqa: BLE001 (a page list nobody can walk: the reader below says what is wrong with it)
            print("Could not look for pages listed twice", repr(err))
        self.data = data
        self.name = name
        self.reader = PdfReader(io.BytesIO(data))
        self.count = len(self.reader.pages)
        self.skip = set(skip)
        self.contents: dict[int, PageContent] = {}
        self.blind: dict[int, list] = {}      # page -> its letters whose place nobody knows

    def content(self, n: int) -> PageContent:
        """One page, with its letters where a viewer prints them.

        Helvetica, Times, Courier and Symbol may come without a list of letter widths. The engine alone then counts half an em for
        each letter, so along a line of narrow letters a 3 can end up over the 8 of the 5/8 after it. Here it gets the real widths."""
        if n not in self.contents:
            if n in self.skip:
                # broken > 0 is the engine's own mark for "do not trust and do not rewrite this page"
                self.contents[n] = PageContent(page=n, mediabox=(0.0, 0.0, 0.0, 0.0), broken=1)
            else:
                unknown: set[str] = set()
                page = _read_page(self.reader, n, unknown)
                page.__dict__["added_measured"] = page      # engine/added.py need not look for better places
                self.blind[n] = list(page.glyphs) if self._apart(n) else [g for g in page.glyphs if g.font in unknown]
                self.contents[n] = page
        return self.contents[n]

    def _apart(self, n: int) -> bool:
        try:
            return _sets_a_font_apart(self.reader.pages[n - 1].get("/Resources"), set())
        except Exception:  # noqa: BLE001 (a resource list nobody can walk: then nobody knows)
            return True

    def _unsure(self, n: int, box) -> bool:
        """Can nobody say which letters stand in this box? True when a letter nobody can place is on a line with it."""
        self.content(n)
        return any(_on_its_line(g, box) for g in self.blind.get(n, []))

    def read(self, n: int, style: str = "teacher") -> dict:
        """The readings of one page, plus the plain facts the player shows about it."""
        try:
            readings = engine.read(self.data, doc=self.name, pages=[n], fraction_style=style)
        except Exception:
            self.skip.add(n)
            self.contents.pop(n, None)
            raise
        facts = self.facts(n, readings)
        if facts["broken"] and not readings:      # damaged: other programs may still show what is on it, so it is not an empty page or one without math
            self.skip.add(n)
            self.contents.pop(n, None)
            raise ValueError("this page is damaged")
        # my own places may be wrong there, so what I read is only a guess: the teacher is asked, and gets no picture of the wrong spot
        facts["lost"] = [r["id"] for r in readings if self._unsure(n, r["bbox"])]
        readings = [{**r, "status": "cant_tell", "why": NOT_SURE} if r["id"] in facts["lost"] else r for r in readings]
        page, boxes = self.content(n), [r["bbox"] for r in readings]
        readings = [{**r, "status": "cant_tell", "why": "glyph_unused"}
                    if r["status"] == "ok" and (_printed_over(page, r) or _mark_beside(page, r, boxes) or _x_twice(page, r, readings)) else r for r in readings]
        bars = _bars(readings)
        readings = [{**r, "status": "cant_tell", "why": "glyph_unused"} if r["status"] == "ok" and (_other_half(page, r, bars) or _cut_short(page, r)) else r for r in readings]
        same = _big_and_small(page, readings) | _numbered(page, readings)
        readings = [{**r, "status": "cant_tell", "why": "low_confidence"}
                    if r["status"] == "ok" and (INVERSE.search(r["speech"]) or _two_ways(page, r) or _letter_before(page, r) or _two_facts(page, r) or _marks_after(page, r) or _own_marks(page, r) or _beside_the_math(page, r) or _next_number(page, r) or _wraps(page, r) or _side_by_side(page, r) or _more_facts(page, r) or _section(page, r) or _named(page, r) or _right_without_its_start(page, r) or r["id"] in same or _point_or_thousand(page, r) or _number_before(page, r)) else r for r in readings]
        return {"readings": readings, "facts": facts}

    def facts(self, n: int, readings: list) -> dict:
        page = self.content(n)
        visible = any(g.visible for g in page.glyphs)
        # the same two tests engine/fix.py uses, so the page says early what the report will say at the end
        tagged = "/StructParents" in self.reader.pages[n - 1] or any(g.mcid is not None for g in page.glyphs)
        painted = bool(page.images or page.drawn or page.lines)
        drawings = [] if tagged or page.broken else unread_drawings(page, readings)
        return {"picture": not visible and painted, "blank": not visible and not painted, "tagged": tagged,
                "broken": bool(page.broken), "drawings": drawings,
                "unread": self.unread(n, readings, None if tagged else drawings)}

    def unread(self, n: int, readings: list, drawings) -> list:
        """Spots with no letters in them (unread.py). It is a second look: if it stops, the page is read all the same."""
        try:
            return unread_spots(self.content(n), self.reader.pages[n - 1], readings, drawings)
        except Exception as err:  # noqa: BLE001
            print("Could not look for drawn math on page", n, repr(err))
            return []

    def look(self, n: int, box, readings: list, answers: dict, added: list, style: str = "teacher") -> dict:
        """What is under a box the teacher put on page n (engine/added.py), and where those marks stand, so the page can check."""
        if self._unsure(n, box):
            return {"kind": "nothing", "bbox": None, "why": NOT_SURE, "taken": [], "replaces": [], "text": "", "guess": None,
                    "parts": [], "whole": None, "left": [], "holds": {"glyphs": [-1], "lines": [], "groups": []}, "marks": []}
        out = engine.added.look(self.content(n), self.reader.pages[n - 1], self.reader, box, readings, answers, added, style)
        return {**out, "marks": [self.content(n).glyphs[i].to_contract() for i in out["holds"]["glyphs"]]}

    def phrase(self, kind: str, parts: list, style: str = "teacher") -> str:
        return engine.added.phrase(kind, parts, style)

    def fix(self, readings: list, answers: dict, skip=(), added=()):
        """skip: every page the teacher was told I did not read, so none of them is changed.
        added: the math the teacher pointed at and put into words."""
        for n in set(skip) - self.skip:
            self.skip.add(n)
            self.contents.pop(n, None)
        # words for a spot whose letters nobody can place stay out of the PDF: they are in the web copy
        def closed(n: int) -> bool:
            return not 1 <= n <= self.count or n in self.skip

        apart = [p for p in added if -1 in ((p.get("holds") or {}).get("glyphs") or [])
                 or not closed(p["page"]) and self._unsure(p["page"], p["box"])]
        lost = [r for r in readings if not closed(r["page"]) and self._unsure(r["page"], r["bbox"])]
        kept = {r["id"]: r["page"] for r in lost if answers.get(r["id"])}
        no_words = {r["id"] for r in lost}
        out, report = engine.fix.fix(self.data, [{**r, "status": "cant_tell", "why": NOT_SURE} if r["id"] in no_words else r for r in readings],
                                     {i: words for i, words in answers.items() if i not in no_words}, [p for p in added if p not in apart])
        for n in sorted(set(kept.values()) - set(report["pages_already_tagged"])):
            report["pages_not_fixed"].append({"page": n, "formulas": [i for i, page in kept.items() if page == n], "why": NOT_SURE})
        if apart:
            report["added_skipped"] = report.get("added_skipped", []) + [{"id": p["id"], "why": NOT_SURE} for p in apart]
        return out, report


_open: Session | None = None


def _read_pages(pdf_bytes: bytes, pages=None):
    """Stands in for engine.glyphs.read_pages inside read() and fix(): the open file's pages come from the session."""
    if _open is None or pdf_bytes is not _open.data:
        return _fresh_read_pages(pdf_bytes, pages)
    return [_open.content(n) for n in (pages or range(1, _open.count + 1))]


engine.reader.read_pages = _read_pages
engine.fix.read_pages = _read_pages


_said = StructEditor.said


def _said_of_math(self, elem_ref):
    """The engine looks for a math word ("plus", "over") to tell that a tag already speaks its math. The words of a Formula tag are about its
    math whatever they are: a file I fixed before says "six multiplied by four" there, or what the teacher typed. It is left alone either way."""
    found, node = _said(self, elem_ref), elem_ref
    for _ in range(MAX_UP if found and found[0] == "words" else 0):
        tag = node.get_object()
        if any(str(tag.get(key, "") or "").strip() for key in ("/ActualText", "/Alt")):
            return ("spoken", found[1]) if self.role(tag) == "/Formula" and not re.fullmatch(r"\W*(?:equation|formula|math|image|picture|graphic|object|mathtype)\W*(?:DSMT)?[0-9]*(?:\.\w+)?\W*", found[1], re.I) else found
        node = tag.get("/P")
    return found


StructEditor.said = _said_of_math


_says = engine.fix._says


def _says_of_math(r, page_content, marked, ops, parents, editor, *more):
    """The same for words I wrote around the marks inside a Formula tag of mine: that math has its words, whatever they are."""
    why = _says(r, page_content, marked, ops, parents, editor, *more)
    if why == "tag_has_its_own_words":
        pieces = [marked.pieces[p] for p in {marked.piece_of[page_content.glyphs[g["i"]].op.index] for g in r["glyphs"]} if p >= 0]
        found = [editor.said(parents[p.mcid]) for p in pieces if p.mcid is not None and p.mcid < len(parents)]
        if found and len(found) == len(pieces) and all(f and f[0] == "spoken" for f in found):
            return "already_spoken"
    return why


engine.fix._says = _says_of_math


def open_pdf(data: bytes, name: str = "", skip=()) -> Session:
    global _open
    _open = None      # let go of the last file before parsing the next one
    _open = Session(data, name, skip)
    return _open
