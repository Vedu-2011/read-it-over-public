"""Font decoding for the glyph reader: bytes in a show-operator -> glyph codes, Unicode, widths, boxes.

Only pypdf objects are used, so this runs in Pyodide. Unicode comes from the font's /ToUnicode map first,
then from the font's encoding when the glyph name is a standard one. Anything else gives ch=None:
the engine never guesses a character.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from pypdf.generic import ArrayObject, ContentStream, DictionaryObject, NameObject, StreamObject

from .fontfile import by_number, other_drawing, own_encoding
from .glyphnames import GLYPH_NAMES, STANDARD_ENCODINGS, SYMBOL_ENCODING, raised_or_lowered
from .wordmath import KNOWN as WORD_MATH, drawn as word_math_drawn, unchecked as word_math_unchecked

DEFAULT_ASCENT = 0.75
DEFAULT_DESCENT = -0.25
ASCENT_RANGE = (0.7, 1.3)   # a text font's ascent, em; digits reach about 0.72
DESCENT_FLOOR = -0.6
# One sign with two code points. Anything else on which the font's text map and its own glyph name disagree (the shape
# is an 8, the map says 3; the shape is a root sign, the map says space) is a sign the engine cannot vouch for.
_ONE_SIGN = {"\u2212": "-", "\u2010": "-", "\u2011": "-", "\u2013": "-", "\u00ad": "-", "\u00a0": " ", "\u2009": " ",
             "\u200a": " ", "\u2002": " ", "\u2003": " ", "\u202f": " ", "\u00b5": "\u03bc", "\u2126": "\u03a9",
             "\u2206": "\u0394", "\u2219": "\u00b7", "\u22c5": "\u00b7", "\u2044": "/", "\u2215": "/",
             "\u2019": "'", "\u2018": "'", "\u02c9": "\u00af", "\ufb01": "fi", "\ufb02": "fl", "\ufb00": "ff",
             "\ufb03": "ffi", "\ufb04": "ffl", "\u2223": "|", "\u03d5": "\u03c6"}


@dataclass(frozen=True)
class GlyphCode:
    code: int
    ch: str | None
    width: float          # advance in text-space units (before font size), e.g. 0.556
    is_space: bool        # single-byte code 32 (word spacing applies)
    box: tuple[float, float, float, float] | None  # tight glyph box in text-space units, if known (Type3)


@dataclass
class Font:
    resource: str
    name: str
    kind: str                     # Type0 / Type1 / TrueType / Type3 / MMType1
    two_byte: bool
    widths: dict[int, float]
    default_width: float
    to_unicode: dict[int, str]
    encoding: dict[int, str]      # code -> glyph name (simple fonts)
    ascent: float
    descent: float
    type3_boxes: dict[int, tuple[float, float, float, float]] = field(default_factory=dict)
    has_unicode_map: bool = False
    disputed: frozenset[int] = frozenset()   # codes whose text map and glyph name disagree on a digit or sign
    no_text: bool = False         # a picture font (Wingdings and the like) the viewer supplies: no code is a character
    unfollowed: frozenset[int] = frozenset()  # Type3 codes whose drawing the reader cannot follow (text or a picture)
    turned: bool = False          # a Type3 FontMatrix that turns or mirrors every letter left to right
    math_letters: frozenset[int] = frozenset()  # codes that are one math-style letter (𝑥, 𝒙): a variable, never a word

    def decode(self, data: bytes) -> list[GlyphCode]:
        out: list[GlyphCode] = []
        step = 2 if self.two_byte else 1
        for pos in range(0, len(data) - step + 1, step):
            code = int.from_bytes(data[pos:pos + step], "big")
            out.append(GlyphCode(
                code=code,
                ch=self.unicode_for(code),
                width=self.widths.get(code, self.default_width),
                is_space=(not self.two_byte and code == 32),
                box=self.type3_boxes.get(code),
            ))
        return out

    def unicode_for(self, code: int) -> str | None:
        if self.no_text or code in self.disputed:
            return None
        if code in self.to_unicode:
            text = self.to_unicode[code]
            return text if text else None
        if self.two_byte:
            return None
        glyph_name = self.encoding.get(code)
        if glyph_name is None:
            return None
        return GLYPH_NAMES.get(glyph_name)


# ---------------------------------------------------------------- loading

def load_font(resource: str, font_obj: DictionaryObject) -> Font:
    font_obj = font_obj.get_object()
    subtype = str(font_obj.get("/Subtype", "/Type1"))[1:]
    if subtype == "Type0":
        return _load_type0(resource, font_obj)
    return _load_simple(resource, font_obj, subtype)


def _load_type0(resource: str, font_obj: DictionaryObject) -> Font:
    descendant = font_obj["/DescendantFonts"][0].get_object()
    widths = _parse_cid_widths(descendant.get("/W"))
    default_width = float(descendant.get("/DW", 1000)) / 1000.0
    ascent, descent = _ascent_descent(descendant.get("/FontDescriptor"), 0.001)
    to_unicode = _no_private_marks(_parse_to_unicode(font_obj.get("/ToUnicode")), font_obj, {})
    name = str(font_obj.get("/BaseFont", resource))[1:]
    # Word's equation font: a glyph whose number and drawing match a known Cambria Math glyph is that character, whatever
    # Word's map says (it doubles letters and sometimes names the wrong letter or digit). See engine/wordmath.py.
    drawn = word_math_drawn(name, descendant, set(to_unicode) | set(WORD_MATH)) if to_unicode else {}
    unchecked, slanted = word_math_unchecked(name, descendant, to_unicode, set(drawn), _one_sign)
    to_unicode = {**to_unicode, **{code: _plain_letter(ch) for code, ch in drawn.items()}}
    letters = ((_math_letters(font_obj.get("/ToUnicode")) | slanted) - set(drawn)) | {code for code, ch in drawn.items() if _is_math_letter(ch)}
    encoding = font_obj.get("/Encoding")
    encoding = encoding.get_object() if encoding is not None else None
    return Font(
        resource=resource,
        name=name,
        kind="Type0",
        two_byte=True,
        widths={k: v / 1000.0 for k, v in widths.items()},
        default_width=default_width,
        to_unicode=to_unicode,
        encoding={},
        ascent=ascent,
        descent=descent,
        has_unicode_map=bool(to_unicode),
        disputed=(by_number(descendant, to_unicode, True, _one_sign) | _doubled_math(font_obj.get("/ToUnicode")) | unchecked) - set(drawn),
        math_letters=frozenset(letters),
        # Any other code map (vertical writing, or a map where a code is not its own glyph number) changes where each
        # letter goes and which width it has; the reader only follows the plain one, so it reads nothing in the rest.
        no_text=not (isinstance(encoding, NameObject) and str(encoding) == "/Identity-H"),
    )


def _load_simple(resource: str, font_obj: DictionaryObject, subtype: str) -> Font:
    is_type3 = subtype == "Type3"
    font_matrix = [float(x) for x in font_obj.get("/FontMatrix", [0.001, 0, 0, 0.001, 0, 0])]
    x_scale = font_matrix[0] if is_type3 else 0.001
    first_char = int(font_obj.get("/FirstChar", 0))
    widths = {first_char + i: float(w) * x_scale for i, w in enumerate(font_obj.get("/Widths", []) or [])}
    own = own_encoding(font_obj) if subtype in ("Type1", "MMType1") else None
    encoding = _simple_encoding(font_obj, subtype, own[0] if own else None)
    to_unicode = _no_private_marks(_parse_to_unicode(font_obj.get("/ToUnicode")), font_obj, encoding)
    if is_type3:
        boxes, unfollowed, painting = _type3_boxes(font_obj, encoding, font_matrix)
        ys = [b[1] for b in boxes.values()] + [b[3] for b in boxes.values()]
        ascent = max(ys) if ys else DEFAULT_ASCENT
        descent = min(ys) if ys else DEFAULT_DESCENT
    else:
        boxes, unfollowed, painting = {}, frozenset(), frozenset()
        ascent, descent = _ascent_descent(font_obj.get("/FontDescriptor"), 0.001)
    name = str(font_obj.get("/BaseFont", font_obj.get("/Name", resource)))
    return Font(
        resource=resource,
        name=name[1:] if name.startswith("/") else name,
        kind=subtype,
        two_byte=False,
        widths=widths,
        default_width=0.0 if is_type3 else _missing_width(font_obj),
        to_unicode=to_unicode,
        encoding=encoding,
        ascent=ascent,
        descent=descent,
        type3_boxes=boxes,
        has_unicode_map=bool(to_unicode),
        math_letters=_math_letters(font_obj.get("/ToUnicode")),
        disputed=_disputed(to_unicode, encoding, every=not is_type3 and not _is_embedded(font_obj))
        | _doubled_math(font_obj.get("/ToUnicode"))
        | (_painted_blanks(to_unicode, encoding, painting) if is_type3 else frozenset())
        | (_not_in_the_font(encoding, own, _builtin_encoding(font_obj) is not None) if own else frozenset())
        | (_two_tables(font_obj, own[0]) if own else frozenset())
        | (_other_drawing(font_obj, to_unicode, encoding) if subtype == "TrueType" else frozenset()),
        no_text=not is_type3 and _picture_font(font_obj),
        unfollowed=unfollowed,
        turned=is_type3 and _turning_matrix(font_matrix),
    )


def _painted_blanks(to_unicode: dict[int, str], encoding: dict[int, str], painting: frozenset[int]) -> frozenset[int]:
    """Type3 codes whose drawing and character disagree: a "space" that paints (a white box over a digit, a bar
    through a minus sign), or a "2" whose drawing paints nothing (or is missing). The reader cannot say what shows."""
    out = set()
    for code in set(painting) | set(encoding) | set(to_unicode):
        text = to_unicode[code] if code in to_unicode else GLYPH_NAMES.get(encoding.get(code, ""))
        if text is not None and bool(text.strip()) != (code in painting):
            out.add(code)
    return frozenset(out)


def _not_in_the_font(encoding: dict[int, str], own: tuple[dict[int, str], frozenset[str] | None], symbol: bool) -> frozenset[int]:
    """Codes that name a glyph the embedded font does not have (the viewer draws nothing or an empty box there). A Symbol
    font is read by Symbol's usual table, so there it is the codes for which the font's own table names another sign."""
    table, names = own
    if symbol:
        return frozenset(code for code, name in encoding.items()
                         if GLYPH_NAMES.get(table.get(code, "")) not in (None, GLYPH_NAMES.get(name)))
    if not names:
        return frozenset()
    have = {GLYPH_NAMES.get(n) for n in names}
    return frozenset(code for code, name in encoding.items()
                     if name not in names and (ch := GLYPH_NAMES.get(name)) is not None and ch.strip() and ch not in have)


def _two_tables(font_obj, table: dict[int, str]) -> frozenset[int]:
    """A font marked as plain text whose file names no encoding: some viewers draw by the usual table and not by the one
    inside the font, so a code on which the two differ has no sure reading. (LaTeX marks its fonts as symbols.)"""
    enc = font_obj.get("/Encoding")
    enc = enc.get_object() if enc is not None else None
    named = enc is not None and (not isinstance(enc, DictionaryObject) or "/BaseEncoding" in enc)
    if named or _builtin_encoding(font_obj) is not None or not _flags(font_obj) & 32:
        return frozenset()
    given, code = set(), 0
    for item in (enc.get("/Differences") or []) if enc is not None else []:
        item = item.get_object() if hasattr(item, "get_object") else item
        if isinstance(item, NameObject):
            given.add(code)
            code += 1
        else:
            code = int(item)
    usual = STANDARD_ENCODINGS["StandardEncoding"]
    return frozenset(c for c in set(table) | set(usual)
                     if c not in given and GLYPH_NAMES.get(table.get(c, "")) != GLYPH_NAMES.get(usual.get(c, "")))


def _other_drawing(font_obj, to_unicode: dict[int, str], encoding: dict[int, str]) -> frozenset[int]:
    used = {code: ch for code, name in encoding.items() if (ch := GLYPH_NAMES.get(name)) is not None and ch.strip()}
    named = {code: ch for code, ch in used.items() if code in to_unicode}
    alone = {code: ch for code, ch in used.items() if code not in to_unicode}       # read by its name: nothing else vouches for it
    symbolic = _is_symbolic(font_obj)
    return other_drawing(font_obj, named, symbolic, True, _one_sign) | other_drawing(font_obj, alone, symbolic, False, _one_sign) | \
        by_number(font_obj, {code: ch for code, ch in to_unicode.items() if code not in used}, False, _one_sign)


def _turning_matrix(fm: list[float]) -> bool:
    """True when a Type3 FontMatrix turns the letters or mirrors them left to right. A flip upside down alone (d < 0)
    is how many makers draw their glyphs (top-down coordinates), so it stays allowed; anything else that turns a 6
    into a 9 does not."""
    a, b, c, d = fm[:4]
    return a <= 0 or abs(b) > 1e-9 or abs(c) > 1e-9 or d == 0


def _missing_width(font_obj) -> float:
    """Advance for a code outside the font's /Widths list: the descriptor's /MissingWidth, which is 0 when not given
    (a viewer then prints the next letter on top). Fonts with no /Widths at all (the standard 14) keep half an em."""
    if font_obj.get("/Widths") is None:
        return 0.5
    descriptor = font_obj.get("/FontDescriptor")
    descriptor = descriptor.get_object() if descriptor is not None else {}
    return float(descriptor.get("/MissingWidth", 0) or 0) / 1000.0


def _disputed(to_unicode: dict[int, str], encoding: dict[int, str], every: bool = False) -> frozenset[int]:
    """Codes where the text map and the glyph name name different things (a map that says nothing for a drawn letter
    included), or where the name says a small raised or lowered form and the map the plain one ("two.sups" and "2").
    every: a Symbol or ZapfDingbats font the viewer supplies draws by its encoding alone, so any disagreement counts,
    and a mapped code with no name in the encoding draws something the map cannot vouch for."""
    out = set()
    for code, text in to_unicode.items():
        name = encoding.get(code, "")
        named = GLYPH_NAMES.get(name)
        if named is None:
            if text.strip() and (every or raised_or_lowered(name)):
                out.add(code)
        elif _same_sign(named) != _same_sign(text):
            out.add(code)
    return frozenset(out)


_STANDARD_TEXT = ("Times", "Helvetica", "Courier", "Arial")
_PICTURE_NAMES = re.compile(r"wingding|webding|marlett|bookshelf|mt ?extra|dingbat|zapf", re.I)


def _is_embedded(font_obj) -> bool:
    descriptor = font_obj.get("/FontDescriptor")
    descriptor = descriptor.get_object() if descriptor is not None else {}
    return any(key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3"))


def _picture_font(font_obj) -> bool:
    """A font the file does not carry, whose name or flags say it is pictures, not letters (Wingdings, Webdings).
    The viewer draws its own picture font, so neither the encoding nor a text map says what shows.
    Symbol and ZapfDingbats are handled by their built-in encodings instead."""
    if _is_embedded(font_obj) or _builtin_encoding(font_obj) is not None:
        return False
    name = _base_name(font_obj)
    if _PICTURE_NAMES.search(name):
        return True
    return _is_symbolic(font_obj) and not name.startswith(_STANDARD_TEXT)


def _base_name(font_obj) -> str:
    name = str(font_obj.get("/BaseFont", ""))[1:]
    return name.split("+", 1)[1] if len(name) > 7 and name[6] == "+" else name


# Mathematical Pi numbers its signs. Only the ones checked against a printed page are here.
_MATH_PI = {"H11003": "\u00d7"}


def _no_private_marks(to_unicode: dict[int, str], font_obj, encoding: dict[int, str]) -> dict[int, str]:
    """Some makers map a sign to a private mark that means nothing outside their font. Two kinds say what they are: Word
    puts the Symbol font's code after F0 (F03D is Symbol's 3D, an equals sign), and Mathematical Pi names its signs by
    number. A non-breaking hyphen is a hyphen."""
    name, out = _base_name(font_obj), dict(to_unicode)
    for code, text in to_unicode.items():
        if text == "\u2011":
            out[code] = "-"
        elif len(text) == 1 and "\uf020" <= text <= "\uf0ff" and name.startswith("Symbol"):
            out[code] = GLYPH_NAMES.get(SYMBOL_ENCODING.get(ord(text) - 0xF000, "")) or text
        elif len(text) == 1 and "\ue000" <= text <= "\uf8ff" and "MathematicalPi" in name:
            out[code] = _MATH_PI.get(encoding.get(code, ""), text)
    return out


def _one_sign(a: str, b: str) -> bool:
    return _same_sign(_upright(a)) == _same_sign(_upright(b))


def _upright(text: str) -> str:
    """Math fonts have slanted and bold letters with code points of their own; to a reader each is the plain letter."""
    if len(text) == 1 and ("\U0001d400" <= text <= "\U0001d7ff" or text == "\u210e"):
        return unicodedata.normalize("NFKC", text)
    return text


def _same_sign(text: str) -> str:
    # No Unicode folding here: a superscript two named "twosuperior" whose map says "2" must stay a disagreement.
    return _ONE_SIGN.get(text, text)


def _ascent_descent(descriptor, scale: float) -> tuple[float, float]:
    if descriptor is None:
        return DEFAULT_ASCENT, DEFAULT_DESCENT
    descriptor = descriptor.get_object()
    ascent = float(descriptor.get("/Ascent", 0) or 0) * scale
    descent = float(descriptor.get("/Descent", 0) or 0) * scale
    if ascent <= 0 and "/FontBBox" in descriptor:
        bbox = [float(v) for v in descriptor["/FontBBox"]]
        ascent, descent = bbox[3] * scale, bbox[1] * scale
    if descent >= 0:
        descent = DEFAULT_DESCENT if descent == 0 else -descent
    # The box decides what a clip or a white box hides, so a font that claims its letters sit far below the baseline
    # or end below the height of a digit is not believed.
    if not ASCENT_RANGE[0] <= ascent <= ASCENT_RANGE[1]:
        ascent = DEFAULT_ASCENT
    if descent < DESCENT_FLOOR:
        descent = DEFAULT_DESCENT
    return ascent, descent


def _simple_encoding(font_obj: DictionaryObject, subtype: str, own: dict[int, str] | None = None) -> dict[int, str]:
    """Code -> glyph name. own: the table inside the embedded font file, which counts wherever the PDF names none."""
    enc = font_obj.get("/Encoding")
    base: dict[int, str] = {}
    differences = None
    builtin = _builtin_encoding(font_obj)
    if enc is not None:
        enc = enc.get_object()
        if isinstance(enc, DictionaryObject):
            base_name = str(enc.get("/BaseEncoding", ""))[1:]
            base = dict(STANDARD_ENCODINGS.get(base_name, {})) if base_name or builtin is None else dict(builtin)
            if not base_name and builtin is None and own is not None:
                base = dict(own)
            differences = enc.get("/Differences")
        else:
            base_name = str(enc)[1:]
            base = dict(STANDARD_ENCODINGS.get(base_name, {}))
        if builtin is not None and base_name:
            base = _agree(base, builtin)
    elif builtin is not None:
        base = dict(builtin)
    elif own is not None:
        base = dict(own)
    elif subtype in ("Type1", "TrueType", "MMType1") and (not _is_symbolic(font_obj) or not _is_embedded(font_obj)):
        base = dict(STANDARD_ENCODINGS["StandardEncoding"])   # a font the viewer supplies draws by its own encoding
    if differences:
        # Symbol or ZapfDingbats the viewer supplies has only its own glyphs: a name it lacks draws something else
        # and a text font the viewer supplies has only the usual Latin glyphs
        known = None if _is_embedded(font_obj) or subtype == "Type3" else \
            set(builtin.values()) if builtin is not None else _LATIN_NAMES
        code = 0
        for item in differences:
            item = item.get_object() if hasattr(item, "get_object") else item
            if isinstance(item, (int, float)) and not isinstance(item, bool):
                code = int(item)
            else:
                if known is None or str(item)[1:] in known:
                    base[code] = str(item)[1:]
                else:
                    base.pop(code, None)
                code += 1
    return base


_LATIN_CHARS = frozenset(GLYPH_NAMES.get(name) for enc in STANDARD_ENCODINGS.values() for name in enc.values())


class _LatinNames:
    """The glyph names a text font the viewer supplies has: plain standard names for the usual Latin characters.
    A made-up form (twooldstyle, uni0032, two.alt) may not exist in it, so the viewer draws something else."""
    def __contains__(self, name: str) -> bool:
        return "." not in name and not re.fullmatch(r"uni[0-9A-Fa-f]{4}|u[0-9A-Fa-f]{4,6}", name) \
            and GLYPH_NAMES.get(name) in _LATIN_CHARS


_LATIN_NAMES = _LatinNames()


def _agree(named: dict[int, str], builtin: dict[int, str]) -> dict[int, str]:
    """Symbol and ZapfDingbats keep their own encoding whatever the file names (viewers ignore a named one), so a
    code from the named encoding is kept only where both give the same character: digits, + and = in Symbol."""
    out = {}
    for code, name in named.items():
        a, b = GLYPH_NAMES.get(name), GLYPH_NAMES.get(builtin.get(code, ""))
        if a is not None and b is not None and _same_sign(a) == _same_sign(b):
            out[code] = name
    return out


def _builtin_encoding(font_obj: DictionaryObject) -> dict[int, str] | None:
    """Symbol and ZapfDingbats carry their own encoding, used when the PDF names none. Symbol's p is \u03c0, so
    StandardEncoding would read it as a Latin p. ZapfDingbats has no math: its codes stay unknown."""
    name = str(font_obj.get("/BaseFont", ""))[1:]
    name = name.split("+", 1)[1] if len(name) > 7 and name[6] == "+" else name
    if name.startswith("Symbol"):
        return SYMBOL_ENCODING
    if name.startswith(("ZapfDingbats", "Dingbats")):
        return {}
    return None


def _flags(font_obj: DictionaryObject) -> int:
    descriptor = font_obj.get("/FontDescriptor")
    return 0 if descriptor is None else int(descriptor.get_object().get("/Flags", 0) or 0)


def _is_symbolic(font_obj: DictionaryObject) -> bool:
    return _flags(font_obj) & 36 == 4


def _parse_cid_widths(w_array) -> dict[int, float]:
    widths: dict[int, float] = {}
    if w_array is None:
        return widths
    items = list(w_array.get_object())
    i = 0
    while i < len(items):
        first = int(items[i])
        nxt = items[i + 1].get_object() if hasattr(items[i + 1], "get_object") else items[i + 1]
        if isinstance(nxt, (list, ArrayObject)):
            for j, w in enumerate(nxt):
                widths[first + j] = float(w)
            i += 2
        else:
            last, w = int(nxt), float(items[i + 2])
            for cid in range(first, last + 1):
                widths[cid] = w
            i += 3
    return widths


_HEX = re.compile(rb"<([0-9A-Fa-f\s]*)>")


def _hex_to_int(token: bytes) -> int:
    return int(re.sub(rb"\s", b"", token) or b"0", 16)


def _utf16(token: bytes) -> str:
    return _plain_letter(_styled(token))


def _styled(token: bytes) -> str:
    """The text a map entry gives, math letters still in their own style."""
    raw = bytes.fromhex(re.sub(rb"\s", b"", token).decode("ascii"))
    if len(raw) == 4 and 0xDC <= raw[0] <= 0xDF and 0xD8 <= raw[2] <= 0xDB:
        # Some real files (New York's 2023 tests) store the two halves of a math letter the wrong way round, so every
        # x and y reads as nothing. The halves say which one goes first, so the letter can be put back safely.
        raw = raw[2:] + raw[:2]
    try:
        return raw.decode("utf-16-be")
    except UnicodeDecodeError:
        return ""


def _doubled_math(stream_ref) -> frozenset[int]:
    """Codes whose map entry is two or more math letters ("𝑝𝑝", "ℎℎ", "𝑥𝑦"). Word writes its equation letters twice, and
    the pair is not even always the drawn letter (in one file the drawn b of "2ab" says "𝑎𝑎"), so such a code has no
    reading. Single entries and ranges both count."""
    return frozenset(code for code, text in _parse_to_unicode(stream_ref, _styled).items()
                     if len(text) >= 2 and all(_plain_letter(c) != c for c in text))


def _is_math_letter(text: str) -> bool:
    """One math italic, bold or script letter (𝑥, 𝒚, ℎ), not a digit: an equation's variable."""
    return len(text) == 1 and ("\U0001d400" <= text <= "\U0001d7ff" or text in "\u210e\u2113") and \
        unicodedata.normalize("NFKC", text).isalpha()


