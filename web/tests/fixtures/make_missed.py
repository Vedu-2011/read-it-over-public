"""Makes missed.pdf: a made-up worksheet the app only half reads, for the tests of "Add math it missed".
Needs pypdf and pillow: python make_missed.py. Nothing here comes from a real worksheet.
Page 1: a stacked sum the app reads, two short pieces inside one sentence it misses, a fraction drawn as shapes, a power
inside a picture, and a stacked sum it is not sure of. Page 2: the same sentence on a page that is turned a quarter."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, NumberObject, StreamObject

here = Path(__file__).parent
w = PdfWriter()
font = {k: w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject(v), NameObject("/Encoding"): NameObject("/WinAnsiEncoding")}))
        for k, v in {"/F1": "/Helvetica", "/F2": "/Helvetica-Bold"}.items()}


def text(x, y, s, size=15, f="F1"):
    return f"BT /{f} {size} Tf {x} {y} Td ({s}) Tj ET\n"


def stacked(x, y, top, bottom, size=15):
    """a fraction typed the normal way: two numbers and a thin bar"""
    return text(x, y + 9, top, size) + text(x, y - 11, bottom, size) + f"{x - 2} {y + 3.6} 13 0.9 re f\n"


BARS = {"3": "abgcd", "8": "abcdefg"}                      # which bars of a clock digit are inked


def digit(x, y, d, s=9):
    """a digit made of filled bars, so there are no letters under it"""
    t, box = 1.8, {"a": (0, 2, 1, 0), "g": (0, 1, 1, 0), "d": (0, 0, 1, 0), "b": (1, 1, 0, 1), "c": (1, 0, 0, 1),
                   "f": (0, 1, 0, 1), "e": (0, 0, 0, 1)}
    return "".join("{:.2f} {:.2f} {:.2f} {:.2f} re f\n".format(x + bx * s, y + by * s * 0.8, bw * s + t, bh * s * 0.8 + t)
                   for bx, by, bw, bh in (box[k] for k in BARS[d]))


def add(content, pictures=None, turn=0):
    page = w.add_blank_page(612, 792)
    s = StreamObject()
    s.set_data(content.encode("latin-1"))
    page[NameObject("/Contents")] = w._add_object(s)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject(k): v for k, v in font.items()}),
        NameObject("/XObject"): DictionaryObject(pictures or {})})
    if turn:
        page.rotate(turn)


im = Image.new("L", (360, 150), 255)
d = ImageDraw.Draw(im)
d.text((40, 30), "x", fill=0, font=ImageFont.load_default(90))
d.text((96, 16), "2", fill=0, font=ImageFont.load_default(52))
d.text((140, 30), "+ 5", fill=0, font=ImageFont.load_default(90))
pic = StreamObject()
pic.set_data(im.tobytes())
for k, v in {"/Type": NameObject("/XObject"), "/Subtype": NameObject("/Image"), "/Width": NumberObject(360), "/Height": NumberObject(150),
             "/BitsPerComponent": NumberObject(8), "/ColorSpace": NameObject("/DeviceGray")}.items():
    pic[NameObject(k)] = v

LINE = "The sides are 5n and 3k long."
add(text(60, 716, "Practice: Fractions and Letters", 22, "F2") + text(60, 684, "Name ______________________")
    + text(60, 620, "1.  Add the two fractions.") + stacked(84, 572, "3", "4") + text(108, 572, "+") + stacked(130, 572, "1", "4") + text(154, 572, "= ____")
    + text(60, 490, "2.  " + LINE)
    + text(60, 420, "3.  Shade this much of the bar.") + digit(88, 384, "3") + digit(88, 358, "8") + "84 378 20 1.4 re f\n"
    + text(60, 290, "4.  What is this when x is 3?") + "q 144 0 0 60 80 212 cm /Im1 Do Q\n"
    + text(60, 160, "5.  Is this more than one?") + stacked(84, 112, "2", "3") + text(108, 112, "+") + stacked(130, 112, "1", "3") + text(154, 112, "="),
    {NameObject("/Im1"): w._add_object(pic.flate_encode())})
add(text(60, 716, "6.  " + LINE), turn=90)
w.write(here / "missed.pdf")
