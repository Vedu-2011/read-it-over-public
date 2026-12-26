"""Makes add-fonts.pdf: two made-up sentences in fonts that do not list how wide their letters are. ArialMT is a known one, so
its letters can be placed. Nobody knows the other, so no words may go on its letters. Needs pypdf: python make_add_fonts.py.
Prints where the 3/4 stands."""
from pathlib import Path

from pypdf import PdfWriter
from pypdf._codecs.core_font_metrics import CORE_FONT_METRICS
from pypdf.generic import DictionaryObject, NameObject, StreamObject

w = PdfWriter()
N = NameObject
fonts = DictionaryObject({N(k): w._add_object(DictionaryObject({N("/Type"): N("/Font"), N("/Subtype"): N("/TrueType"), N("/BaseFont"): N(v),
                          N("/Encoding"): N("/WinAnsiEncoding")})) for k, v in {"/F1": "/ArialMT", "/F2": "/Quizland"}.items()})
SENTENCE = "Will Jill still fill all the little tilted lilies till 3/4 of it is full, or will Bill fill 2/5 of it?"
page = w.add_blank_page(612, 792)
s = StreamObject()
s.set_data("".join(f"BT /{f} 12 Tf 40 {y} Td ({SENTENCE}) Tj ET\n" for f, y in (("F1", 700), ("F2", 640))).encode())
page[N("/Contents")] = w._add_object(s)
page[N("/Resources")] = DictionaryObject({N("/Font"): fonts})
w.write(Path(__file__).parent / "add-fonts.pdf")
wide = CORE_FONT_METRICS["Helvetica"].character_widths
start = 40 + sum(wide[c] for c in SENTENCE[: SENTENCE.index("3/4")]) * 0.012
print([round(start - 2, 1), 694, round(start + sum(wide[c] for c in "3/4") * 0.012 + 2, 1), 714])
