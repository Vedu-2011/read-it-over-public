"""Job 040 step 7, reviewer round 4: paint, notes, pictures and font maps that change what the page shows while the
text stays the same. Each page here was built by a reviewer whose only job was to get a wrong reading with status ok.
"""
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject, NumberObject

from .pdfmaker import _stream, cmap, simple_font
from .test_adversary import HF, helvetica, text
from .test_adversary_ink import D, POST, PRE, WRONG, edit, never_ok_22, page, speeches
from .test_adversary_r3 import never_ok, type3

TWO = f"BT /F1 12 Tf {D} 600 Td (2) Tj ET\n"
EM = 12
HYPHEN_X = 72 + EM * (667 + 556 + 222 + 500 + 556 + 278 + 556 + 500 + 278) / 1000   # the sign of "Solve 3x + 7"
MINUS = "three x minus seven equals twenty two"
PLUS_2 = "three x plus seven equals two"


def test_the_plain_pages_still_read_ok():
    assert ("ok", WRONG) in speeches(page(PRE + TWO + POST))
    assert ("ok", MINUS) in speeches(page(text("Solve 3x - 7 = 22 for x.")))


# --- Type0 fonts with another code map ---------------------------------------------------------------------------

def _type0(encoding, w=None):
    def build(writer):
        desc = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType2"),
            NameObject("/BaseFont"): NameObject("/Arial"), NameObject("/DW"): NumberObject(556),
            NameObject("/CIDSystemInfo"): DictionaryObject({NameObject("/Registry"): NameObject("/Adobe"),
                NameObject("/Ordering"): NameObject("/Identity"), NameObject("/Supplement"): NumberObject(0)})})
        if w is not None:
            desc[NameObject("/DW2")] = ArrayObject([NumberObject(v) for v in w])
        enc = encoding(writer) if callable(encoding) else NameObject(encoding)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"),
            NameObject("/BaseFont"): NameObject("/Arial"), NameObject("/Encoding"): enc,
            NameObject("/DescendantFonts"): ArrayObject([writer._add_object(desc)])})
        font[NameObject("/ToUnicode")] = _stream(writer, cmap({0x32: "2", 0x131: "1"}, one_byte=False))
        return writer._add_object(font)
    return build


CID_22 = text("Solve 3x + 7 = ") + "BT /V 12 Tf 155.4 600 Td <00320032> Tj ET\n" + POST


def test_vertical_writing_is_never_ok():
    # Identity-V with no vertical advance paints the second 2 on top of the first: the page shows "= 2"
    never_ok_22(page(CID_22, dict(HF, **{"/V": _type0("/Identity-V", w=[0, 0])})))


def test_a_code_map_inside_the_file_is_never_ok():
    # an embedded CMap sends each code to another glyph number, whose width the file lists elsewhere
    def embedded(writer):
        return _stream(writer, b"begincmap 1 begincidchar <0032> 50 endcidchar endcmap",
                       {"/Type": NameObject("/CMap"), "/CMapName": NameObject("/Test-H")})
    never_ok_22(page(CID_22, dict(HF, **{"/V": _type0(embedded)})))


def test_identity_h_still_reads():
    assert ("ok", WRONG) in speeches(page(CID_22, dict(HF, **{"/V": _type0("/Identity-H")})))


# --- notes, pictures and pieces of bigger drawings ----------------------------------------------------------------

def test_a_note_that_draws_a_digit_beside_the_math_is_never_ok():
    def note(w, p):
        ap = _stream(w, b"BT /F1 12 Tf 0 4 Td (2) Tj ET", {"/Type": NameObject("/XObject"),
                     "/Subtype": NameObject("/Form"), "/BBox": ArrayObject([NumberObject(v) for v in (0, 0, 8, 16)]),
                     "/Resources": p["/Resources"]})
        a = DictionaryObject({NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/FreeText"),
                              NameObject("/Rect"): ArrayObject([FloatObject(v) for v in (D, 596, D + 8, 612)]),
                              NameObject("/F"): NumberObject(4), NameObject("/AP"): DictionaryObject({NameObject("/N"): ap})})
        p[NameObject("/Annots")] = ArrayObject([w._add_object(a)])
    never_ok(edit(page(PRE + POST), note), PLUS_2)


