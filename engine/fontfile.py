"""What an embedded font says about itself: which code draws which glyph name.

Many LaTeX worksheets name no encoding in the PDF, because the font file inside carries its own. Without it every such
glyph is unknown. Only the tables are read (never the drawings), and anything odd gives None: the engine never guesses.
Two formats: the compact one (CFF, /FontFile3 with /Type1C) and the old one (/FontFile, whose first part is plain text).
"""
from __future__ import annotations

import re

from .glyphnames import GLYPH_NAMES, STANDARD_ENCODINGS

# The first 229 standard names of a compact font (Adobe Technical Note 5176, Appendix A) and the joined letters. The others are
# old-style and small raised forms, which are left unknown on purpose.
JOINED = {266: "ff", 267: "ffi", 268: "ffl"}
STANDARD_NAMES = """.notdef space exclam quotedbl numbersign dollar percent ampersand quoteright parenleft parenright
asterisk plus comma hyphen period slash zero one two three four five six seven eight nine colon semicolon less equal greater
question at A B C D E F G H I J K L M N O P Q R S T U V W X Y Z bracketleft backslash bracketright asciicircum underscore
quoteleft a b c d e f g h i j k l m n o p q r s t u v w x y z braceleft bar braceright asciitilde exclamdown cent sterling
fraction yen florin section currency quotesingle quotedblleft guillemotleft guilsinglleft guilsinglright fi fl endash dagger
daggerdbl periodcentered paragraph bullet quotesinglbase quotedblbase quotedblright guillemotright ellipsis perthousand
questiondown grave acute circumflex tilde macron breve dotaccent dieresis ring cedilla hungarumlaut ogonek caron emdash AE
ordfeminine Lslash Oslash OE ordmasculine ae dotlessi lslash oslash oe germandbls onesuperior logicalnot mu trademark Eth
onehalf plusminus Thorn onequarter divide brokenbar degree thorn threequarters twosuperior registered minus eth multiply
threesuperior copyright Aacute Acircumflex Adieresis Agrave Aring Atilde Ccedilla Eacute Ecircumflex Edieresis Egrave Iacute
Icircumflex Idieresis Igrave Ntilde Oacute Ocircumflex Odieresis Ograve Otilde Scaron Uacute Ucircumflex Udieresis Ugrave
Yacute Ydieresis Zcaron aacute acircumflex adieresis agrave aring atilde ccedilla eacute ecircumflex edieresis egrave iacute
icircumflex idieresis igrave ntilde oacute ocircumflex odieresis ograve otilde scaron uacute ucircumflex udieresis ugrave
yacute ydieresis zcaron""".split()
OTHER_STANDARD = 391      # numbers from here on are names spelled out in the font itself


def own_encoding(font_obj) -> tuple[dict[int, str], frozenset[str] | None] | None:
    """(code -> glyph name, every glyph name in the font or None when not known), or None when there is no such table."""
    descriptor = font_obj.get("/FontDescriptor")
    descriptor = descriptor.get_object() if descriptor is not None else {}
    try:
        if "/FontFile3" in descriptor:
            stream = descriptor["/FontFile3"].get_object()
            return _compact(stream.get_data()) if stream.get("/Subtype") == "/Type1C" else None
        if "/FontFile" in descriptor:
            table = _plain_text(descriptor["/FontFile"].get_object().get_data())
            return None if table is None else (table, None)
    except Exception:         # a broken font file: it says nothing
        return None
    return None


def _plain_text(data: bytes) -> dict[int, str] | None:
    head = data[:data.find(b"eexec")] if b"eexec" in data else b""
    head = re.sub(rb"%[^\r\n]*", b"", head)
    at = head.find(b"/Encoding")
    if at < 0 or head.count(b"/Encoding") != 1:
        return None
    body = head[at + len(b"/Encoding"):]
    if re.match(rb"\s+StandardEncoding\s+def", body):
        return dict(STANDARD_ENCODINGS["StandardEncoding"])
    end = re.search(rb"\b(readonly\s+)?def\b", body[(m.end() if (m := re.search(rb"\bfor\b", body)) else 0):])
    if end is None:
        return None
    body = body[:(m.end() if m else 0) + end.start()]
    puts = re.findall(rb"\bdup\s+(\d+)\s*/([^\s/()<>\[\]{}%]+)\s+put\b", body)
    if not puts or len(puts) != len(re.findall(rb"\bput\b", re.sub(rb"\{[^}]*\}|index exch /\.notdef put", b"", body))):
        return None                                                    # a code written some other way
    return {int(code): name.decode("latin-1") for code, name in puts if name != b".notdef" and int(code) < 256}


