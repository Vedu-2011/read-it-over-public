"""Job 040 step 7, reviewer round 2: ink that the file draws but a person cannot see. The digit 2 that ends "22" is
hidden in a new way each time; the reading must never be ok "three x plus seven equals twenty two"."""
import io

import engine
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, BooleanObject, ByteStringObject, DecodedStreamObject, DictionaryObject,
                           FloatObject, NameObject, NumberObject, TextStringObject)

from .pdfmaker import make_pdf
from .test_adversary import HF, text

PRE, POST = text("Solve 3x + 7 = 2"), text("for x.", 180)
D = 158.724                       # where the second 2 of "22" starts in Helvetica 12
WRONG = "three x plus seven equals twenty two"


def speeches(pdf: bytes) -> list[tuple[str, str]]:
    return [(r["status"], r["speech"]) for r in engine.read(pdf, "t")]


def never_ok_22(pdf: bytes) -> list[tuple[str, str]]:
    got = speeches(pdf)
    assert got, "the page should still be found"
    assert ("ok", WRONG) not in got, got
    return got


def edit(pdf: bytes, fn) -> bytes:
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    fn(w, w.pages[0])
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def page(content: str, fonts=None) -> bytes:
    return make_pdf(content.encode("latin-1"), fonts or HF)


def type3_box(writer):
    proc = DecodedStreamObject()
    proc.set_data(b"0 0 d0 0 -100 800 1000 re f")
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type3"),
        NameObject("/FontBBox"): ArrayObject([NumberObject(v) for v in (0, -250, 1000, 1000)]),
        NameObject("/FontMatrix"): ArrayObject([FloatObject(v) for v in (0.001, 0, 0, 0.001, 0, 0)]),
        NameObject("/CharProcs"): DictionaryObject({NameObject("/box"): writer._add_object(proc)}),
        NameObject("/Encoding"): DictionaryObject({NameObject("/Differences"): ArrayObject(
            [NumberObject(97), NameObject("/box")])}),
        NameObject("/FirstChar"): NumberObject(97), NameObject("/LastChar"): NumberObject(97),
        NameObject("/Widths"): ArrayObject([NumberObject(800)]), NameObject("/Resources"): DictionaryObject()})
    return writer._add_object(font)


def test_the_plain_page_reads_ok():
    assert ("ok", WRONG) in speeches(page(PRE + text("2", D) + POST))


def test_a_thick_white_pen_over_the_digit_is_never_ok():
    never_ok_22(page(PRE + text("2", D) + POST + "q 1 G 10 w 158.5 604 m 166 604 l S Q\n"))
    never_ok_22(page(PRE + text("2", D) + POST + "q 1 G 6 w 160 600 4 6 re S Q\n"))


def test_a_thin_line_under_the_text_changes_nothing():
    assert ("ok", WRONG) in speeches(page(PRE + text("2", D) + POST + "0.5 w 72 597 m 170 597 l S\n"))


def _layer(off: bool):
    def fn(w, p):
        ocg = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/OCG"),
                                              NameObject("/Name"): TextStringObject("Answers")}))
        p["/Resources"][NameObject("/Properties")] = DictionaryObject({NameObject("/oc1"): ocg})
        config = {NameObject("/Order"): ArrayObject([ocg])}
        if off:
            config[NameObject("/OFF")] = ArrayObject([ocg])
        w._root_object[NameObject("/OCProperties")] = DictionaryObject({
            NameObject("/OCGs"): ArrayObject([ocg]), NameObject("/D"): DictionaryObject(config)})
    return fn


def test_a_digit_in_a_layer_that_is_off_is_not_read():
    pdf = edit(page(PRE + "/OC /oc1 BDC " + text("2", D) + "EMC\n" + POST), _layer(off=True))
    never_ok_22(pdf)


def test_a_digit_in_a_layer_that_is_on_still_reads():
    pdf = edit(page(PRE + "/OC /oc1 BDC " + text("2", D) + "EMC\n" + POST), _layer(off=False))
    assert ("ok", WRONG) in speeches(pdf)


def test_a_crop_box_that_cuts_a_digit_is_never_ok():
    def crop(w, p):
        p[NameObject("/CropBox")] = ArrayObject([FloatObject(v) for v in (0, 0, 125.6, 792)])
    got = speeches(edit(page(text("x + 15 = 21")), crop))
    assert ("ok", "x plus fifteen equals twenty one") not in got, got