def _math_letters(stream_ref) -> frozenset[int]:
    """Codes whose map entry is exactly one math-style letter. Word and LaTeX write an equation's variables that way;
    plain words and units are written as plain letters. Doubled entries ("𝑝𝑝") are not one letter and are left out."""
    return frozenset(code for code, text in _parse_to_unicode(stream_ref, _styled).items() if _is_math_letter(text))


def _plain_letter(text: str) -> str:
    """Math italic, bold or script letters and digits as ordinary ones: the letter is what gets said, not its style."""
    return "".join(unicodedata.normalize("NFKC", c) if "\U0001d400" <= c <= "\U0001d7ff" or c in "\u210e\u2113" else c
                   for c in text)


def _parse_to_unicode(stream_ref, decode=_utf16) -> dict[int, str]:
    if stream_ref is None:
        return {}
    stream = stream_ref.get_object()
    if not isinstance(stream, StreamObject):
        return {}
    data = stream.get_data()
    out: dict[int, str] = {}
    for block in re.findall(rb"beginbfchar(.*?)endbfchar", data, re.S):
        tokens = _HEX.findall(block)
        for src, dst in zip(tokens[0::2], tokens[1::2]):
            out[_hex_to_int(src)] = decode(dst)
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
        for line in re.finditer(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f\s]*>|\[[^\]]*\])", block):
            lo, hi, dst = _hex_to_int(line.group(1)), _hex_to_int(line.group(2)), line.group(3)
            if dst.startswith(b"["):
                for k, tok in enumerate(_HEX.findall(dst)):
                    out[lo + k] = decode(tok)
            else:
                base = decode(dst[1:-1])
                if not base:
                    continue
                for k in range(hi - lo + 1):
                    out[lo + k] = base[:-1] + chr(ord(base[-1]) + k)
    return out


