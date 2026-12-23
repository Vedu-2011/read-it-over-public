"""engine.read(mode="model"), the DEV cut picker and the wording-tolerant scorer."""
from pathlib import Path

import pytest

import engine
from engine.dev.dev_table import cut_curve, pick_cut
from engine.dev.wording import tolerant
from engine.glyphs import read_pages
from engine.reader import _apply_cut
from engine.check import CheckResult

from .pdfmaker import make_pdf
from .test_check import MIXED, POWER, SUM
from .test_rules import FONTS, frac

DATA = Path.home() / "Hackathons/_data/forge"


@pytest.mark.parametrize("content, words", [
    (MIXED, "twelve and one fourth"), (POWER, "five squared"), (SUM, "three plus one fourth"),
    (frac(100, 600, "12", "25"), "twelve over twenty five")])
def test_model_mode_reads_simple_pages(content, words):
    (r,) = engine.read(make_pdf(content, FONTS), mode="model")
    assert r["mode"] == "model"
    assert r["speech"] == words
    assert 0.0 <= r["confidence"] <= 1.0


def test_bad_mode_is_refused():
    with pytest.raises(ValueError):
        engine.read(make_pdf(POWER, FONTS), mode="guess")


def test_cut_turns_a_passing_reading_into_cant_tell():
    ok = CheckResult("ok", None, [], "two")
    assert _apply_cut(ok, 0.95, 0.9).status == "ok"
    low = _apply_cut(ok, 0.5, 0.9)
    assert low.status == "cant_tell" and low.why == "low_confidence" and low.speech == "two"
    assert _apply_cut(ok, 0.1, None).status == "ok"


def test_cut_picker_prefers_fewer_wrong_answers():
    raw = [{"confidence": 0.99, "check_ok": True, "exact": True},
           {"confidence": 0.98, "check_ok": True, "exact": True},
           {"confidence": 0.60, "check_ok": True, "exact": False},
           {"confidence": 0.95, "check_ok": False, "exact": True}]
    curve = cut_curve(raw)
    assert curve[0] == {"cut": 0.0, "answered": 3, "exact": 2, "wrong": 1, "eligible": 4, "utility": -1}
    assert pick_cut(curve) == 0.95       # lowest cut that drops the 0.60 mistake


def test_tolerant_wording_keeps_meaning():
    assert tolerant("five left parenthesis two k right parenthesis") == "five open parenthesis two k close parenthesis"
    assert tolerant("3 twelfths") == tolerant("3 over 12")
    assert tolerant("seven and one over two") == tolerant("seven one over two")
    assert tolerant("y is less than 3") == tolerant("y < 3")
    assert tolerant("x to the power of 2 end power") == tolerant("x^2")
    assert tolerant("f of x") == tolerant("f(x)")
    # never merged: they mean different things
    assert tolerant("x to the power of two plus one end power") != tolerant("x to the power of two plus one")
    assert tolerant("square root of five end root plus two") != tolerant("square root of five plus two")


@pytest.mark.skipif(not (DATA / "ny2023g3.pdf").exists(), reason="dev PDF not on this computer")
def test_model_mode_on_ny_question_16():
    readings = engine.read((DATA / "ny2023g3.pdf").read_bytes(), "ny2023g3", pages=[9], mode="model")
    assert [r["speech"] for r in readings] == ["four fourths", "two over one", "two halves",
                                               "four over one", "four halves"]
