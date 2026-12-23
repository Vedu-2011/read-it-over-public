"""The checker must pass good trees and catch trees broken on purpose."""
import copy
from pathlib import Path

import pytest

import engine
from engine.check import check
from engine.glyphs import read_pages
from engine.rules import find_expressions
from engine.tree import leaf

from .pdfmaker import make_pdf, simple_font
from .test_rules import FONTS, frac

DATA = Path.home() / "Hackathons/_data/forge"


def one(content: bytes, fonts=FONTS):
    page = read_pages(make_pdf(content, fonts))[0]
    (expr,) = find_expressions(page)
    return page, expr


def run(page, expr, tree):
    return check(page, expr.glyphs, expr.lines, tree, expr.bbox)


MIXED = b"BT /F1 12 Tf 100 600 Td (12) Tj ET\n" + frac(112, 603, "1", "4", size=10)
POWER = b"BT /F1 12 Tf 100 600 Td (5) Tj /F1 7 Tf 6 5 Td (2) Tj ET\n"
SUM = b"BT /F1 12 Tf 100 600 Td (3 + ) Tj ET\n" + frac(118, 603, "1", "4")


@pytest.mark.parametrize("content", [MIXED, POWER, SUM, frac(100, 600, "12", "25")])
def test_good_trees_pass(content):
    page, expr = one(content)
    result = run(page, expr, expr.tree)
    assert result.status == "ok", result.problems


def test_swapping_top_and_bottom_is_caught():
    page, expr = one(frac(100, 600, "3", "4"))
    bad = copy.deepcopy(expr.tree)
    bad["n"], bad["d"] = bad["d"], bad["n"]
    result = run(page, expr, bad)
    assert (result.status, result.why) == ("cant_tell", "layout_mismatch")


def test_dropping_a_glyph_is_caught():
    page, expr = one(MIXED)
    bad = copy.deepcopy(expr.tree)
    bad["w"] = leaf("num", "1", bad["w"]["g"][:1])      # forget the "2" of "12"
    result = run(page, expr, bad)
    assert (result.status, result.why) == ("cant_tell", "glyph_unused")


def test_using_a_glyph_twice_is_caught():
    page, expr = one(SUM)
    bad = copy.deepcopy(expr.tree)
    bad["c"].append(copy.deepcopy(bad["c"][0]))
    result = run(page, expr, bad)
    assert result.why == "glyph_unused"
    assert any("used twice" in p for p in result.problems)


def test_power_turned_into_subscript_is_caught():
    page, expr = one(POWER)
    bad = {"t": "sub", "b": expr.tree["b"], "s": expr.tree["e"]}
    assert run(page, expr, bad).why == "layout_mismatch"


def test_row_out_of_order_is_caught():
    page, expr = one(SUM)
    bad = copy.deepcopy(expr.tree)
    bad["c"] = list(reversed(bad["c"]))
    assert run(page, expr, bad).why == "layout_mismatch"


def test_mark_left_out_of_the_region_is_caught():
    page, expr = one(SUM)
    plus = next(c for c in expr.tree["c"] if c["t"] == "op")
    glyphs = [i for i in expr.glyphs if i not in plus["g"]]
    bad = copy.deepcopy(expr.tree)
    bad["c"] = [c for c in bad["c"] if c["t"] != "op"]
    result = check(page, glyphs, expr.lines, bad, expr.bbox)
    assert result.why == "glyph_unused"
    assert any("sits inside the expression" in p for p in result.problems)


def test_symbol_without_character_is_unknown():
    fonts = {"/F1": lambda w: simple_font(w, width=500), "/F2": lambda w: simple_font(w, width=500,
             differences=[49, "g17"])}
    content = b"BT /F2 12 Tf 101 602.5 Td (1) Tj ET\n100 600 8 0.75 re f\nBT /F1 12 Tf 101 590 Td (4) Tj ET\n"
    page, expr = one(content, fonts)
    result = run(page, expr, expr.tree)
    assert (result.status, result.why) == ("cant_tell", "unknown_symbol")


def test_speech_that_reads_back_differently_is_caught():
    page = read_pages(make_pdf(b"BT /F1 12 Tf 100 600 Td (20 3) Tj ET\n", FONTS))[0]
    g = [x.i for x in page.glyphs if x.ch and x.ch.strip()]
    tree = {"t": "row", "c": [leaf("num", "20", g[:2]), leaf("num", "3", g[2:])]}
    from engine.rules import Box, vbox
    box = vbox(page.glyphs[g[0]]).union(vbox(page.glyphs[g[-1]]))
    result = check(page, g, [], tree, box)
    assert result.why == "low_confidence"           # "twenty three" reads back as 23


@pytest.mark.skipif(not (DATA / "ny2023g3.pdf").exists(), reason="dev PDF not on this computer")
def test_read_page9_gives_contract_readings():
    readings = engine.read((DATA / "ny2023g3.pdf").read_bytes(), "ny2023g3", pages=[9])
    assert [r["speech"] for r in readings] == ["four fourths", "two over one", "two halves",
                                               "four over one", "four halves"]
    for r in readings:
        assert r["status"] == "ok" and r["why"] is None
        assert set(r) >= {"doc", "page", "id", "bbox", "glyphs", "tree", "speech", "mathml", "status", "why",
                          "confidence"}
        assert r["mathml"].startswith("<math") and r["id"].startswith("p9-e")


@pytest.mark.skipif(not (DATA / "ny2023g3.pdf").exists(), reason="dev PDF not on this computer")
def test_over_style_gives_massachusetts_wording():
    readings = engine.read((DATA / "ny2023g3.pdf").read_bytes(), "ny2023g3", pages=[9], fraction_style="over")
    assert [r["speech"] for r in readings] == ["four over four", "two over one", "two over two",
                                               "four over one", "four over two"]