def _picture_first(w, p):
    im = _stream(w, bytes([255, 0, 255, 255]), {"/Type": NameObject("/XObject"), "/Subtype": NameObject("/Image"),
                 "/Width": NumberObject(2), "/Height": NumberObject(2), "/ColorSpace": NameObject("/DeviceGray"),
                 "/BitsPerComponent": NumberObject(8)})
    p["/Resources"][NameObject("/XObject")] = DictionaryObject({NameObject("/Im1"): im})
    old = p["/Contents"].get_object().get_data()
    p[NameObject("/Contents")] = _stream(w, b"q 200 0 0 120 60 540 cm /Im1 Do Q\n" + old)


def test_a_big_picture_under_the_text_is_never_ok():
    # a scanned page or background under the text can hold a digit the text layer does not
    never_ok(edit(page(PRE + POST), _picture_first), PLUS_2)


def test_a_short_stroke_in_a_path_made_big_by_a_far_dot_is_never_ok():
    cx = HYPHEN_X + 0.1665 * EM
    far = "2000 2000 m 2000 2000 l "
    c = text("Solve 3x - 7 = 22 for x.") + f"0 G 0.95 w {cx:.3f} 601.9 m {cx:.3f} 604.8 l {far}S\n"
    never_ok(page(c), MINUS)


def test_a_minus_sign_drawn_in_a_big_path_is_never_left_out():
    c = text("x + 7 = 22", 90) + "0 g 80 603 6 1 re 2000 2000 1 1 re f\n"
    never_ok(page(c), "x plus seven equals twenty two")


def test_a_big_path_seen_through_a_small_clip_is_never_ok():
    cx = HYPHEN_X + 0.1665 * EM
    c = text("Solve 3x - 7 = 22 for x.") + \
        f"q {cx - 0.5:.3f} 601.9 1 3 re W n 0 g 0 0 612 792 re f Q\n"
    never_ok(page(c), MINUS)


def test_paint_through_hidden_clip_text_is_never_ok():
    c = f"q BT 7 Tr /F1 12 Tf {D} 600 Td (2) Tj ET 0 g 0 0 612 792 re f Q\n" + PRE + POST
    never_ok(page(c), PLUS_2)


def test_hidden_clip_text_with_nothing_painted_through_it_still_reads():
    c = f"q BT 7 Tr /F1 12 Tf 300 300 Td (9) Tj ET Q\n" + PRE + TWO + POST
    assert ("ok", WRONG) in speeches(page(c))


# --- paint over part of a letter ----------------------------------------------------------------------------------

def test_two_white_specks_on_a_plus_sign_are_never_ok():
    px = 72 + EM * (667 + 556 + 222 + 500 + 556 + 278 + 556 + 500 + 278) / 1000
    x0, w = px + 0.23 * EM, 0.12 * EM
    c = text("Solve 3x + 7 = 22 for x.") + \
        f"1 g {x0:.3f} {600 + 0.10 * EM:.3f} {w:.3f} {0.208 * EM:.3f} re f " \
        f"{x0:.3f} {600 + 0.392 * EM:.3f} {w:.3f} {0.23 * EM:.3f} re f\n"
    never_ok(page(c), WRONG)


def test_an_underline_painted_after_the_text_still_reads():
    c = PRE + TWO + POST + "0 g 72 598 100 0.6 re f\n"
    assert ("ok", WRONG) in speeches(page(c))


def test_a_painting_type3_space_is_never_ok():
    wbox = b"600 0 d0 1 g -20 -200 640 1000 re f"
    fonts = dict(HF, **{"/W": lambda w: type3(w, {32: ("space", wbox, 600)})})
    never_ok(page(text("Solve 3x + 7 = 22 for x.") + f"BT /W 12 Tf {D} 600 Td ( ) Tj ET\n", fonts), WRONG)
    bar = b"333 0 d0 0 g 127 155 80 245 re f"
    fonts = dict(HF, **{"/W": lambda w: type3(w, {32: ("space", bar, 333)})})
    never_ok(page(text("Solve 3x - 7 = 22 for x.") + f"BT /W 12 Tf {HYPHEN_X:.3f} 600 Td ( ) Tj ET\n", fonts), MINUS)


