import pytest

from engine.glyphs import read_pages

from .pdfmaker import make_pdf, simple_font, type0_font

HELV = {"/F1": lambda w: simple_font(w)}


def glyphs_of(content: bytes, fonts=HELV, forms=None):
    return read_pages(make_pdf(content, fonts, forms))[0]


def test_text_position_and_size_from_tm():
    page = glyphs_of(b"BT /F1 10 Tf 1 0 0 1 100 200 Tm (4/5) Tj ET")
    assert [g.ch for g in page.glyphs] == ["4", "/", "5"]
    first, second = page.glyphs[0], page.glyphs[1]
    assert first.origin == pytest.approx((100, 200))
    assert second.origin == pytest.approx((105, 200))  # width 500/1000 * 10 pt
    assert first.size == pytest.approx(10)
    assert first.op.index == 3 and first.op.char == 0 and second.op.char == 1


def test_scaled_matrix_changes_size_and_box():
    page = glyphs_of(b"BT /F1 1 Tf 12 0 0 12 50 60 Tm (7) Tj ET")
    g = page.glyphs[0]
    assert g.size == pytest.approx(12)
    assert g.bbox[0] == pytest.approx(50) and g.bbox[2] == pytest.approx(56)


def test_tj_array_kerning_items_and_rise():
    page = glyphs_of(b"BT /F1 10 Tf 100 100 Td [(2) -1000 (3)] TJ 3 Ts (x) Tj ET")
    two, three, x = page.glyphs
    assert three.origin[0] == pytest.approx(100 + 5 + 10)   # -1000 moves right by one em
    assert three.op.item == 2 and two.op.item == 0
    assert x.origin[1] == pytest.approx(103)


def test_cm_and_q_restore():
    page = glyphs_of(b"q 2 0 0 2 0 0 cm BT /F1 10 Tf 10 10 Td (a) Tj ET Q BT /F1 10 Tf 10 10 Td (b) Tj ET")
    a, b = page.glyphs
    assert a.origin == pytest.approx((20, 20)) and a.size == pytest.approx(20)
    assert b.origin == pytest.approx((10, 10)) and b.size == pytest.approx(10)


def test_word_spacing_only_on_space_and_horizontal_scale():
    page = glyphs_of(b"BT /F1 10 Tf 5 Tw 50 Tz 0 0 Td (a b) Tj ET")
    a, space, b = page.glyphs
    assert space.origin[0] == pytest.approx(2.5)
    assert b.origin[0] == pytest.approx(2.5 + (5 + 5) * 0.5)


def test_leading_operators():
    page = glyphs_of(b"BT /F1 10 Tf 12 TL 0 100 Td (a) Tj T* (b) Tj (c) ' ET")
    assert [round(g.origin[1]) for g in page.glyphs] == [100, 88, 76]


def test_form_xobject_glyphs_are_found_with_their_stream():
    forms = {"/Fm1": (b"BT /F1 10 Tf 0 0 Td (9) Tj ET", [1, 0, 0, 1, 300, 400])}
    page = glyphs_of(b"BT /F1 10 Tf 10 10 Td (1) Tj ET q /Fm1 Do Q", forms=forms)
    one, nine = page.glyphs
    assert one.op.stream == ()
    assert nine.op.stream == ("/Fm1",) and nine.origin == pytest.approx((300, 400))


def test_type0_identity_two_byte_with_tounicode():
    fonts = {"/C1": lambda w: type0_font(w, {0x0011: "4", 0x0012: "+"})}
    page = glyphs_of(b"BT /C1 10 Tf 0 0 Td <00110012> Tj ET", fonts)
    assert [g.ch for g in page.glyphs] == ["4", "+"]
    assert page.glyphs[1].origin[0] == pytest.approx(6)


