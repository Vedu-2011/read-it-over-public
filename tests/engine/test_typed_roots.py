"""Roots whose top line is typed as a row of dashes instead of drawn (New York 2023 grade 8, pages 9 and 22)."""
from engine.dev.reading_order import reading_order
from engine.reader import read

from .pdfmaker import make_pdf, simple_font
from .test_finder import FONTS
from .test_fix import compare, fixed, formulas_on_page

ROOT_FONTS = {**FONTS, "/F2": lambda w: simple_font(w, width=550, differences=[33, "radical"])}
SIGN = b"BT /F2 12 Tf 100 600 Td (!) Tj ET\n"                 # code 33 = radical sign, its top at y 609
RULE = b"BT /F1 12 Tf 106.6 606.3 Td (---) Tj ET\n"           # three dashes whose ink sits at the sign's top


def said(content: bytes) -> list[tuple[str, str]]:
    return [(r["status"], r["speech"]) for r in read(make_pdf(content, ROOT_FONTS))]


def test_dashes_over_the_number_are_the_roots_top_line():
    assert said(SIGN + RULE + b"BT /F1 12 Tf 107.5 600 Td (16) Tj ET\n") == [("ok", "square root of sixteen")]


def test_root_in_a_sentence_and_the_rule_is_not_a_minus_sign():
    content = (b"BT /F1 12 Tf 72 600 Td (Find ) Tj ET\n" + SIGN + RULE + b"BT /F1 12 Tf 107.5 600 Td (16) Tj ET\n"
               b"BT /F1 12 Tf 130 600 Td (now.) Tj ET\n")
    assert said(content) == [("ok", "square root of sixteen")]


def test_a_real_minus_sign_after_the_root_stays_a_minus_sign():
    content = SIGN + RULE + b"BT /F1 12 Tf 107.5 600 Td (16) Tj ET\nBT /F1 12 Tf 127 600 Td (- 3 = 1) Tj ET\n"
    assert said(content) == [("ok", "square root of sixteen minus three equals one")]


def test_dashes_that_do_not_start_at_the_sign_are_not_a_top_line():
    content = SIGN + b"BT /F1 12 Tf 125 606.3 Td (---) Tj ET\nBT /F1 12 Tf 107.5 600 Td (16) Tj ET\n"
    assert [s for s in said(content) if s[0] == "ok"] == []


def test_a_number_sticking_out_past_a_short_rule_is_cant_tell():
    """The rule covers 16 and the 4 sits after it. Said aloud, "square root of sixteen four" sounds like the root of
    164, so it must not be ok."""
    content = SIGN + b"BT /F1 12 Tf 106.6 606.3 Td (--) Tj ET\nBT /F1 12 Tf 107.5 600 Td (164) Tj ET\n"
    assert [s for s in said(content) if s[0] == "ok"] == []


def test_a_drawn_root_with_a_letter_after_it_is_cant_tell():
    content = SIGN + b"106.6 609.5 12 0.6 re f\nBT /F1 12 Tf 107.5 600 Td (16) Tj ET\nBT /F1 12 Tf 121.5 600 Td (x) Tj ET\n"
    assert [s for s in said(content) if s[0] == "ok"] == []


def test_a_power_with_a_letter_after_it_is_cant_tell():
    """ "two to the power of n x" could be 2^(nx)."""
    content = b"BT /F1 12 Tf 72 600 Td (y = 2) Tj /F1 7 Tf 30 5 Td (n) Tj /F1 12 Tf 6 -5 Td (x) Tj ET\n"
    assert [s for s in said(content) if s[0] == "ok"] == []


def test_typed_rule_is_tagged_inside_the_formula(tmp_path):
    content = (b"BT /F1 12 Tf 72 600 Td (Find ) Tj ET\n" + SIGN + RULE + b"BT /F1 12 Tf 107.5 600 Td (16) Tj ET\n"
               b"BT /F1 12 Tf 130 600 Td (now.) Tj ET\n")
    pdf, out, report, readings, a, b = fixed(content, tmp_path, fonts=ROOT_FONTS)
    assert [(r["speech"], r["status"]) for r in readings] == [("square root of sixteen", "ok")]
    assert compare(str(a), str(b))["same"]
    assert [f["alt"] for f in formulas_on_page(str(b), 1)] == ["square root of sixteen"]
    assert reading_order(out, 1)["reading_order"] == ["Find", "[math] square root of sixteen", "now."]