# --- fonts the viewer supplies ------------------------------------------------------------------------------------

def _viewer_font(base, subtype="/Type1", flags=4, differences=None, to_unicode=None):
    def build(writer):
        ref = simple_font(writer, base, 556, differences=differences, to_unicode=to_unicode)
        font = ref.get_object()
        font[NameObject("/Subtype")] = NameObject(subtype)
        if differences is None:
            del font["/Encoding"]
        font[NameObject("/FontDescriptor")] = writer._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/Flags"): NumberObject(flags)}))
        return ref
    return build


SAYS_22 = text("Solve 3x + 7 = ") + "BT /A 12 Tf 152 600 Td (22) Tj ET\n" + POST


def test_a_symbolic_flag_on_a_standard_font_does_not_let_its_text_map_lie():
    tu = {c: chr(c) for c in range(32, 127)}
    tu[0x32] = "8"
    for base, subtype in (("Helvetica", "/Type1"), ("Times-Roman", "/Type1"), ("Courier", "/TrueType")):
        fonts = dict(HF, **{"/A": _viewer_font(base, subtype, 4, to_unicode=tu)})
        never_ok(page(SAYS_22, fonts), "three x plus seven equals eighty eight")


def test_a_made_up_glyph_name_in_a_font_the_viewer_supplies_gives_no_digit():
    for name in ("twooldstyle", "uni0032", "two.alt"):
        fonts = dict(HF, **{"/A": _viewer_font("Helvetica", flags=32, differences=[50, name], to_unicode={50: "2"})})
        never_ok(page(SAYS_22, fonts), WRONG)


def test_a_font_with_a_lying_ascent_and_descent_is_never_ok():
    def lowbox(w):
        ref = helvetica(w)
        ref.get_object()[NameObject("/FontDescriptor")] = w._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/Flags"): NumberObject(32),
            NameObject("/Ascent"): NumberObject(300), NameObject("/Descent"): NumberObject(-1700)}))
        return ref
    fonts = dict(HF, **{"/X": lowbox})
    clipped = PRE + f"q 0 0 612 600 re W n BT /X 12 Tf {D} 600 Td (2) Tj ET Q\n" + POST
    never_ok_22(page(clipped, fonts))
    covered = PRE + f"BT /X 12 Tf {D} 600 Td (2) Tj ET 1 g {D - 0.5} 599 8 11 re f 0 g\n" + POST
    never_ok_22(page(covered, fonts))


# --- blend modes and bands ----------------------------------------------------------------------------------------

def _blend(mode):
    return lambda w, p: p["/Resources"].__setitem__(NameObject("/ExtGState"), DictionaryObject({
        NameObject("/B"): DictionaryObject({NameObject("/BM"): NameObject(mode)})}))


def test_a_blend_mode_that_hides_text_is_never_ok():
    for mode in ("/Screen", "/Lighten"):
        never_ok_22(edit(page(PRE + "q /B gs 0.9 g " + TWO + "Q\n" + POST), _blend(mode)))


def test_white_paint_in_a_difference_blend_is_ink():
    cx = HYPHEN_X + 0.1665 * EM
    c = text("Solve 3x - 7 = 22 for x.") + f"q /B gs 1 g {cx - 0.5:.3f} 601.9 1 3 re f Q\n"
    for mode in ("/Difference", "/Exclusion"):
        never_ok(edit(page(c), _blend(mode)), MINUS)


def test_a_normal_blend_mode_changes_nothing():
    assert ("ok", WRONG) in speeches(edit(page(PRE + "q /B gs " + TWO + "Q\n" + POST), _blend("/Normal")))


def test_text_the_same_colour_as_the_band_under_it_is_never_ok():
    for colour in ("0.6 g", "0.6 0.8 1 rg"):
        c = f"{colour} 60 590 200 25 re f 0 g\n" + PRE + f"{colour} " + TWO + "0 g\n" + POST
        never_ok_22(page(c))


def test_black_text_on_a_grey_band_still_reads():
    c = "0.85 g 60 590 200 25 re f 0 g\n" + PRE + TWO + POST
    assert ("ok", WRONG) in speeches(page(c))