def _compact(data: bytes) -> tuple[dict[int, str], frozenset[str]] | None:
    _names, at = _index(data, data[2])
    tops, at = _index(data, at)
    strings, _ = _index(data, at)
    if len(tops) != 1:
        return None
    top = _dict(tops[0])
    if (12, 30) in top:                                                # letters by number, not by name
        return None
    count = int.from_bytes(data[(p := int(top[17][0])):p + 2], "big")
    names = [_name(sid, strings) for sid in _charset(data, int(top.get(15, [0])[0]), count)]
    if len(names) != count:
        return None
    where = int(top.get(16, [0])[0])
    if where == 0:
        return dict(STANDARD_ENCODINGS["StandardEncoding"]), frozenset(n for n in names if n)
    if where == 1:
        return None                                                    # the expert encoding: old-style and small raised forms
    table = {code: names[g] for code, g in _codes(data, where) if g < count}
    form = data[where]
    if form & 0x80:
        p = _codes_end(data, where)
        for k in range(data[p]):
            q = p + 1 + 3 * k
            table[data[q]] = _name(int.from_bytes(data[q + 1:q + 3], "big"), strings)
    return {c: n for c, n in table.items() if n and n != ".notdef"}, frozenset(n for n in names if n)


def _index(data: bytes, at: int) -> tuple[list[bytes], int]:
    n = int.from_bytes(data[at:at + 2], "big")
    if n == 0:
        return [], at + 2
    size = data[at + 2]
    if not 1 <= size <= 4:
        raise ValueError("offset size")
    ends = [int.from_bytes(data[at + 3 + size * k:at + 3 + size * (k + 1)], "big") for k in range(n + 1)]
    base = at + 2 + size * (n + 1)
    if ends != sorted(ends) or base + ends[-1] > len(data):
        raise ValueError("index out of order")
    return [data[base + a:base + b] for a, b in zip(ends, ends[1:])], base + ends[-1]


def _dict(data: bytes) -> dict:
    out, stack, k = {}, [], 0
    while k < len(data):
        b = data[k]
        k += 1
        if b == 12:
            out[(12, data[k])], stack = stack, []
            k += 1
        elif b <= 21:
            out[b], stack = stack, []
        elif b == 28:
            stack.append(int.from_bytes(data[k:k + 2], "big", signed=True))
            k += 2
        elif b == 29:
            stack.append(int.from_bytes(data[k:k + 4], "big", signed=True))
            k += 4
        elif b == 30:                                                  # a decimal number: none of the entries used here
            while data[k] & 0x0F != 0x0F:
                k += 1
            k += 1
            stack.append(0)
        elif 32 <= b <= 246:
            stack.append(b - 139)
        elif 247 <= b <= 250:
            stack.append((b - 247) * 256 + data[k] + 108)
            k += 1
        elif 251 <= b <= 254:
            stack.append(-(b - 251) * 256 - data[k] - 108)
            k += 1
        else:
            raise ValueError("operand")
    return out


def _name(sid: int, strings: list[bytes]) -> str | None:
    if sid < len(STANDARD_NAMES):
        return STANDARD_NAMES[sid]
    if sid < OTHER_STANDARD:
        return JOINED.get(sid, f"unknown.sid{sid}")
    return strings[sid - OTHER_STANDARD].decode("latin-1")


def _charset(data: bytes, at: int, count: int) -> list[int]:
    if at == 0:
        return list(range(min(count, len(STANDARD_NAMES))))
    if at in (1, 2):
        raise ValueError("expert letters")
    form, p, out = data[at], at + 1, [0]
    if form == 0:
        return out + [int.from_bytes(data[p + 2 * k:p + 2 * k + 2], "big") for k in range(count - 1)]
    more = {1: 1, 2: 2}[form]
    while len(out) < count:
        first, left = int.from_bytes(data[p:p + 2], "big"), int.from_bytes(data[p + 2:p + 2 + more], "big")
        out += range(first, first + left + 1)
        p += 2 + more
    return out[:count]


def _codes(data: bytes, at: int) -> list[tuple[int, int]]:
    form, n = data[at] & 0x7F, data[at + 1]
    if form == 0:
        return [(data[at + 2 + k], k + 1) for k in range(n)]
    if form != 1:
        raise ValueError("encoding form")
    out, g = [], 1
    for k in range(n):
        first, left = data[at + 2 + 2 * k], data[at + 3 + 2 * k]
        out += [(first + j, g + j) for j in range(left + 1)]
        g += left + 1
    return out


def _codes_end(data: bytes, at: int) -> int:
    return at + 2 + data[at + 1] * (1 if data[at] & 0x7F == 0 else 2)


# TrueType. The file has its own tables from a code (or a character) to a drawing, and often the drawing's name.
WINDOWS_ORDER = 29      # in the common Windows fonts, drawing number = character code - 29 all through plain ASCII


