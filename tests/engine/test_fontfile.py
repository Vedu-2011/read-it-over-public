"""Job 050 step 2: fonts that carry their own code table, as LaTeX files have. The fonts here are made up by hand and hold
no drawings, only the tables."""
import pytest
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

from engine.fontfile import own_encoding
from engine.glyphs import read_pages
from engine.reader import read

from .pdfmaker import _stream, cmap, make_pdf


def index(items: list[bytes]) -> bytes:
    if not items:
        return b"\0\0"
    out, at = len(items).to_bytes(2, "big") + b"\2" + (1).to_bytes(2, "big"), 1
    for it in items:
        at += len(it)
        out += at.to_bytes(2, "big")
    return out + b"".join(items)


def number(n: int) -> bytes:
    return b"\x1d" + n.to_bytes(4, "big", signed=True)


def compact(table: dict[int, str], ranges: bool = False) -> bytes:
    """A compact font whose own table draws these names at these codes."""
    names = list(table.values())
    head = b"\1\0\4\2" + index([b"Made"])
    strings = index([n.encode() for n in names])
    top_size = 3 * 6 + 0
    start = len(head) + len(index([b"x" * top_size])) + len(strings) + 2       # + the empty global index
    charset = b"\0" + b"".join((391 + k).to_bytes(2, "big") for k in range(len(names)))
    if ranges:
        codes = b"\1" + bytes([len(table)]) + b"".join(bytes([c, 0]) for c in table)
    else:
        codes = b"\0" + bytes([len(table)]) + bytes(table)
    top = number(start) + b"\x0f" + number(start + len(charset)) + b"\x10" + number(start + len(charset) + len(codes)) + b"\x11"
    return head + index([top]) + strings + b"\0\0" + charset + codes + index([b"\x0e"] * (len(names) + 1))


def old(table: dict[int, str], extra: bytes = b"") -> bytes:
    """The plain-text start of an old Type 1 font, the way TeX fonts write it."""
    puts = b"".join(b"dup %d /%s put\n" % (c, n.encode()) for c, n in table.items())
    return (b"%!PS-AdobeFont-1.0: CMR10\n/FontName /CMR10 def\n/Encoding 256 array\n0 1 255 {1 index exch /.notdef put} for\n"
            + puts + extra + b"readonly def\n/FontBBox{-251 -250 1009 969}readonly def\ncurrentfile eexec\n\x80\x81")


def font(data: bytes, compact_form: bool = True, to_unicode: dict[int, str] | None = None, base: str = "ABCDEF+Made", encoding=None):
    def build(w):
        extra = {"/Subtype": NameObject("/Type1C")} if compact_form else {}
        d = DictionaryObject({NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/Flags"): NumberObject(4),
                              NameObject("/FontFile3" if compact_form else "/FontFile"): _stream(w, data, extra)})
        f = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                              NameObject("/BaseFont"): NameObject("/" + base), NameObject("/FirstChar"): NumberObject(0),
                              NameObject("/LastChar"): NumberObject(255),
                              NameObject("/Widths"): ArrayObject([NumberObject(500)] * 256),
                              NameObject("/FontDescriptor"): w._add_object(d)})
        if to_unicode:
            f[NameObject("/ToUnicode")] = _stream(w, cmap(to_unicode, one_byte=True))
        if encoding is not None:
            f[NameObject("/Encoding")] = encoding
        return w._add_object(f)
    return build


# The codes are not the letters they look like: byte "a" draws a 3, so a guess from the code would be wrong.
TABLE = {ord("a"): "three", ord("b"): "x", ord("c"): "plus", ord("d"): "seven", ord("e"): "equal", ord("f"): "minus",
         ord("g"): "alpha", ord("h"): "blob17"}
SHOW = b"BT /F1 12 Tf 72 700 Td (%s) Tj ET"


def first(text: bytes, build) -> list[dict]:
    return read(make_pdf(SHOW % text, {"/F1": build}))


@pytest.mark.parametrize("data, form", [(compact(TABLE), True), (compact(TABLE, ranges=True), True), (old(TABLE), False)])
def test_the_fonts_own_table_gives_the_letters(data, form):
    got = first(b"abcdead", font(data, form))
    assert [(r["status"], r["speech"]) for r in got] == [("ok", "three x plus seven equals thirty seven")]