def test_black_text_inside_the_box_of_a_black_shape_but_not_on_it_still_reads():
    # a black triangle whose corner box holds the text, but whose ink does not reach it
    c = "0 g 60 560 m 260 560 l 60 590 l h f\n" + PRE + TWO + POST
    assert ("ok", WRONG) in speeches(page(c))


# --- a pen line over part of a letter (found while checking round 4) ---------------------------------------------

def test_short_white_pen_lines_over_the_upright_of_a_plus_are_never_ok():
    cx = HYPHEN_X + 0.292 * EM
    base = text("Solve 3x + 7 = 22 for x.")
    upright = f"1 G 1 w {cx:.3f} 600.96 m {cx:.3f} 603.72 l {cx:.3f} 604.8 m {cx:.3f} 607.44 l S\n"
    never_ok(page(base + upright), WRONG)
    across = f"1 G 3 w {HYPHEN_X:.3f} 602.16 m {HYPHEN_X + 7.2:.3f} 602.16 l " \
             f"{HYPHEN_X:.3f} 606.36 m {HYPHEN_X + 7.2:.3f} 606.36 l S\n"
    never_ok(page(base + across), WRONG)


def test_an_underline_stroked_under_the_text_still_reads():
    assert ("ok", WRONG) in speeches(page(PRE + TWO + POST + "0 G 0.6 w 72 598 m 200 598 l S\n"))


def test_a_curve_stroked_beside_the_text_is_followed_not_cut_short():
    # an open curve passing beside the math: its straight chord would cross the text, the curve does not
    curve = "0.5 G 2 w 150 640 m 300 640 300 560 150 560 c S\n"
    assert ("ok", WRONG) in speeches(page(PRE + TWO + POST + curve))


def test_thin_stroked_boxes_over_the_upright_of_a_plus_are_never_ok():
    box = f"1 G 1.2 w {HYPHEN_X + 3.504 - 0.6:.3f} 600.96 0 2.76 re {HYPHEN_X + 3.504 - 0.6:.3f} 604.8 0 2.64 re S\n"
    never_ok(page(text("Solve 3x + 7 = 22 for x.") + box), WRONG)


# --- paint of unknown or see-through colour under the text --------------------------------------------------------

def _black_shading(w, p):
    fn = DictionaryObject({NameObject("/FunctionType"): NumberObject(2),
                           NameObject("/Domain"): ArrayObject([NumberObject(0), NumberObject(1)]),
                           NameObject("/C0"): ArrayObject([FloatObject(0)]), NameObject("/C1"): ArrayObject([FloatObject(0)]),
                           NameObject("/N"): NumberObject(1)})
    sh = DictionaryObject({NameObject("/ShadingType"): NumberObject(2), NameObject("/ColorSpace"): NameObject("/DeviceGray"),
                           NameObject("/Coords"): ArrayObject([FloatObject(v) for v in (0, 0, 612, 0)]),
                           NameObject("/Function"): fn})
    p["/Resources"][NameObject("/Shading")] = DictionaryObject({NameObject("/Sh0"): sh})


def test_text_on_a_shading_is_never_ok_whatever_the_fill_colour_says():
    # the fill colour is white, but the shading under the second 2 is black, so the black 2 cannot be seen
    c = f"q 1 g {D - 1} 598 10 14 re W n /Sh0 sh Q\n" + PRE + "0 g " + TWO + POST
    never_ok_22(edit(page(c), _black_shading))


def test_black_text_on_a_see_through_black_box_is_never_ok():
    def alpha(w, p):
        p["/Resources"][NameObject("/ExtGState")] = DictionaryObject({
            NameObject("/A"): DictionaryObject({NameObject("/ca"): FloatObject(0.9)})})
    c = f"q /A gs 0 g {D - 1} 598 10 14 re f Q\n" + PRE + TWO + POST
    never_ok_22(edit(page(c), alpha))


def test_black_text_on_a_see_through_yellow_highlight_still_reads():
    def alpha(w, p):
        p["/Resources"][NameObject("/ExtGState")] = DictionaryObject({
            NameObject("/A"): DictionaryObject({NameObject("/ca"): FloatObject(0.5)})})
    c = "q /A gs 1 1 0 rg 60 590 200 25 re f Q\n" + PRE + TWO + POST
    assert ("ok", WRONG) in speeches(edit(page(c), alpha))