def _type3_boxes(font_obj, encoding: dict[int, str], fm: list[float]
                 ) -> tuple[dict[int, tuple[float, float, float, float]], frozenset[int], frozenset[int]]:
    """Tight glyph boxes, mapped through the FontMatrix: where the CharProc's own drawing puts ink, or the box its d1
    operator claims when the drawing cannot be followed (a picture inside the glyph). The d1 box is only a promise:
    a file can claim a full-size digit and draw a small raised one."""
    procs = font_obj.get("/CharProcs")
    if procs is None:
        return {}, frozenset(), frozenset()
    procs = procs.get_object()
    boxes: dict[int, tuple[float, float, float, float]] = {}
    unfollowed: set[int] = set()
    painting: set[int] = set()
    for code, glyph_name in encoding.items():
        proc = procs.get("/" + glyph_name)
        if proc is None:
            continue
        proc = proc.get_object()
        ink_box = _proc_ink(proc)
        if ink_box == UNFOLLOWED:
            unfollowed.add(code)
        if ink_box is not None:
            painting.add(code)
        if isinstance(ink_box, tuple):
            llx, lly, urx, ury = ink_box
        else:
            head = proc.get_data()[:200]
            match = re.search(rb"([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+d1", head)
            if not match:
                continue
            _, _, llx, lly, urx, ury = (float(v) for v in match.groups())
        corners = [(llx, lly), (urx, lly), (llx, ury), (urx, ury)]
        xs = [fm[0] * x + fm[2] * y + fm[4] for x, y in corners]
        ys = [fm[1] * x + fm[3] * y + fm[5] for x, y in corners]
        boxes[code] = (min(xs), min(ys), max(xs), max(ys))
    return boxes, frozenset(unfollowed), frozenset(painting)


