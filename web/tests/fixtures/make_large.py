"""Makes large-print.pdf: three made-up fraction sums in very large print, two of them on a page turned to the right, so the
picture of one sum can be taller than a small screen. Needs pypdf: python make_large.py."""
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, NumberObject, StreamObject

w = PdfWriter()
N = NameObject
font = w._add_object(DictionaryObject({N("/Type"): N("/Font"), N("/Subtype"): N("/Type1"), N("/BaseFont"): N("/Helvetica"),
                                       N("/Encoding"): N("/WinAnsiEncoding")}))


def total(y, a, b, c, d):
    def put(x, dy, size, s):
        return f"BT /F1 {size} Tf 1 0 0 1 {x} {y + dy} Tm ({s}) Tj ET\n"
    bars = f"0.7 w 120 {y + 3} m 155.6 {y + 3} l S\n215 {y + 3} m 250.6 {y + 3} l S\n"
    return put(121, 6, 60, a) + put(121, -57, 60, b) + put(170, 0, 50, "+") + put(216, 6, 60, c) + put(216, -57, 60, d) + put(270, 0, 50, "=") + bars


def page_of(content, turned=False):
    page = w.add_blank_page(612, 792)
    s = StreamObject()
    s.set_data(content.encode("latin-1"))
    page[N("/Contents")] = w._add_object(s)
    page[N("/Resources")] = DictionaryObject({N("/Font"): DictionaryObject({N("/F1"): font})})
    if turned:
        page[N("/Rotate")] = NumberObject(90)


page_of(total(600, 3, 4, 1, 8))
page_of(total(600, 2, 5, 1, 3) + total(300, 5, 6, 2, 9), turned=True)
w.write(Path(__file__).parent / "large-print.pdf")
