"""Job fh7 050 step 3d (strict read, item 13): on a page without tags, a question number the file draws last is read
before its question. Nothing that is drawn changes, and every page where the place is not plain keeps its order."""
import io
from pathlib import Path

import pytest

import engine
from engine.dev.compare_pixels import compare
from engine.dev.reading_order import reading_order
from engine.dev.verify_fix import same_text
from engine.fix import fix

from .pdfmaker import make_pdf, simple_font
from .test_added import order

FONTS = {"/F1": lambda w: simple_font(w, width=556)}
SAMPLE = Path(__file__).parents[2] / "web/public/samples/ny2023-grade3-page9.pdf"


def at(x: int, y: int, words: str) -> bytes:
    return b"BT /F1 12 Tf %d %d Td (%s) Tj ET\n" % (x, y, words.encode())


FIRST, SECOND = at(74, 700, "What is the next number?"), at(74, 500, "Which shape has four sides?")
ANSWERS = at(74, 680, "A square") + at(74, 660, "B circle")


def read_as(content: bytes, tmp_path) -> list[str]:
    """What a reader hears, in order, after checking that the page looks and copies the same."""
    pdf = make_pdf(content, FONTS)
    out, _ = fix(pdf, engine.read(pdf, "t"))
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    assert compare(str(a), str(b))["same"] and same_text(pdf, out)["pages_with_text_changes"] == []
    return [t.strip() for t in reading_order(b.read_bytes(), 1)["reading_order"] if t.strip()]


def test_numbers_drawn_last_are_read_before_their_questions(tmp_path):
    late = b"BT /F1 12 Tf 42 700 Td (15) Tj 0 -200 Td (16) Tj 6 -430 Td (Page 8) Tj ET\n"
    assert read_as(FIRST + ANSWERS + SECOND + late, tmp_path) == [
        "15", "What is the next number?", "A square", "B circle", "16", "Which shape has four sides?", "Page 8"]


def test_a_number_set_a_little_lower_than_its_question(tmp_path):
    low = at(42, 693, "15.")
    assert read_as(FIRST + at(74, 670, "A square") + low, tmp_path)[0] == "15."
    assert read_as(FIRST + at(74, 684, "A square") + low, tmp_path)[-1] == "15."     # as near to the line under it


@pytest.mark.parametrize("content", [
    at(42, 700, "15") + FIRST + ANSWERS,                                             # already in its place
    FIRST + ANSWERS + at(42, 600, "15"),                                             # beside no line at all
    FIRST + ANSWERS + at(300, 700, "15"),                                            # right of the words
    FIRST + ANSWERS + at(12, 700, "7") + at(42, 700, "15"),                          # something on its left
    FIRST + ANSWERS + at(42, 700, "15") + at(42, 680, "16"),                         # a column of numbers
    FIRST + SECOND + at(42, 700, "16") + at(42, 500, "15"),                          # numbers going up the page
    FIRST + ANSWERS + at(42, 700, "2023"),                                           # a year
    at(74, 700, "savings in dollars") + ANSWERS + at(42, 700, "300"),                # beside an axis
    at(74, 700, "Total") + ANSWERS + at(42, 700, "15"),                              # one word: a table
    b"BT /F1 12 Tf 74 720 Td (Read this.) Tj 0 -20 Td (What is the next number?) Tj ET\n" + at(42, 700, "15"),
])                                                                                   # the question starts no block
def test_the_order_of_the_file_stays_when_the_place_is_not_plain(content, tmp_path):
    import re
    drawn = [m.decode() for m in re.findall(rb"\((.*?)\) Tj", content)]
    assert " ".join(read_as(content, tmp_path)).replace(" ", "") == "".join(drawn).replace(" ", "")


def test_the_new_york_sample_reads_its_question_numbers_first(tmp_path):
    pdf = SAMPLE.read_bytes()
    out, _ = fix(pdf, engine.read(pdf, "ny"))
    b = tmp_path / "b.pdf"
    b.write_bytes(out)
    said = [t.strip() for t in reading_order(b.read_bytes(), 1)["reading_order"] if t.strip()]
    assert compare(str(SAMPLE), str(b))["same"] and same_text(pdf, out)["pages_with_text_changes"] == []
    assert said[0] == "15" and said[1].startswith("A rule was used")
    assert said[said.index("16") + 1].startswith("Which fraction is equivalent to")


def test_a_blank_before_the_question_keeps_the_number_first(tmp_path):
    """Reviewer round 1: the blank opened the question's paragraph early, and the number went to the end of the page."""
    question = b"BT /F1 12 Tf 70 700 Td ( ) Tj /Span <</Lang (en)>> BDC (What is the next number?) Tj EMC ET\n"
    assert read_as(at(42, 700, "15") + at(300, 760, "Name") + question + ANSWERS, tmp_path) == [
        "Name", "15", "What is the next number?", "A square", "B circle"]


@pytest.mark.parametrize("step", [31, 45, 60])
def test_an_axis_with_wide_steps_stays_whole(step, tmp_path):
    ticks = b"".join(at(60 - 7 * len(str(n)), 500 + k * step, str(n)) for k, n in enumerate((0, 10, 20, 30)))
    assert read_as(at(80, 500 + 2 * step, "Red Team scores") + ticks, tmp_path) == ["Red Team scores", "0", "10", "20", "30"]


@pytest.mark.parametrize("under", ["+ 7", "- 17", "w?"])
def test_the_top_of_a_sum_in_columns_stays_with_the_rest(under, tmp_path):
    assert read_as(at(110, 600, "Find the sum") + at(72, 600, "15") + at(66, 585, under), tmp_path) == ["Find the sum", "15", under]


def test_a_drawing_after_a_number_that_moves_is_read_after_the_question(tmp_path):
    pdf = make_pdf(b"42 600 40 80 re S\n" + at(300, 760, "Name") + at(74, 700, "What is the area?") + at(74, 540, "A nine") +
                   at(42, 693, "15."), FONTS)
    added = [{"id": "p1-a1", "page": 1, "box": [40, 598, 84, 682], "words": "a box"}]
    out, _ = fix(pdf, engine.read(pdf, "t"), added=added)
    assert order(out, "a box") == ["Name", "15.", "What is the area?", "a box", "A nine"]