def test_a_shading_over_the_digit_is_never_ok():
    def sh(w, p):
        fn = DictionaryObject({NameObject("/FunctionType"): NumberObject(2),
                               NameObject("/Domain"): ArrayObject([NumberObject(0), NumberObject(1)]),
                               NameObject("/C0"): ArrayObject([NumberObject(1)]),
                               NameObject("/C1"): ArrayObject([NumberObject(1)]), NameObject("/N"): NumberObject(1)})
        shading = DictionaryObject({NameObject("/ShadingType"): NumberObject(2),
                                    NameObject("/ColorSpace"): NameObject("/DeviceGray"),
                                    NameObject("/Coords"): ArrayObject([NumberObject(v) for v in (0, 0, 612, 0)]),
                                    NameObject("/Function"): fn,
                                    NameObject("/Extend"): ArrayObject([BooleanObject(True), BooleanObject(True)])})
        p["/Resources"][NameObject("/Shading")] = DictionaryObject({NameObject("/Sh0"): w._add_object(shading)})
    never_ok_22(edit(page(PRE + text("2", D) + POST + "q 158.5 598 8 12 re W n /Sh0 sh Q\n"), sh))


def test_a_clip_with_a_hole_over_the_digit_is_never_ok():
    never_ok_22(page("q 0 0 158.6 792 re 165.5 0 400 792 re W n " + PRE + text("2", D) + POST + "Q\n"))


def _palette(entry: bytes):
    def fn(w, p):
        idx = ArrayObject([NameObject("/Indexed"), NameObject("/DeviceRGB"), NumberObject(0), ByteStringObject(entry)])
        p["/Resources"][NameObject("/ColorSpace")] = DictionaryObject({NameObject("/CS0"): idx})
    return fn


def test_a_white_palette_colour_is_not_read_and_a_black_one_is():
    c = PRE + "q /CS0 cs 0 sc " + text("2", D) + "Q\n" + POST
    never_ok_22(edit(page(c), _palette(b"\xff\xff\xff")))
    assert ("ok", WRONG) in speeches(edit(page(c), _palette(b"\x00\x00\x00")))
    never_ok_22(edit(page(PRE + "q /CS0 cs " + text("2", D) + "Q\n" + POST), _palette(b"\xff\xff\xff")))


def test_almost_white_text_is_never_ok_and_grey_text_still_reads():
    for grey in ("0.995", "0.98", "0.92"):
        never_ok_22(page(PRE + f"q {grey} g " + text("2", D) + "Q\n" + POST))
    assert ("ok", WRONG) in speeches(page(PRE + "q 0.5 g " + text("2", D) + "Q\n" + POST))


def test_a_form_box_that_cuts_the_digit_is_never_ok():
    pdf = make_pdf(b"/Fm0 Do\n" + POST.encode(), HF, forms={"/Fm0": ((PRE + text("2", D)).encode(), [1, 0, 0, 1, 0, 0])})

    def bbox(w, p):
        p["/Resources"]["/XObject"]["/Fm0"].get_object()[NameObject("/BBox")] = \
            ArrayObject([FloatObject(v) for v in (0, 0, 158.6, 792)])
    never_ok_22(edit(pdf, bbox))


def _note(flags: int):
    def fn(w, p):
        ap = DecodedStreamObject()
        ap.set_data(b"1 g 0 0 10 14 re f")
        ap[NameObject("/Type")] = NameObject("/XObject")
        ap[NameObject("/Subtype")] = NameObject("/Form")
        ap[NameObject("/BBox")] = ArrayObject([NumberObject(v) for v in (0, 0, 10, 14)])
        a = DictionaryObject({NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Square"),
                              NameObject("/Rect"): ArrayObject([FloatObject(v) for v in (157.5, 597, 167.5, 611)]),
                              NameObject("/F"): NumberObject(flags),
                              NameObject("/AP"): DictionaryObject({NameObject("/N"): w._add_object(ap)})})
        p[NameObject("/Annots")] = ArrayObject([w._add_object(a)])
    return fn


def test_a_note_drawn_over_the_digit_is_never_ok_unless_it_is_hidden():
    base = page(PRE + text("2", D) + POST)
    never_ok_22(edit(base, _note(4)))
    assert ("ok", WRONG) in speeches(edit(base, _note(4 | 2)))


def test_a_white_letter_over_the_digit_is_never_ok():
    fonts = dict(HF, **{"/T3": type3_box})
    never_ok_22(page(PRE + text("2", D) + POST + "q 1 g BT /T3 12 Tf 158.2 598.5 Td (a) Tj ET Q\n", fonts))


def test_a_digit_outside_a_text_clip_is_never_ok():
    c = PRE + POST + "q BT 7 Tr /F1 12 Tf 300 600 Td (X) Tj ET BT 0 Tr /F1 12 Tf %s 600 Td (2) Tj ET Q\n" % D
    never_ok_22(page(c))
