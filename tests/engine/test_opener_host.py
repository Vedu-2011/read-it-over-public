"""A tall "(" or "{" whose box stands higher than the formula it opens is still read before that formula (fh4 job 070).

Math fonts draw big brackets and braces with boxes that sit above the formula's own height, so the old rule (half
the glyph's height inside the formula's height) passed over them and read the formula after the item label, before
its own bracket: "1. three eighths (". These pages put a size 30 "(" before a stacked 3/8 at several heights.
"""
import pytest

import engine
from engine.dev.reading_order import reading_order
from engine.fix import fix

from .pdfmaker import make_pdf, simple_font
from .test_rules import FONTS, frac


def _page(bracket_y: float) -> bytes:
    """"1." then a size 30 "(" with its baseline at bracket_y, the fraction 3/8 (height 593.1 to 613.9), a ")"."""
    return make_pdf(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n"
                    + f"BT /F1 30 Tf 92 {bracket_y} Td (\\() Tj ET\n".encode()
                    + frac(110, 603, "3", "8")
                    + f"BT /F1 30 Tf 120 {bracket_y} Td (\\)) Tj ET\n".encode()
                    + b"BT /F1 12 Tf 72 560 Td (Next line.) Tj ET\n", FONTS)


def _order(bracket_y: float) -> list[str]:
    pdf = _page(bracket_y)
    readings = engine.read(pdf, "test")
    assert [(r["speech"], r["status"]) for r in readings] == [("three eighths", "ok")]
    out, _ = fix(pdf, readings, {})
    return reading_order(out, 1)["reading_order"]


# box bottom 4.5 pt below the baseline: 604 and 611.5 overlap the fraction by less than half the bracket's height;
# 614.5 ends 0.6 pt above the fraction's top, as the "{" on ORCCA page 283 does
@pytest.mark.parametrize("bracket_y", [608.5, 616.0, 619.0])
def test_a_raised_bracket_is_read_before_its_formula(bracket_y):
    assert _order(bracket_y) == ["1.", "(", "[math] three eighths", ")", "Next line."]


def test_a_bracket_clearly_above_the_formula_is_not_its_host():
    # box bottom 620.5 pt: 6.6 pt (0.22 em) above the fraction, more than the 0.05 em touch allowed
    assert _order(625.0) == ["1.", "[math] three eighths", "(", ")", "Next line."]


@pytest.mark.parametrize("line_y", [617.0, 616.0, 615.5])
def test_a_text_bracket_on_the_line_above_is_not_the_host(line_y):
    # a fresh reviewer's page: "See (note)" a little above "1." and a stacked 3/8; the "(" is text size, not as tall
    # as the fraction, so it only counts when half of it sits inside the fraction's height, as before
    pdf = make_pdf(f"BT /F1 12 Tf 60 {line_y} Td (See) Tj ET\n".encode()
                   + f"BT /F1 12 Tf 98 {line_y} Td (\\(note\\)) Tj ET\n".encode()
                   + b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n"
                   + frac(110, 603, "3", "8")
                   + b"BT /F1 12 Tf 72 570 Td (Next line.) Tj ET\n", FONTS)
    readings = engine.read(pdf, "test")
    out, _ = fix(pdf, readings, {})
    assert reading_order(out, 1)["reading_order"] == ["See", "(note)", "1.", "[math] three eighths", "Next line."]


def _fixed_order(ops: bytes) -> list[str]:
    pdf = make_pdf(ops, FONTS)
    readings = engine.read(pdf, "test")
    out, _ = fix(pdf, readings, {})
    return reading_order(out, 1)["reading_order"]


@pytest.mark.parametrize("line_y", [617.0, 616.0, 615.5])
def test_a_text_bracket_followed_by_another_formula_is_not_the_host(line_y):
    # a fourth reviewer's page: "See (" ends its run and the next glyph drawn is a fraction far away, not the 3/8
    order = _fixed_order(f"BT /F1 12 Tf 60 {line_y} Td (See \\() Tj ET\n".encode()
                         + frac(300, 450, "1", "2")
                         + b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + frac(110, 603, "3", "8")
                         + b"BT /F1 12 Tf 72 570 Td (Next line.) Tj ET\n")
    assert order.index("1.") < order.index("[math] three eighths")
    assert order.index("[math] three eighths") == order.index("1.") + 1


