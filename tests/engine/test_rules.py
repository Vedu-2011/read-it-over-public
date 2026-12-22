"""Rules engine on hand-made PDFs (answers known by construction) plus the page 9 dev check."""
from pathlib import Path

import pytest

from engine.glyphs import read_pages
from engine.rules import find_expressions
from engine.speech import to_speech
from engine.tree import canonical, glyph_ids

from .pdfmaker import make_pdf, simple_font

FONTS = {"/F1": lambda w: simple_font(w, width=500)}
DATA = Path.home() / "Hackathons/_data/forge"


def page(content: bytes):
    return read_pages(make_pdf(content, FONTS))[0]


def frac(x: float, y: float, top: str, bottom: str, size: int = 12) -> bytes:
    """Numerator above a 0.75 pt bar at y, denominator below, all centred on x."""
    w = 0.5 * size * max(len(top), len(bottom))
    bar = f"{x:.2f} {y:.2f} {w + 2:.2f} 0.75 re f\n"
    tx = lambda s: x + 1 + (w - 0.5 * size * len(s)) / 2
    return (bar + f"BT /F1 {size} Tf {tx(top):.2f} {y + 2.5:.2f} Td ({top}) Tj ET\n"
            f"BT /F1 {size} Tf {tx(bottom):.2f} {y - 0.7 * size - 1.5:.2f} Td ({bottom}) Tj ET\n").encode()


def speeches(content: bytes) -> list[str]:
    return [to_speech(e.tree) for e in find_expressions(page(content))]


def test_simple_fraction_is_read_as_over():
    assert speeches(frac(100, 600, "3", "4")) == ["three over four"]


def test_two_digit_parts():
    assert speeches(frac(100, 600, "12", "25")) == ["twelve over twenty five"]


def test_blank_line_with_nothing_below_is_not_a_fraction():
    content = b"BT /F1 12 Tf 100 600 Td (Write it here) Tj ET\n150 590 60 0.75 re f\n"
    assert speeches(content) == []


def test_words_above_and_below_a_rule_are_not_a_fraction():
    content = (b"BT /F1 12 Tf 100 604 Td (Name) Tj ET\n98 600 30 0.75 re f\n"
               b"BT /F1 12 Tf 100 590 Td (Date) Tj ET\n")
    assert speeches(content) == []


def test_mixed_number_whole_touching_the_bar():
    # whole number "2" ends at x=106, bar starts at x=106
    content = b"BT /F1 12 Tf 100 600 Td (2) Tj ET\n" + frac(106, 603, "1", "2", size=10)
    assert speeches(content) == ["two and one over two"]


def test_fraction_with_operators_around_it():
    content = (b"BT /F1 12 Tf 100 600 Td (3 + ) Tj ET\n" + frac(118, 603, "1", "4") +
               b"BT /F1 12 Tf 126 600 Td ( = n) Tj ET\n")
    assert speeches(content) == ["three plus one over four equals n"]


def test_number_line_labels_are_not_one_expression():
    content = (b"BT /F1 12 Tf 100 600 Td (4) Tj ET\n" + frac(106, 603, "1", "2", size=10) +
               b"BT /F1 12 Tf 130 600 Td (5) Tj ET\n" + b"BT /F1 12 Tf 160 600 Td (6) Tj ET\n" +
               frac(166, 603, "1", "2", size=10))
    assert speeches(content) == ["four and one over two", "six and one over two"]


def test_power_is_small_raised_digit():
    content = b"BT /F1 12 Tf 100 600 Td (5) Tj /F1 7 Tf 6 5 Td (2) Tj ET\n"
    assert speeches(content) == ["five squared"]


def test_ordinal_suffix_is_not_a_power():
    content = b"BT /F1 12 Tf 100 600 Td (3) Tj /F1 7 Tf 6 5 Td (rd) Tj ET\n"
    assert speeches(content) == []


def test_every_glyph_in_region_used_once():
    content = b"BT /F1 12 Tf 100 600 Td (3 + ) Tj ET\n" + frac(118, 603, "1", "4")
    (e,) = find_expressions(page(content))
    used = glyph_ids(e.tree)
    assert sorted(used) == e.glyphs and len(used) == len(set(used))


@pytest.mark.skipif(not (DATA / "ny2023g3.pdf").exists(), reason="dev PDF not on this computer")
def test_dev_page9_question16_fractions_in_order():
    pc = read_pages((DATA / "ny2023g3.pdf").read_bytes(), [9])[0]
    got = [to_speech(e.tree) for e in find_expressions(pc)]
    assert got == ["four over four", "two over one", "two over two", "four over one", "four over two"]
    assert all(canonical(e.tree)[0] == "frac" for e in find_expressions(pc))