@pytest.mark.parametrize("data, form", [(compact(TABLE), True), (old(TABLE), False)])
def test_an_unknown_name_stays_unknown(data, form):
    page = read_pages(make_pdf(SHOW % b"abcheza", {"/F1": font(data, form)}))[0]
    assert [g.ch for g in page.glyphs] == ["3", "x", "+", None, "=", None, "3"]
    assert not [r for r in first(b"abcheza", font(data, form)) if r["status"] == "ok"]


@pytest.mark.parametrize("data, form", [(compact(TABLE), True), (old(TABLE), False)])
def test_a_text_map_that_disagrees_gives_nothing(data, form):
    """The map says 8 where the font's own name says three."""
    page = read_pages(make_pdf(SHOW % b"abcd", {"/F1": font(data, form, {ord("a"): "8", ord("b"): "x"})}))[0]
    assert [g.ch for g in page.glyphs] == [None, "x", "+", "7"]


def test_a_named_glyph_the_font_does_not_have_is_not_read():
    enc = DictionaryObject({NameObject("/Type"): NameObject("/Encoding"),
                            NameObject("/Differences"): ArrayObject([NumberObject(97), NameObject("/three"), NameObject("/nine")])})
    page = read_pages(make_pdf(SHOW % b"ab", {"/F1": font(compact(TABLE), encoding=enc)}))[0]
    assert [g.ch for g in page.glyphs] == ["3", None]


@pytest.mark.parametrize("data", [b"", b"\1\0\4\2", compact(TABLE)[:60], b"\1\0\4\2" + b"\xff" * 200])
def test_a_broken_font_file_says_nothing(data):
    d = {"/FontDescriptor": DictionaryObject({NameObject("/FontFile3"): _made(data)})}
    assert own_encoding(d) is None


def test_an_old_font_with_a_code_written_another_way_says_nothing():
    d = {"/FontDescriptor": DictionaryObject({NameObject("/FontFile"): _made(old(TABLE, b"dup 8#141 /nine put\n"), None)})}
    assert own_encoding(d) is None


def _made(data: bytes, kind: str | None = "/Type1C"):
    from pypdf.generic import DecodedStreamObject
    s = DecodedStreamObject()
    s.set_data(data)
    if kind:
        s[NameObject("/Subtype")] = NameObject(kind)
    return s


@pytest.mark.parametrize("base, name, mark, want, code", [
    ("ABCDEF+MathematicalPi-One", "H11003", "\ue033", "\u00d7", "a"),       # seen printed as a times sign
    ("ABCDEF+MathematicalPi-One", "H11099", "\ue033", "\ue033", "a"),       # a number nobody has checked
    ("ABCDEF+SomeOther", "H11003", "\ue033", "\ue033", "a"),
    ("ABCDEF+SymbolMT", "g3", "\uf03d", "=", "="),                     # Word's Symbol: F0 and Symbol's own code
    ("ABCDEF+SymbolMT", "g3", "\uf03d", None, "a"),                    # the map says "=", Symbol's own code says alpha
    ("ABCDEF+SymbolMT", "three", "\uf03d", None, "="),                 # the font itself draws a three there
])
def test_private_marks_only_where_the_font_says_what_they_are(base, name, mark, want, code):
    build = font(compact({ord(code): name}), to_unicode={ord(code): mark}, base=base)
    assert read_pages(make_pdf(SHOW % code.encode(), {"/F1": build}))[0].glyphs[0].ch == want


def test_tex_lowered_numbers_are_said_as_lowered():
    """TeX lowers the 2 of y2 by exactly 0.15 em; "y two" would be wrong."""
    from .test_check_whole import page, said_ok
    got = said_ok(page((72, 700, 10, "y"), (77, 698.5, 7, "2"), (84, 700, 10, "= 9")))
    assert got == ["y sub two equals nine"]


@pytest.mark.parametrize("drop", [0.0, 0.3, 0.6, -0.9, -1.4])
def test_a_small_number_next_to_a_letter_is_never_an_ordinary_one(drop):
    from .test_check_whole import page, said_ok
    got = said_ok(page((72, 700, 10, "y"), (77, 700 - drop, 7, "2"), (84, 700, 10, "= 9")))
    assert "y two equals nine" not in got and "y two" not in " ".join(got)
