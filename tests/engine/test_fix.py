"""engine.fix() must add Formula tags with Alt text and change nothing anyone can see."""
import io
from pathlib import Path

import pytest
from pypdf import PdfReader

import engine
from engine.dev.compare_pixels import compare
from engine.dev.reading_order import reading_order
from engine.dev.verify_fix import formulas_on_page, same_text
from engine.fix import fix
from engine.glyphs import read_pages

from .pdfmaker import make_pdf, simple_font
from .test_rules import FONTS, frac

DATA = Path.home() / "Hackathons/_data/forge"

# Words and math inside ONE text show: "Is 3 + 4 = 7 true" puts the sum and the words in the same Tj.
WORDS_AND_FRACTION = (b"BT /F1 12 Tf 72 700 Td (Shade this part of the shape.) Tj ET\n"
                      + frac(100, 600, "3", "8")
                      + b"BT /F1 12 Tf 72 500 Td [(Which is bigger:) -250 (A or B?)] TJ ET\n")
# Glyphs 556 units wide (Helvetica's digit width): "Ann ate 12" ends at 72 + 10 * 6.672 = 138.7 pt.
FONTS_556 = {"/F1": lambda w: simple_font(w, width=556)}
MIXED_RUN = (b"BT /F1 12 Tf 72 640 Td (Ann ate 12) Tj ET\n" + frac(139, 643, "1", "4", size=10)
             + b"BT /F1 12 Tf 160 640 Td (pies.) Tj ET\n")


def fixed(content: bytes, tmp_path, answers=None, fonts=FONTS):
    pdf = make_pdf(content, fonts)
    readings = engine.read(pdf, "test")
    out, report = fix(pdf, readings, answers or {})
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    return pdf, out, report, readings, a, b


def test_fraction_gets_formula_with_alt_and_page_looks_the_same(tmp_path):
    pdf, out, report, readings, a, b = fixed(WORDS_AND_FRACTION, tmp_path)
    assert [r["speech"] for r in readings] == ["three eighths"]
    assert report["formulas_written"] == ["p1-e1"] and report["struct_tree_created"]
    assert compare(str(a), str(b))["same"]
    text = same_text(pdf, out)
    assert text["pages_with_text_changes"] == []
    (formula,) = formulas_on_page(str(b), 1)
    assert formula["alt"] == "three eighths" and len(formula["mcids"]) == 1   # top, bottom and bar in one piece


def test_new_tree_is_valid(tmp_path):
    _, out, _, _, _, b = fixed(WORDS_AND_FRACTION, tmp_path)
    reader = PdfReader(io.BytesIO(out))
    root = reader.trailer["/Root"]
    tree = root["/StructTreeRoot"]
    assert root["/MarkInfo"]["/Marked"] == True  # noqa: E712 (pypdf BooleanObject)
    page = reader.pages[0]
    nums = tree["/ParentTree"]["/Nums"]
    key = page["/StructParents"]
    parents = dict(zip(nums[::2], nums[1::2]))[key].get_object()
    # every MCID on the page has exactly one parent entry, and that parent points back to the page
    mcids = sorted({g.mcid for g in read_pages(out)[0].glyphs if g.mcid is not None})
    assert mcids and len(parents) >= max(mcids) + 1
    for m in mcids:
        elem = parents[m].get_object()
        assert m in [k for k in (elem["/K"] if isinstance(elem["/K"], list) else [elem["/K"]])]
    assert tree["/ParentTreeNextKey"] == key + 1


def test_mixed_number_inside_a_sentence(tmp_path):
    pdf, out, report, readings, a, b = fixed(MIXED_RUN, tmp_path, fonts=FONTS_556)
    assert [r["speech"] for r in readings] == ["twelve and one fourth"]
    assert compare(str(a), str(b))["same"]
    # the text block is closed before the "1" and opened again in the same place: the numbers for that place are worked
    # out, so they are the same to a millionth of a point and not to the last bit
    before, after = read_pages(pdf)[0].glyphs, read_pages(out)[0].glyphs
    assert [g.ch for g in before] == [g.ch for g in after]
    assert all(g.bbox == pytest.approx(h.bbox, abs=1e-6) for g, h in zip(before, after))
    (formula,) = formulas_on_page(str(b), 1)
    assert formula["alt"] == "twelve and one fourth"
    # "Ann ate " stays outside the formula: the show was split, so the formula owns only "1", "2" and the fraction
    glyphs = read_pages(out)[0].glyphs
    inside = {g.mcid for g in glyphs if g.ch in "1 2 4".split()}
    words = {g.mcid for g in glyphs if g.ch.isalpha()}
    assert inside <= set(formula["mcids"]) and not (words & set(formula["mcids"]))


@pytest.mark.xfail(strict=True, reason="known PDFium edge case: when every glyph is exactly 500 units wide at "
                   "12 pt, glyphs sit on half pixels at 150 dpi and splitting one Tj into two moves the '1' by a pixel")