def other_drawing(font_obj, chars: dict[int, str], symbolic: bool, mapped: bool, same) -> frozenset[int]:
    """Codes of an embedded TrueType font whose drawing is not known to be the character the PDF's encoding says.
    Three signs: the font's tables lead to two different drawings, the drawing's own name is another character, or
    (when the PDF has no text map) nothing in the font says what the drawing is. same(a, b): the two texts are one sign."""
    descriptor = font_obj.get("/FontDescriptor")
    descriptor = descriptor.get_object() if descriptor is not None else {}
    if "/FontFile2" not in descriptor or not chars:
        return frozenset()
    try:
        data = descriptor["/FontFile2"].get_object().get_data()
        tables = _tables(data)
        maps = _code_maps(tables.get(b"cmap", b""))
        names = _drawing_names(tables.get(b"post", b""))
    except Exception:                  # a broken font file says nothing: with no text map either, nothing vouches for it
        return frozenset() if mapped else frozenset(chars)
    by_char = [m for (platform, form), m in maps.items() if platform == 0 or (platform, form) in ((3, 1), (3, 10))]
    out = set()
    for code, ch in chars.items():
        if len(ch) != 1:
            continue
        found = {_drawing(m, ord(ch)) for m in by_char}
        if (3, 0) in maps:
            found.add(_drawing(maps[3, 0], 0xF000 + code) or _drawing(maps[3, 0], code))
        if (1, 0) in maps:
            try:
                at = code if symbolic else ch.encode("mac_roman")[0]
            except UnicodeEncodeError:
                at = -1
            if at >= 0 and (at < 127 or not by_char):
                found.add(_drawing(maps[1, 0], at))
        found.discard(0)
        name = GLYPH_NAMES.get(names.get(min(found), "")) if found else None
        if len(found) > 1 or (name is not None and not same(name, ch)):
            out.add(code)
        elif not found:                # no drawing at all: the viewer shows an empty box or nothing
            if maps or not mapped:
                out.add(code)
        elif name is None and not by_char and not mapped and min(found) != code - WINDOWS_ORDER:
            out.add(code)
    return frozenset(out)


def _tables(data: bytes) -> dict[bytes, bytes]:
    out = {}
    for k in range(int.from_bytes(data[4:6], "big")):
        row = data[12 + 16 * k:28 + 16 * k]
        at, size = int.from_bytes(row[8:12], "big"), int.from_bytes(row[12:16], "big")
        out[row[:4]] = data[at:at + size]
    return out


def _code_maps(cmap: bytes) -> dict[tuple[int, int], bytes]:
    out = {}
    for k in range(int.from_bytes(cmap[2:4], "big")):
        row = cmap[4 + 8 * k:12 + 8 * k]
        out[int.from_bytes(row[:2], "big"), int.from_bytes(row[2:4], "big")] = cmap[int.from_bytes(row[4:8], "big"):]
    return out


def _drawing(table: bytes, code: int) -> int:
    """The drawing number for one code (0: none). Table forms 0, 4, 6 and 12."""
    def two(at: int) -> int:
        return int.from_bytes(table[at:at + 2], "big")

    def four(at: int) -> int:
        return int.from_bytes(table[at:at + 4], "big")

    form = two(0)
    if form == 0:
        return table[6 + code] if 0 <= code < 256 and 6 + code < len(table) else 0
    if form == 6:
        return two(10 + 2 * (code - two(6))) if 0 <= code - two(6) < two(8) else 0
    if form == 12:
        for k in range(min(four(12), 65536)):
            first, last = four(16 + 12 * k), four(20 + 12 * k)
            if first <= code <= last:
                return four(24 + 12 * k) + code - first
        return 0
    if form != 4 or code > 0xFFFF:
        return 0
    size = two(6)                      # twice the number of ranges
    for k in range(0, size, 2):
        if two(14 + k) < code:
            continue
        first, shift, jump = two(16 + size + k), two(16 + 2 * size + k), 16 + 3 * size + k
        if first > code:
            return 0
        if two(jump) == 0:
            return (code + shift) & 0xFFFF
        number = two(jump + two(jump) + 2 * (code - first))
        return (number + shift) & 0xFFFF if number else 0
    return 0


def _drawing_names(post: bytes) -> dict[int, str]:
    """Drawing number -> name, from a form 2 name table (the others carry no names of their own)."""
    if post[:4] != b"\0\2\0\0":
        return {}
    count = int.from_bytes(post[32:34], "big")
    spelled, at = [], 34 + 2 * count
    while at < len(post):
        spelled.append(post[at + 1:at + 1 + post[at]].decode("latin-1"))
        at += 1 + post[at]
    out = {}
    for k in range(count):
        n = int.from_bytes(post[34 + 2 * k:36 + 2 * k], "big")
        if 3 <= n <= 97:               # the usual Macintosh order: 3 is the space, then plain ASCII
            out[k] = f"uni{n + 29:04X}"
        elif 0 <= n - 258 < len(spelled):
            out[k] = spelled[n - 258]
    return out
