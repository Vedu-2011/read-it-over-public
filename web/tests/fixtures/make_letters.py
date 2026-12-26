"""Makes letters.pdf: three made-up pages where counting every letter as half an em gives the wrong math. Page 1 prints 5 over 8
in Helvetica without a list of letter widths, after so many narrow letters that the 3 before it seems to stand over the 8. Page 2
has a font nobody knows, also without widths. Page 3 picks its font through a graphics state: it prints 4 over 5 with the codes
of 1 and 3. Needs pypdf: python make_letters.py."""
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, StreamObject

w, N = PdfWriter(), NameObject


def font(base, encoding=N("/WinAnsiEncoding")):
    return w._add_object(DictionaryObject({N("/Type"): N("/Font"), N("/Subtype"): N("/Type1"), N("/BaseFont"): N(base), N("/Encoding"): encoding}))


def at(x, y, words):
    return f"BT /F1 12 Tf {x} {y} Td ({words}) Tj ET\n"


def page_of(content, f, **more):
    page = w.add_blank_page(612, 792)
    s = StreamObject()
    s.set_data(content.encode("latin-1"))
    page[N("/Contents")] = w._add_object(s)
    page[N("/Resources")] = DictionaryObject({N("/Font"): DictionaryObject({N("/F1"): f}), **{N("/" + k): v for k, v in more.items()}})


plain = font("/Helvetica")
page_of(at(72, 700, "Tell Bill: 3    5") + at(137.39, 683, "8") + "136.39 695.5 9 .6 re f\n", plain)
page_of(at(72, 700, "Lilli will fill it 2") + at(196, 707, "1") + "194 703 11 .6 re f\n" + at(196, 692, "3"), font("/MadeUpSans"))
swapped = font("/Helvetica", DictionaryObject({N("/Type"): N("/Encoding"), N("/BaseEncoding"): N("/WinAnsiEncoding"),
                                               N("/Differences"): ArrayObject([NumberObject(49), N("/four"), N("/seven"), N("/five")])}))
state = DictionaryObject({N("/G1"): DictionaryObject({N("/Font"): ArrayObject([swapped, NumberObject(12)])})})
page_of(at(72, 700, "Solve this.") + "/G1 gs\nBT 100 607 Td (1) Tj ET\nBT 100 592 Td (3) Tj ET\n98 603 11 .6 re f\n", plain, ExtGState=state)
w.write(Path(__file__).parent / "letters.pdf")