def test_a_bracket_with_a_space_after_it_in_its_run_is_still_the_host():
    assert _fixed_order(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + b"BT /F1 30 Tf 92 616 Td (\\( ) Tj ET\n"
                        + frac(110, 603, "3", "8") + b"BT /F1 30 Tf 120 616 Td (\\)) Tj ET\n"
                        + b"BT /F1 12 Tf 72 560 Td (Next line.) Tj ET\n") == \
        ["1.", "(", "[math] three eighths", ")", "Next line."]


def test_a_bracket_drawn_after_its_formula_is_still_the_host():
    assert _fixed_order(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + frac(110, 603, "3", "8")
                        + b"BT /F1 30 Tf 92 616 Td (\\() Tj ET\n" + b"BT /F1 30 Tf 120 616 Td (\\)) Tj ET\n"
                        + b"BT /F1 12 Tf 72 560 Td (Next line.) Tj ET\n") == \
        ["1.", "(", "[math] three eighths", ")", "Next line."]


@pytest.mark.parametrize("line_y", [617.0, 616.0, 615.5])
def test_a_text_bracket_drawn_right_after_a_formula_is_not_its_host(line_y):
    # a fifth reviewer's page: "(note)" on the line above is drawn right after the 3/8; its "(" is followed by a letter
    assert _fixed_order(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + frac(110, 603, "3", "8")
                        + f"BT /F1 12 Tf 98 {line_y} Td (\\(note\\)) Tj ET\n".encode()
                        + f"BT /F1 12 Tf 60 {line_y} Td (See) Tj ET\n".encode()
                        + b"BT /F1 12 Tf 72 570 Td (Next line.) Tj ET\n")[:3] == ["1.", "[math] three eighths", "(note)"]


def _big(x: float, ch: str) -> bytes:
    return f"BT /F1 30 Tf {x} 616 Td ({ch}) Tj ET\n".encode()


KNOWN_LIMIT = "known limit: a big bracket drawn after its formula, then a word or the next formula (reviewers 6 to 9)"


@pytest.mark.xfail(strict=True, reason=KNOWN_LIMIT)
def test_brackets_drawn_after_their_formulas_followed_by_the_next_formula_stay_the_hosts():
    # a sixth reviewer's page: each "(" is drawn after its fraction, and the 3/8's "(" is followed by the 1/4's digits
    order = _fixed_order(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + frac(110, 603, "3", "8") + _big(92, "\\(")
                         + frac(200, 603, "1", "4") + _big(182, "\\(") + _big(120, "\\)") + _big(210, "\\)")
                         + b"BT /F1 12 Tf 140 600 Td (and) Tj ET\n" + b"BT /F1 12 Tf 72 560 Td (Next line.) Tj ET\n")
    assert order[:5] == ["1.", "(", "[math] three eighths", "(", "[math] one fourth"]


@pytest.mark.xfail(strict=True, reason=KNOWN_LIMIT)
@pytest.mark.parametrize("inside", [b"BT /F1 12 Tf 140 600 Td (cups) Tj ET\n", b"BT /F1 7 Tf 128 612 Td (2) Tj ET\n"])
def test_a_bracket_drawn_after_its_formula_then_a_smaller_word_or_power_stays_the_host(inside):
    # a sixth reviewer's page: the tall "(" is followed by a word or a power in a smaller size, not by its own letters
    order = _fixed_order(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + frac(110, 603, "3", "8") + _big(92, "\\(")
                         + inside + _big(120, "\\)") + b"BT /F1 12 Tf 72 560 Td (Next line.) Tj ET\n")
    assert order[:3] == ["1.", "(", "[math] three eighths"]


ITALIC = {**FONTS, "/F2": lambda w: simple_font(w, base="Helvetica-Oblique", width=500)}


