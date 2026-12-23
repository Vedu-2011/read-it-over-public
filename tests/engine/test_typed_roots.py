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
    """The rule covers 16 and the 4 sits after it. More likely the typist made the rule too short, so not ok."""
    content = SIGN + b"BT /F1 12 Tf 106.6 606.3 Td (--) Tj ET\nBT /F1 12 Tf 107.5 600 Td (164) Tj ET\n"
    assert [s for s in said(content) if s[0] == "ok"] == []


def test_a_letter_right_after_a_typed_rule_is_cant_tell():
    content = SIGN + RULE + b"BT /F1 12 Tf 107.5 600 Td (16) Tj ET\nBT /F1 12 Tf 125 600 Td (x) Tj ET\n"
    assert [s for s in said(content) if s[0] == "ok"] == []


def test_a_drawn_root_with_a_letter_after_it_says_where_the_root_ends():
    content = SIGN + b"106.6 609.5 12 0.6 re f\nBT /F1 12 Tf 107.5 600 Td (16) Tj ET\nBT /F1 12 Tf 121.5 600 Td (x) Tj ET\n"
    assert said(content) == [("ok", "square root of sixteen end root x")]


def test_a_power_with_a_letter_after_it_says_where_the_power_ends():
    """ "two to the power of n x" could be 2^(nx), so the reading says "end power"."""
    content = b"BT /F1 12 Tf 72 600 Td (y = 2) Tj /F1 7 Tf 30 5 Td (n) Tj /F1 12 Tf 6 -5 Td (x) Tj ET\n"
    assert said(content) == [("ok", "y equals two to the power of n end power x")]


def test_end_words_read_back_the_same_tree():
    from engine.speech import parse_speech, to_speech
    from engine.tree import canonical
    for text in ["x to the power of twelve end power y to the power of twenty four",
                 "square root of two end root x", "a sub one end sub b sub two"]:
        assert to_speech(parse_speech(text)) == text
    # an inner plain power inside an outer power whose end words come later cannot be read back the same way
    nested = {"t": "sup", "b": {"t": "id", "v": "x", "g": []}, "e": {"t": "row", "c": [
        {"t": "sup", "b": {"t": "id", "v": "y", "g": []}, "e": {"t": "num", "v": "5", "g": []}},
        {"t": "id", "v": "z", "g": []}]}}
    said_text = to_speech(nested)
    try:
        same = canonical(parse_speech(said_text)) == canonical(nested)
    except Exception:
        same = False
    assert not same


def test_typed_rule_is_tagged_inside_the_formula(tmp_path):
    content = (b"BT /F1 12 Tf 72 600 Td (Find ) Tj ET\n" + SIGN + RULE + b"BT /F1 12 Tf 107.5 600 Td (16) Tj ET\n"
               b"BT /F1 12 Tf 130 600 Td (now.) Tj ET\n")
    pdf, out, report, readings, a, b = fixed(content, tmp_path, fonts=ROOT_FONTS)
    assert [(r["speech"], r["status"]) for r in readings] == [("square root of sixteen", "ok")]
    assert compare(str(a), str(b))["same"]
    assert [f["alt"] for f in formulas_on_page(str(b), 1)] == ["square root of sixteen"]
    assert reading_order(out, 1)["reading_order"] == ["Find", "[math] square root of sixteen", "now."]
