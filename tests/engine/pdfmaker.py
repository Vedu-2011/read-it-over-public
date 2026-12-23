"""Build tiny test PDFs by hand so every glyph's answer is known."""
from __future__ import annotations

import io

from pypdf import PdfWriter
from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject,
                           NumberObject)


def _stream(writer: PdfWriter, data: bytes, extra: dict | None = None):
    s = DecodedStreamObject()
    s.set_data(data)
    for k, v in (extra or {}).items():
        s[NameObject(k)] = v
    return writer._add_object(s)


def simple_font(writer: PdfWriter, base: str = "Helvetica", width: int = 500, differences=None,
                to_unicode: dict[int, str] | None = None):
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/" + base),
        NameObject("/FirstChar"): NumberObject(32),
        NameObject("/LastChar"): NumberObject(255),
        NameObject("/Widths"): ArrayObject([NumberObject(width)] * 224),
    })
    if differences is not None:
        diffs = ArrayObject()
        for item in differences:
            diffs.append(NumberObject(item) if isinstance(item, int) else NameObject("/" + item))
        font[NameObject("/Encoding")] = DictionaryObject({
            NameObject("/Type"): NameObject("/Encoding"), NameObject("/Differences"): diffs})
    else:
        font[NameObject("/Encoding")] = NameObject("/WinAnsiEncoding")
    if to_unicode is not None:
        font[NameObject("/ToUnicode")] = _stream(writer, cmap(to_unicode, one_byte=True))
    return writer._add_object(font)


def type0_font(writer: PdfWriter, to_unicode: dict[int, str] | None, width: int = 600):
    descendant = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType2"),
        NameObject("/BaseFont"): NameObject("/TestCID"), NameObject("/DW"): NumberObject(width),
        NameObject("/CIDSystemInfo"): DictionaryObject({
            NameObject("/Registry"): NameObject("/Adobe"), NameObject("/Ordering"): NameObject("/Identity"),
            NameObject("/Supplement"): NumberObject(0)}),
    })
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"),
        NameObject("/BaseFont"): NameObject("/TestCID"), NameObject("/Encoding"): NameObject("/Identity-H"),
        NameObject("/DescendantFonts"): ArrayObject([writer._add_object(descendant)]),
    })
    if to_unicode is not None:
        font[NameObject("/ToUnicode")] = _stream(writer, cmap(to_unicode, one_byte=False))
    return writer._add_object(font)


def cmap(mapping: dict[int, str], one_byte: bool) -> bytes:
    width = 2 if one_byte else 4
    lines = [b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
             b"1 begincodespacerange <" + (b"00" if one_byte else b"0000") + b"> <" + (b"FF" if one_byte else b"FFFF")
             + b"> endcodespacerange", f"{len(mapping)} beginbfchar".encode()]
    for code, text in mapping.items():
        dst = text.encode("utf-16-be").hex().upper()
        lines.append(f"<{code:0{width}X}> <{dst}>".encode())
    lines += [b"endbfchar", b"endcmap CMapName currentdict /CMap defineresource pop end end"]
    return b"\n".join(lines)


def make_pdf(content: bytes, fonts: dict | None = None, forms: dict[str, tuple[bytes, list[float]]] | None = None,
             font_builder=None) -> bytes:
    """content: page content stream. fonts: name -> builder(writer) returning a font ref.
    forms: name -> (content, matrix); forms share the page fonts."""
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    font_dict = DictionaryObject()
    for name, builder in (fonts or {}).items():
        font_dict[NameObject(name)] = builder(writer)
    resources = DictionaryObject({NameObject("/Font"): font_dict})
    if forms:
        xobjects = DictionaryObject()
        for name, (data, matrix) in forms.items():
            xobjects[NameObject(name)] = _stream(writer, data, {
                "/Type": NameObject("/XObject"), "/Subtype": NameObject("/Form"),
                "/BBox": ArrayObject([FloatObject(v) for v in (0, 0, 612, 792)]),
                "/Matrix": ArrayObject([FloatObject(v) for v in matrix]),
                "/Resources": DictionaryObject({NameObject("/Font"): font_dict}),
            })
        resources[NameObject("/XObject")] = xobjects
    page[NameObject("/Resources")] = resources
    page[NameObject("/Contents")] = _stream(writer, content)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()
