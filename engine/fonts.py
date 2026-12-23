"""Font decoding for the glyph reader: bytes in a show-operator -> glyph codes, Unicode, widths, boxes.

Only pypdf objects are used, so this runs in Pyodide. Unicode comes from the font's /ToUnicode map first,
then from the font's encoding when the glyph name is a standard one. Anything else gives ch=None:
the engine never guesses a character.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from pypdf.generic import ArrayObject, DictionaryObject, StreamObject

from .glyphnames import GLYPH_NAMES, STANDARD_ENCODINGS, SYMBOL_ENCODING

DEFAULT_ASCENT = 0.75
DEFAULT_DESCENT = -0.25
# Digits and signs whose meaning changes a number or a sum. When the font's text map and its own glyph name
# disagree on one of these (the shape is an 8, the map says 3), the engine cannot know which is drawn.
CHECKED_CHARS = frozenset("0123456789+-=<>().,/%\u2212\u00d7\u00f7")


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
        if code in self.disputed:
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
    to_unicode = _parse_to_unicode(font_obj.get("/ToUnicode"))
    return Font(
        resource=resource,
        name=str(font_obj.get("/BaseFont", resource))[1:],
        kind="Type0",
        two_byte=True,
        widths={k: v / 1000.0 for k, v in widths.items()},
        default_width=default_width,
        to_unicode=to_unicode,
        encoding={},
        ascent=ascent,
        descent=descent,
        has_unicode_map=bool(to_unicode),
    )


def _load_simple(resource: str, font_obj: DictionaryObject, subtype: str) -> Font:
    is_type3 = subtype == "Type3"
    font_matrix = [float(x) for x in font_obj.get("/FontMatrix", [0.001, 0, 0, 0.001, 0, 0])]
    x_scale = font_matrix[0] if is_type3 else 0.001
    first_char = int(font_obj.get("/FirstChar", 0))
    widths = {first_char + i: float(w) * x_scale for i, w in enumerate(font_obj.get("/Widths", []) or [])}
    encoding = _simple_encoding(font_obj, subtype)
    to_unicode = _parse_to_unicode(font_obj.get("/ToUnicode"))
    if is_type3:
        boxes = _type3_boxes(font_obj, encoding, font_matrix)
        ys = [b[1] for b in boxes.values()] + [b[3] for b in boxes.values()]
        ascent = max(ys) if ys else DEFAULT_ASCENT
        descent = min(ys) if ys else DEFAULT_DESCENT
    else:
        boxes = {}
        ascent, descent = _ascent_descent(font_obj.get("/FontDescriptor"), 0.001)
    name = str(font_obj.get("/BaseFont", font_obj.get("/Name", resource)))
    return Font(
        resource=resource,
        name=name[1:] if name.startswith("/") else name,
        kind=subtype,
        two_byte=False,
        widths=widths,
        default_width=0.0 if is_type3 else 0.5,
        to_unicode=to_unicode,
        encoding=encoding,
        ascent=ascent,
        descent=descent,
        type3_boxes=boxes,
        has_unicode_map=bool(to_unicode),
        disputed=_disputed(to_unicode, encoding),
    )


def _disputed(to_unicode: dict[int, str], encoding: dict[int, str]) -> frozenset[int]:
    """Codes where the text map and the glyph name name different things and one of them is a digit or sign.
    On the 34 real files this never happens; the 15 disagreements there are letters, spaces and private marks."""
    out = set()
    for code, text in to_unicode.items():
        named = GLYPH_NAMES.get(encoding.get(code, ""))
        if named is None:
            continue
        a, b = _same_sign(named), _same_sign(text)
        if a != b and (a in CHECKED_CHARS or b in CHECKED_CHARS):
            out.add(code)
    return frozenset(out)


def _same_sign(text: str) -> str:
    # No Unicode folding here: a superscript two named "twosuperior" whose map says "2" must stay a disagreement.
    return "-" if text in ("\u2212", "\u2010", "\u2013") else text


def _ascent_descent(descriptor, scale: float) -> tuple[float, float]:
    if descriptor is None:
        return DEFAULT_ASCENT, DEFAULT_DESCENT
    descriptor = descriptor.get_object()
    ascent = float(descriptor.get("/Ascent", 0) or 0) * scale
    descent = float(descriptor.get("/Descent", 0) or 0) * scale
    if ascent <= 0 and "/FontBBox" in descriptor:
        bbox = [float(v) for v in descriptor["/FontBBox"]]
        ascent, descent = bbox[3] * scale, bbox[1] * scale
    if ascent <= 0:
        ascent = DEFAULT_ASCENT
    if descent >= 0:
        descent = DEFAULT_DESCENT if descent == 0 else -descent
    return ascent, descent


def _simple_encoding(font_obj: DictionaryObject, subtype: str) -> dict[int, str]:
    enc = font_obj.get("/Encoding")
    base: dict[int, str] = {}
    differences = None
    builtin = _builtin_encoding(font_obj)
    if enc is not None:
        enc = enc.get_object()
        if isinstance(enc, DictionaryObject):
            base_name = str(enc.get("/BaseEncoding", ""))[1:]
            base = dict(STANDARD_ENCODINGS.get(base_name, {})) if base_name or builtin is None else dict(builtin)
            differences = enc.get("/Differences")
        else:
            base = dict(STANDARD_ENCODINGS.get(str(enc)[1:], {}))
    elif builtin is not None:
        base = dict(builtin)
    elif subtype in ("Type1", "TrueType", "MMType1") and not _is_symbolic(font_obj):
        base = dict(STANDARD_ENCODINGS["StandardEncoding"])
    if differences:
        code = 0
        for item in differences:
            item = item.get_object() if hasattr(item, "get_object") else item
            if isinstance(item, (int, float)) and not isinstance(item, bool):
                code = int(item)
            else:
                base[code] = str(item)[1:]
                code += 1
    return base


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


def _is_symbolic(font_obj: DictionaryObject) -> bool:
    descriptor = font_obj.get("/FontDescriptor")
    if descriptor is None:
        return False
    flags = int(descriptor.get_object().get("/Flags", 0) or 0)
    return bool(flags & 4) and not bool(flags & 32)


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
    raw = bytes.fromhex(re.sub(rb"\s", b"", token).decode("ascii"))
    if len(raw) == 4 and 0xDC <= raw[0] <= 0xDF and 0xD8 <= raw[2] <= 0xDB:
        # Some real files (New York's 2023 tests) store the two halves of a math letter the wrong way round, so every
        # x and y reads as nothing. The halves say which one goes first, so the letter can be put back safely.
        raw = raw[2:] + raw[:2]
    try:
        return _plain_letter(raw.decode("utf-16-be"))
    except UnicodeDecodeError:
        return ""


def _plain_letter(text: str) -> str:
    """Math italic, bold or script letters and digits as ordinary ones: the letter is what gets said, not its style."""
    return "".join(unicodedata.normalize("NFKC", c) if "\U0001d400" <= c <= "\U0001d7ff" or c in "\u210e\u2113" else c
                   for c in text)


def _parse_to_unicode(stream_ref) -> dict[int, str]:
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
            out[_hex_to_int(src)] = _utf16(dst)
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
        for line in re.finditer(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f\s]*>|\[[^\]]*\])", block):
            lo, hi, dst = _hex_to_int(line.group(1)), _hex_to_int(line.group(2)), line.group(3)
            if dst.startswith(b"["):
                for k, tok in enumerate(_HEX.findall(dst)):
                    out[lo + k] = _utf16(tok)
            else:
                base = _utf16(dst[1:-1])
                if not base:
                    continue
                for k in range(hi - lo + 1):
                    out[lo + k] = base[:-1] + chr(ord(base[-1]) + k)
    return out


def _type3_boxes(font_obj, encoding: dict[int, str], fm: list[float]) -> dict[int, tuple[float, float, float, float]]:
    """Tight glyph boxes from each CharProc's d1 operator, mapped through the FontMatrix."""
    procs = font_obj.get("/CharProcs")
    if procs is None:
        return {}
    procs = procs.get_object()
    boxes: dict[int, tuple[float, float, float, float]] = {}
    for code, glyph_name in encoding.items():
        proc = procs.get("/" + glyph_name)
        if proc is None:
            continue
        head = proc.get_object().get_data()[:200]
        match = re.search(rb"([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+d1", head)
        if not match:
            continue
        _, _, llx, lly, urx, ury = (float(v) for v in match.groups())
        corners = [(llx, lly), (urx, lly), (llx, ury), (urx, ury)]
        xs = [fm[0] * x + fm[2] * y + fm[4] for x, y in corners]
        ys = [fm[1] * x + fm[3] * y + fm[5] for x, y in corners]
        boxes[code] = (min(xs), min(ys), max(xs), max(ys))
    return boxes