def test_split_on_a_half_pixel_moves_a_glyph(tmp_path):
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(make_pdf(b"BT /F1 12 Tf 72 640 Td (Ann ate 12) Tj ET\n", FONTS))
    b.write_bytes(make_pdf(b"BT /F1 12 Tf 72 640 Td (Ann ate ) Tj (12) Tj ET\n", FONTS))
    assert compare(str(a), str(b))["same"]


# The sentence is drawn first in one show; the fraction is drawn after it but sits between "to" and "?".
SENTENCE_THEN_FRACTION = (b"BT /F1 12 Tf 72 600 Td (Which is equal to     ? Pick one.) Tj ET\n"
                          + frac(180, 603, "4", "4"))   # "Which is equal to" ends at 174 pt, "?" starts at 204


def test_formula_is_read_where_it_sits_not_where_it_is_drawn(tmp_path):
    pdf, out, report, readings, a, b = fixed(SENTENCE_THEN_FRACTION, tmp_path)
    assert [r["speech"] for r in readings] == ["four fourths"]
    assert compare(str(a), str(b))["same"]
    order = reading_order(out, 1)["reading_order"]
    assert order == ["Which is equal to", "[math] four fourths", "? Pick one."]
    assert report["pages_tagged"][0]["formulas_after_host_text"] == 1


def test_answers_replace_or_rescue_words(tmp_path):
    _, _, report, readings, _, b = fixed(WORDS_AND_FRACTION, tmp_path, {"p1-e1": "three eighths"})
    assert formulas_on_page(str(b), 1)[0]["alt"] == "three eighths"


def test_cant_tell_is_skipped_not_guessed(tmp_path):
    pdf = make_pdf(WORDS_AND_FRACTION, FONTS)
    readings = [{**r, "status": "cant_tell", "why": "low_confidence"} for r in engine.read(pdf, "t")]
    out, report = fix(pdf, readings)
    assert report["formulas_written"] == []
    assert report["formulas_skipped"] == [{"id": "p1-e1", "why": "low_confidence"}]


def test_already_tagged_page_is_left_alone(tmp_path):
    pdf = make_pdf(WORDS_AND_FRACTION, FONTS)
    once, _ = fix(pdf, engine.read(pdf, "t"))
    twice, report = fix(once, engine.read(once, "t"))
    assert report["pages_already_tagged"] == [1]
    assert report["formulas_skipped"][0]["why"] == "page_already_tagged"


def test_pixel_check_does_catch_a_real_change(tmp_path):
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(make_pdf(frac(100, 600, "3", "8"), FONTS))
    b.write_bytes(make_pdf(frac(100, 600, "3", "9"), FONTS))
    assert not compare(str(a), str(b))["same"]


@pytest.mark.skipif(not (DATA / "ny2023g3.pdf").exists(), reason="dev PDF not on this computer")
def test_page9_dev_fix(tmp_path):
    pdf = (DATA / "ny2023g3.pdf").read_bytes()
    out, report = fix(pdf, engine.read(pdf, "ny2023g3", pages=[9]))
    b = tmp_path / "fixed.pdf"
    b.write_bytes(out)
    assert [f["alt"] for f in formulas_on_page(str(b), 9)] == [
        "four fourths", "two over one", "two halves", "four over one", "four halves"]
    assert same_text(pdf, out)["pages_with_text_changes"] == []


ROOT_FONTS = {**FONTS, "/F2": lambda w: simple_font(w, width=550, differences=[33, "radical"])}
ROOT_IN_SENTENCE = (b"BT /F1 12 Tf 72 600 Td (Find ) Tj ET\n"
                    b"BT /F2 12 Tf 100 600 Td (!) Tj ET\n"          # code 33 = radical sign
                    b"106.6 609.5 13 0.6 re f\n"                     # its top bar
                    b"BT /F1 12 Tf 107.5 600 Td (16) Tj ET\n"
                    b"BT /F1 12 Tf 125 600 Td (now.) Tj ET\n")
POWER_IN_SENTENCE = b"BT /F1 12 Tf 72 600 Td (So 5) Tj /F1 7 Tf 24 5 Td (2) Tj /F1 12 Tf 6 -5 Td ( is big.) Tj ET\n"


def test_square_root_bar_goes_inside_the_formula(tmp_path):
    pdf, out, report, readings, a, b = fixed(ROOT_IN_SENTENCE, tmp_path, fonts=ROOT_FONTS)
    assert [(r["speech"], r["status"]) for r in readings] == [("square root of sixteen", "ok")]
    assert compare(str(a), str(b))["same"]
    (formula,) = formulas_on_page(str(b), 1)
    assert len(formula["mcids"]) == 1                       # radical, bar and digits in one piece
    assert reading_order(out, 1)["reading_order"] == ["Find", "[math] square root of sixteen", "now."]


def test_power_inside_one_text_block(tmp_path):
    pdf, out, report, readings, a, b = fixed(POWER_IN_SENTENCE, tmp_path)
    assert [(r["speech"], r["status"]) for r in readings] == [("five squared", "ok")]
    assert compare(str(a), str(b))["same"]
    assert same_text(pdf, out)["pages_with_text_changes"] == []
    assert reading_order(out, 1)["reading_order"] == ["So", "[math] five squared", "is big."]
