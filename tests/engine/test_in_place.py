"""Job fh7 050 step 3d (strict read, item 13): on a page without tags, a question number the file draws last is read
before its question. Nothing that is drawn changes, and every page where the place is not plain keeps its order."""
import io
import re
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


def boxed(x: int, y: int, number: str) -> bytes:
    """A question number in a small shaded box, as the New York tests draw them."""
    return b"0.8 g %d %d %d 22 re f 0 g\n" % (x - 4, y - 6, 7 * len(number) + 8) + at(x, y, number)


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
    boxes = b"0.8 g 36 694 24 22 re f 36 494 24 22 re f\n"
    late = boxes + b"0 g BT /F1 12 Tf 42 700 Td (15) Tj 0 -200 Td (16) Tj 6 -430 Td (Page 8) Tj ET\n"
    assert read_as(FIRST + ANSWERS + SECOND + late, tmp_path) == [
        "15", "What is the next number?", "A square", "B circle", "16", "Which shape has four sides?", "Page 8"]


def test_a_number_set_a_little_lower_than_its_question(tmp_path):
    low = boxed(40, 693, "15.")
    assert read_as(FIRST + at(74, 670, "A square") + low, tmp_path)[0] == "15."
    assert read_as(FIRST + at(74, 684, "A square") + low, tmp_path)[-1] == "15."     # as near to the line under it