_PATH_POINTS = {b"m": 2, b"l": 2, b"c": 6, b"v": 4, b"y": 4}
_PAINT = {b"f", b"F", b"f*", b"S", b"s", b"B", b"B*", b"b", b"b*"}
# A colour or a clip inside a glyph's drawing can make it paint white or nothing, so those are not followed either.
_HARMLESS = {b"d0", b"d1", b"w", b"J", b"j", b"M", b"d", b"ri", b"i", b"gs", b"h", b"BMC", b"BDC", b"EMC"}


UNFOLLOWED = "unfollowed"


def _proc_ink(proc) -> tuple[float, float, float, float] | str | None:
    """The box around every point a Type3 glyph's painted paths pass through, in glyph space. UNFOLLOWED when the
    glyph draws a picture, text or anything else the walk does not follow; None when it draws nothing."""
    try:
        ops = ContentStream(proc, None).operations
    except Exception:  # noqa: BLE001 (a drawing pypdf cannot parse cannot be followed)
        return UNFOLLOWED
    ctm, stack, path, xs, ys = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), [], [], [], []
    try:
        for operands, op in ops:
            if op == b"q":
                stack.append(ctm)
            elif op == b"Q":
                ctm = stack.pop() if stack else ctm
            elif op == b"cm":
                a, b, c, d, e, f = (float(v) for v in operands)
                A, B, C, D, E, F = ctm
                ctm = (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F)
            elif op in _PATH_POINTS:
                vals = [float(v) for v in operands]
                path += [_apply(ctm, vals[k], vals[k + 1]) for k in range(0, len(vals) - 1, 2)]
            elif op == b"re":
                x, y, w, h = (float(v) for v in operands)
                path += [_apply(ctm, x, y), _apply(ctm, x + w, y + h), _apply(ctm, x + w, y), _apply(ctm, x, y + h)]
            elif op in _PAINT or op == b"n":
                if op != b"n":
                    xs += [p[0] for p in path]
                    ys += [p[1] for p in path]
                path = []
            elif op not in _HARMLESS:
                return UNFOLLOWED
    except (TypeError, ValueError, IndexError):
        return UNFOLLOWED
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def _apply(m, x: float, y: float) -> tuple[float, float]:
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]
