"""Job 040 step 6: broken drawing commands (found by engine/dev/fuzz.py) never crash read() or fix(), and never give an
ok reading, because where things sit on such a page cannot be trusted."""
import engine
from engine.fix import BROKEN_WHY, fix
from engine.glyphs import read_pages

from .pdfmaker import make_pdf
from .test_finder import FONTS
from .test_fix import compare

GOOD = b"BT /F1 12 Tf 72 700 Td (Solve y = 3x + 2 now.) Tj ET\n"


def test_a_command_with_too_few_numbers_makes_the_page_cant_tell():
    pdf = make_pdf(GOOD + b"100 200 m 150 l S\n", FONTS)
    assert read_pages(pdf)[0].broken == 1
    [r] = engine.read(pdf, "t")
    assert r["status"] == "cant_tell" and r["why"] == "page_commands_broken"
    assert r["speech"] == "y equals three x plus two"      # the words are kept for a person to confirm


def test_a_command_with_too_many_numbers_is_broken_too():
    pdf = make_pdf(b"1 0 0 1 0 0 9 cm\n" + GOOD, FONTS)
    assert read_pages(pdf)[0].broken == 1
    assert [r["status"] for r in engine.read(pdf, "t")] == ["cant_tell"]


def test_a_word_where_a_number_belongs_is_broken():
    pdf = make_pdf(GOOD.replace(b"12 Tf", b"/Big Tf"), FONTS)
    assert read_pages(pdf)[0].broken == 1


def test_a_stream_that_cannot_be_parsed_does_not_crash():
    pdf = make_pdf(GOOD + b"BT ] /F1 12 Tf ET\n", FONTS)
    page = read_pages(pdf)[0]
    assert page.broken >= 1
    assert all(r["status"] != "ok" for r in engine.read(pdf, "t"))


def test_fix_leaves_a_broken_page_alone_and_says_why(tmp_path):
    pdf = make_pdf(GOOD + b"100 200 m 150 l S\n", FONTS)
    readings = engine.read(pdf, "t")
    out, report = fix(pdf, readings, answers={readings[0]["id"]: "y equals three x plus two"})
    assert report["formulas_written"] == []
    assert report["pages_not_fixed"] == [{"page": 1, "formulas": [readings[0]["id"]], "why": BROKEN_WHY}]
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    assert compare(str(a), str(b))["same"]


def test_text_drawn_at_size_zero_does_not_crash():
    pdf = make_pdf(b"BT /F1 0 Tf 72 700 Td (x = 3) Tj ET\n", FONTS)
    engine.read(pdf, "t")


def test_a_good_page_is_not_broken():
    pdf = make_pdf(GOOD + b"0.5 w 72 600 m 300 600 l S q 1 0 0 1 10 10 cm Q\n", FONTS)
    assert read_pages(pdf)[0].broken == 0
    assert [r["status"] for r in engine.read(pdf, "t")] == ["ok"]