def test_no_unicode_map_and_made_up_names_give_none():
    fonts = {"/F2": lambda w: simple_font(w, differences=[65, "g12", "two"])}
    page = glyphs_of(b"BT /F2 10 Tf 0 0 Td (AB) Tj ET", fonts)
    assert [g.ch for g in page.glyphs] == [None, "2"]   # /g12 unknown -> None, /two standard -> "2"
    fonts = {"/C2": lambda w: type0_font(w, None)}
    page = glyphs_of(b"BT /C2 10 Tf 0 0 Td <0011> Tj ET", fonts)
    assert page.glyphs[0].ch is None


def _embedded(writer, ref):
    """The same font with a (dummy) font program in the file, so its glyph shapes are its own."""
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    descriptor = DictionaryObject({NameObject("/Type"): NameObject("/FontDescriptor"),
                                   NameObject("/FontFile2"): writer._add_object(DecodedStreamObject())})
    ref.get_object()[NameObject("/FontDescriptor")] = writer._add_object(descriptor)
    return ref


def test_tounicode_says_what_a_glyph_with_a_made_up_name_is():
    fonts = {"/F3": lambda w: _embedded(w, simple_font(w, differences=[65, "g12"], to_unicode={65: "\u03c0"}))}
    page = glyphs_of(b"BT /F3 10 Tf 0 0 Td (A) Tj ET", fonts)
    assert page.glyphs[0].ch == "\u03c0"


def test_tounicode_and_encoding_disagreeing_on_a_letter_give_none():
    # Reviewer round 7: named y and mapped to x, or named pi and mapped to p, was read as the map says.
    fonts = {"/F3": lambda w: _embedded(w, simple_font(w, to_unicode={65: "\u03c0"}))}
    page = glyphs_of(b"BT /F3 10 Tf 0 0 Td (A) Tj ET", fonts)
    assert page.glyphs[0].ch is None


def test_a_font_the_viewer_supplies_draws_by_its_code_so_a_different_text_map_gives_none():
    # Helvetica is not in the file: the viewer draws its own A, whatever the text map says.
    fonts = {"/F3": lambda w: simple_font(w, to_unicode={65: "\u03c0"})}
    page = glyphs_of(b"BT /F3 10 Tf 0 0 Td (A) Tj ET", fonts)
    assert page.glyphs[0].ch is None


def test_tounicode_and_encoding_disagreeing_on_a_sign_give_none():
    # The glyph is named A but the text map says minus: nobody can tell which one is drawn.
    fonts = {"/F3": lambda w: simple_font(w, to_unicode={65: "\u2212"})}
    page = glyphs_of(b"BT /F3 10 Tf 0 0 Td (A) Tj ET", fonts)
    assert page.glyphs[0].ch is None


def test_bars_rect_and_stroked_line_found_white_marked():
    page = glyphs_of(b"0 g 100 100 20 0.8 re f 1 w 200 300 m 230 300 l S 1 g 50 50 30 0.5 re f 0 g 10 10 300 300 re f")
    kinds = [(ln.kind, ln.visible) for ln in page.lines]
    assert kinds == [("hbar", True), ("hbar", True), ("hbar", False)]
    rect = page.lines[0]
    assert rect.bbox == pytest.approx((100, 100, 120, 100.8))
    assert rect.op.index == 2 and rect.start == 1
    assert page.lines[1].thickness == pytest.approx(1)


def test_clip_path_is_not_a_bar():
    page = glyphs_of(b"100 100 20 0.8 re W n")
    assert page.lines == []


def test_root_sign_polyline_is_kept_as_path():
    page = glyphs_of(b"0.6 w 100 105 m 103 100 l 106 115 l 140 115 l S")
    assert [ln.kind for ln in page.lines] == ["path"]


def test_marked_content_mcid_recorded():
    page = glyphs_of(b"/P <</MCID 3>> BDC BT /F1 10 Tf 0 0 Td (a) Tj ET EMC BT /F1 10 Tf (b) Tj ET")
    assert [g.mcid for g in page.glyphs] == [3, None]


def test_invisible_render_mode_flagged():
    page = glyphs_of(b"BT /F1 10 Tf 3 Tr (a) Tj 0 Tr (b) Tj ET")
    assert [g.visible for g in page.glyphs] == [False, True]