@pytest.mark.parametrize("line_y", [617.0, 616.0, 615.5])
def test_a_text_bracket_before_a_word_in_another_font_is_not_the_host(line_y):
    # a seventh reviewer's page: a roman "(" then an italic "note", as LaTeX's (\emph{note}) draws it, on the line above
    pdf = make_pdf(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + frac(110, 603, "3", "8")
                   + f"BT /F1 12 Tf 98 {line_y} Td (\\() Tj ET\n".encode()
                   + f"BT /F2 12 Tf 104 {line_y} Td (note) Tj ET\n".encode()
                   + f"BT /F1 12 Tf 128 {line_y} Td (\\)) Tj ET\n".encode()
                   + f"BT /F1 12 Tf 60 {line_y} Td (See) Tj ET\n".encode()
                   + b"BT /F1 12 Tf 72 570 Td (Next line.) Tj ET\n", ITALIC)
    out, _ = fix(pdf, engine.read(pdf, "test"), {})
    assert reading_order(out, 1)["reading_order"][:3] == ["1.", "[math] three eighths", "("]


@pytest.mark.parametrize("line_y", [616.0, 615.5])
def test_a_text_bracket_before_another_formula_of_its_size_is_not_the_host(line_y):
    # a seventh reviewer's page: "( 1/2 )" on the line above, its "(" drawn right after the 3/8 and before the 1/2
    order = _fixed_order(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + frac(110, 603, "3", "8")
                         + f"BT /F1 12 Tf 98 {line_y} Td (\\() Tj ET\n".encode() + frac(104, 632, "1", "2")
                         + f"BT /F1 12 Tf 118 {line_y} Td (\\)) Tj ET\n".encode()
                         + f"BT /F1 12 Tf 60 {line_y} Td (See) Tj ET\n".encode()
                         + b"BT /F1 12 Tf 72 570 Td (Next line.) Tj ET\n")
    assert order[:2] == ["1.", "[math] three eighths"]


_ABOVE = {  # an eighth reviewer's text "(" on the line above, drawn right after the 3/8, then a smaller letter
    "small caps (NOTE)": b"BT /F1 12 Tf 98 616 Td (\\() Tj /F1 9.6 Tf (NOTE) Tj /F1 12 Tf (\\)) Tj ET\n",
    "a raised footnote mark": b"BT /F1 12 Tf 98 616 Td (\\() Tj 4 Ts /F1 7 Tf (1) Tj 0 Ts /F1 12 Tf (note\\)) Tj ET\n",
    "a small inline 1/2": b"BT /F1 12 Tf 98 617 Td (\\() Tj ET\n" + frac(104, 620, "1", "2", 8)
                          + b"BT /F1 12 Tf 110 617 Td (\\)) Tj ET\n",
    "a word 1.25% smaller": b"BT /F1 12 Tf 98 616 Td (\\() Tj /F1 11.85 Tf (note\\)) Tj ET\n",
    "a bracket scaled 2% by the page": b"q 1.02 0 0 1.02 0 0 cm BT /F1 12 Tf 96.078 603.922 Td (\\() Tj ET Q\n"
                                       + b"BT /F1 12 Tf 104 616 Td (note\\)) Tj ET\n",
}


@pytest.mark.parametrize("name", list(_ABOVE))
def test_a_text_bracket_no_bigger_than_the_formula_is_not_its_host(name):
    order = _fixed_order(b"BT /F1 12 Tf 72 600 Td (1.) Tj ET\n" + frac(110, 603, "3", "8") + _ABOVE[name]
                         + b"BT /F1 12 Tf 60 616 Td (See) Tj ET\n" + b"BT /F1 12 Tf 72 570 Td (Next line.) Tj ET\n")
    assert order[:2] == ["1.", "[math] three eighths"]


@pytest.mark.parametrize("text, digits", [(10, 7)])
def test_a_text_bracket_above_a_smaller_inline_fraction_is_not_its_host(text, digits):
    # a ninth reviewer's page: inline fractions are drawn smaller than the text, so a text "(" is bigger than the
    # formula; small caps then follow it, as Word draws them
    order = _fixed_order(f"BT /F1 {text} Tf 72 600 Td (1.) Tj ET\n".encode() + frac(90, 603, "3", "8", digits)
                         + f"BT /F1 {text} Tf 84 612 Td (\\() Tj /F1 {0.8 * text} Tf (NOTE) Tj /F1 {text} Tf (\\)) Tj ET\n".encode()
                         + f"BT /F1 {text} Tf 40 612 Td (See) Tj ET\n".encode()
                         + f"BT /F1 {text} Tf 72 570 Td (Next line.) Tj ET\n".encode())
    assert order[:2] == ["1.", "[math] three eighths"]
