"""Makes no-widths.pdf: made-up worksheet sentences in standard Helvetica and Times, whose fonts do not list how wide their
letters are (allowed, and common). The reader then puts its boxes beside the math; the page has to find the real place. The last
sentence of page 1 holds the same math twice, with wide spaces. Page 2 picks its font in a way the reader does not follow (a
graphics state), so its box is beside the math for good, and there must be no picture. Needs pypdf: python make_no_widths.py."""
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, StreamObject

w = PdfWriter()
N = NameObject
fonts = DictionaryObject({N(k): w._add_object(DictionaryObject({N("/Type"): N("/Font"), N("/Subtype"): N("/Type1"), N("/BaseFont"): N(v),
                          N("/Encoding"): N("/WinAnsiEncoding")})) for k, v in {"/F1": "/Helvetica", "/F2": "/Times-Roman"}.items()})


def line(y, s, f="F1", wide=0):
    return f"BT /{f} 12 Tf {wide} Tw 1 0 0 1 40 {y} Tm ({s}) Tj ET\n"


def page_of(content, **more):
    page = w.add_blank_page(612, 792)
    s = StreamObject()
    s.set_data(content.encode("latin-1"))
    page[N("/Contents")] = w._add_object(s)
    page[N("/Resources")] = DictionaryObject({N("/Font"): fonts, **{N("/" + k): v for k, v in more.items()}})


page_of("".join([
    line(700, "A baker made 45 rolls and sold 27 of them. The baker wrote 45 - 27 = 18 to find how many were left."),
    line(640, "Which number sentence can be used to find the total number of apples? 4 x 6 = 24"),
    line(580, "Will Jill still fill all the little tilted trilliums if 12 - 4 = 8 lilies are left in it, Bill?", "F2"),
    line(520, "There are 15 students at the table. Each one gets 3 cookies, so 15 x 3 = 45 cookies are needed.", "F2"),
    line(460, "I still will fill it if 13 - 6 = 7 is in it, till 13 - 6 = 7 is in it.", "F1", 3),
]))
bigger = DictionaryObject({N("/G1"): DictionaryObject({N("/Font"): ArrayObject([fonts["/F1"].indirect_reference, NumberObject(20)])})})
page_of("BT /F1 9 Tf 40 700 Td /G1 gs (There are many apples here. ) Tj (Look: 4 x 6 = 24 apples is the total.) Tj ET", ExtGState=bigger)
w.write(Path(__file__).parent / "no-widths.pdf")