@pytest.mark.parametrize("content", [
    boxed(42, 700, "15") + FIRST + ANSWERS,                                             # already in its place
    FIRST + ANSWERS + boxed(42, 600, "15"),                                             # beside no line at all
    FIRST + ANSWERS + boxed(300, 700, "15"),                                            # right of the words
    FIRST + ANSWERS + at(12, 700, "7") + boxed(42, 700, "15"),                          # something on its left
    FIRST + ANSWERS + boxed(42, 700, "15") + at(42, 680, "16"),                         # a column of numbers
    FIRST + SECOND + boxed(42, 700, "16") + boxed(42, 500, "15"),                          # numbers going up the page
    FIRST + ANSWERS + boxed(42, 700, "2023"),                                           # a year
    at(74, 700, "savings in dollars") + ANSWERS + boxed(42, 700, "300"),                # beside an axis
    at(74, 700, "Total") + ANSWERS + boxed(42, 700, "15"),                              # one word: a table
    b"BT /F1 12 Tf 74 720 Td (Read this.) Tj 0 -20 Td (What is the next number?) Tj ET\n" + boxed(42, 700, "15"),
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
    assert read_as(at(300, 760, "Name") + question + ANSWERS + boxed(42, 700, "15"), tmp_path) == [
        "Name", "15", "What is the next number?", "A square", "B circle"]


@pytest.mark.parametrize("step", [31, 45, 60])
def test_an_axis_with_wide_steps_stays_whole(step, tmp_path):
    ticks = b"".join(at(60 - 7 * len(str(n)), 500 + k * step, str(n)) for k, n in enumerate((0, 10, 20, 30)))
    assert read_as(at(80, 500 + 2 * step, "Red Team scores") + ticks, tmp_path) == ["Red Team scores", "0", "10", "20", "30"]


@pytest.mark.parametrize("under", ["+ 7", "- 17", "w?"])
def test_the_top_of_a_sum_in_columns_stays_with_the_rest(under, tmp_path):
    assert read_as(at(110, 600, "Find the sum") + boxed(72, 600, "15") + at(66, 585, under), tmp_path) == ["Find the sum", "15", under]


def test_a_drawing_after_a_number_that_moves_is_read_after_the_question(tmp_path):
    pdf = make_pdf(b"42 600 40 80 re S\n" + at(300, 760, "Name") + at(74, 700, "What is the area?") + at(74, 540, "A nine") +
                   boxed(42, 693, "15."), FONTS)
    added = [{"id": "p1-a1", "page": 1, "box": [40, 598, 84, 682], "words": "a box"}]
    out, _ = fix(pdf, engine.read(pdf, "t"), added=added)
    assert order(out, "a box") == ["Name", "15.", "What is the area?", "a box", "A nine"]


@pytest.mark.parametrize("content", [
    FIRST + ANSWERS + at(42, 700, "15"),                                             # a bare number: it could be anything
    b"92 600 100 100 re S\n" + at(222, 650, "What is the area?") + at(136, 586, "10") + at(196, 650, "14"),       # a side of a figure
    at(80, 600, "Monday") + at(200, 600, "12") + at(80, 566, "Tuesday") + at(200, 566, "18") +                    # the values of a table
    at(240, 600, "How many books on Monday?") + at(240, 566, "Which day had the most?"),
    at(310, 600, "Inches") + b"".join(at(72 + 72 * k, 600, str(k)) for k in range(4)),                           # a ruler
    at(110, 600, "Chance of rain") + at(84, 600, "1") + at(74, 550, "0.5") + at(84, 500, "0"),                    # an axis
])
def test_a_bare_number_never_moves(content, tmp_path):
    """Reviewer round 2: sides, ticks and cells were read as question numbers."""
    test_the_order_of_the_file_stays_when_the_place_is_not_plain(content, tmp_path)


def test_a_drawing_is_read_in_its_own_column(tmp_path):
    """Reviewer round 2: across a narrow gutter the drawing was read after the question of the other column."""
    pdf = make_pdf(at(72, 700, "What fraction of the shape below") + b"80 640 60 40 re f\n" + at(72, 620, "A one half") +
                   at(308, 700, "Which number sentence is right?") + at(308, 680, "A sum"), FONTS)
    out, _ = fix(pdf, engine.read(pdf, "t"), added=[{"id": "p1-a1", "page": 1, "box": [78, 638, 142, 682], "words": "a box"}])
    said = order(out, "a box")
    assert said.index("a box") == said.index("What fraction of the shape below") + 1


def test_a_drawing_waits_only_for_its_own_question(tmp_path):
    pdf = make_pdf(at(76, 700, "Which number sentence is right?") + at(330, 700, "What fraction of the shape below") +
                   b"60 696 10 10 re f\n" + boxed(40, 695, "15") + at(76, 650, "A one"), FONTS)
    out, _ = fix(pdf, engine.read(pdf, "t"), added=[{"id": "p1-a1", "page": 1, "box": [59, 695, 71, 707], "words": "a box"}])
    said = order(out, "a box")
    assert said.index("a box") < said.index("What fraction of the shape below")


@pytest.mark.parametrize("page", [
    at(72, 700, "May") + b"".join(boxed(80 + 70 * k, 650, str(k + 1)) for k in range(3))
    + b"".join(at(105 + 70 * k, 650, w) for k, w in enumerate(("Science", "Mathday", "Reading"))) + at(72, 600, "What day is Reading?"),
    b"".join(boxed(80, 650 - 40 * k, str(k + 1)) for k in range(4)) + at(72, 480, "The first to reach four wins.") + at(105, 650, "Go back one space"),
    at(72, 700, "1. Mia rolls two cubes.") + boxed(100, 650, "4") + boxed(160, 650, "6") + at(72, 610, "What is the sum?") + at(200, 650, "Roll again and write")])
def test_boxed_numbers_drawn_before_the_words_beside_them_never_move(page, tmp_path):
    """Reviewer round 3: calendars, game boards and number cubes. A question number that is out of place is drawn after its question."""
    drawn = [w.decode() for w in re.findall(rb"\((.*?)\) Tj", page)]
    assert " ".join(read_as(page, tmp_path)).split() == " ".join(drawn).split()


@pytest.mark.parametrize("label, x", [("10.", 108), ("(A)", 108), ("Q12.", 116), ("Step 1:", 130), ("Example 1", 150)])
def test_a_drawing_under_a_question_waits_for_the_words_after_its_number(label, x, tmp_path):
    """Reviewer round 3: with a tab after a longer number, the drawing was read between the number and the question."""
    pdf = make_pdf(at(72, 700, label) + at(x, 700, "What is the slope of the line?") + at(72, 600, "Name the next number.") +
                   b"72 630 m 372 630 l S 72 630 m 72 680 l S\n", FONTS)
    out, _ = fix(pdf, engine.read(pdf, "t"), added=[{"id": "p1-a1", "page": 1, "box": [68, 626, 376, 684], "words": "a line"}])
    assert order(out, "a line") == [label, "What is the slope of the line?", "a line", "Name the next number."]


@pytest.mark.parametrize("room", [18, 24, 30, 42])
@pytest.mark.parametrize("name", ["Shape %d", "Step %d:", "Day %d"])
def test_pictures_under_a_row_of_labels_stay_with_their_own_label(name, room, tmp_path):
    """Reviewer round 4: a picture under "Shape 1" waited for "Shape 2"."""
    x, page, added, want = 72, b"", [], []
    for k in (1, 2, 3):
        label = name % k
        wide = round(len(label) * 0.556 * 12)
        page += at(x, 700, label) + b"%d 640 %d 50 re S\n" % (x, wide)
        added.append({"id": f"p1-a{k}", "page": 1, "box": [x - 1, 639, x + wide + 1, 691], "words": f"picture {k}"})
        want += [label, f"picture {k}"]
        x += wide + room
    pdf = make_pdf(page, FONTS)
    out, _ = fix(pdf, engine.read(pdf, "t"), added=added)
    assert [w for w in order(out, "picture 1") if w.strip()] == want


@pytest.mark.parametrize("label, x, words, wide", [
    ("Step 1:", 140, "Draw a square.", 50), ("Example 1", 160, "Find the area of the square.", 70), ("1.", 108, "What fraction is shaded?", 30),
    ("(A)", 108, "A square", 20)])
def test_a_small_drawing_under_the_label_still_waits_for_the_words(label, x, words, wide, tmp_path):
    """Reviewer round 5: a drawing narrower than the label and its gap was read before the words of the question."""
    pdf = make_pdf(at(72, 700, label) + at(x, 700, words) + at(72, 600, "Name the next number.") + b"72 640 %d 40 re S\n" % wide, FONTS)
    out, _ = fix(pdf, engine.read(pdf, "t"), added=[{"id": "p1-a1", "page": 1, "box": [71, 639, 73 + wide, 681], "words": "a shape"}])
    assert order(out, "a shape") == [label, words, "a shape", "Name the next number."]


@pytest.mark.parametrize("names", [("Figure 1", "Figure 2: a square"), ("Step 1", "Step 2: Fold"), ("Figure 1", "Not to scale"), ("5", "5.5"), ("A", "Triangle")])
@pytest.mark.parametrize("room", [18, 30])
def test_pictures_under_labels_with_more_words_stay_with_their_own_label(names, room, tmp_path):
    """Reviewer round 6: a picture under "Figure 1" waited for "Figure 2: a square"."""
    x, page, added, want = 72, b"", [], []
    for k, label in enumerate(names, 1):
        wide = round(len(label) * 6.3)
        page += at(x, 700, label) + b"%d 640 %d 50 re S\n" % (x, wide)
        added.append({"id": f"p1-a{k}", "page": 1, "box": [x - 1, 639, x + wide + 1, 691], "words": f"picture {k}"})
        want += [label, f"picture {k}"]
        x += wide + room
    pdf = make_pdf(page, FONTS)
    out, _ = fix(pdf, engine.read(pdf, "t"), added=added)
    assert [w for w in order(out, "picture 1") if w.strip()] == want
