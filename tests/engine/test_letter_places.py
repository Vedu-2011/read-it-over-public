"""The site's own page reader (web/public/py/session.py): a box on a line with letters nobody can place is never tied to
letters, whichever way the page or the text is turned."""
import io
import sys
from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, NumberObject, StreamObject

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "web" / "public" / "py"))
import session  # noqa: E402

N = NameObject
WORDS = b"BT /F1 12 Tf 60 460 Td (Till Bill fills it: 3 x 4 = 12 and 5 x 6 = 30) Tj /F2 12 Tf ( and 7 x 8 = 56) Tj ET\n" \
        b"BT /F2 12 Tf 60 400 Td (2 x 9 = 18) Tj ET\n"
TURNS = {"straight": (b"1 0 0 1 0 0 cm\n", 0), "page turned right": (b"0 1 -1 0 612 0 cm\n", 90), "page turned left": (b"0 -1 1 0 0 612 cm\n", 270),
         "upside down": (b"-1 0 0 -1 612 792 cm\n", 180), "slanted": (b".8 .6 -.6 .8 250 0 cm\n", 0)}


def _pdf(turn: str, unknown: str) -> bytes:
    w = PdfWriter()
    page = w.add_blank_page(612, 792)
    cm, angle = TURNS[turn]
    s = StreamObject()
    s.set_data(b"q " + cm + WORDS + b"Q")
    page[N("/Contents")] = w._add_object(s)
    if angle:
        page[N("/Rotate")] = NumberObject(angle)
    fonts = {N(k): w._add_object(DictionaryObject({N("/Type"): N("/Font"), N("/Subtype"): N("/Type1"), N("/BaseFont"): N(base)}))
             for k, base in (("/F1", unknown), ("/F2", "/Helvetica"))}
    page[N("/Resources")] = DictionaryObject({N("/Font"): DictionaryObject(fonts)})
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def _looks(s, letters) -> list:
    boxes = [s.content(1).glyphs[i].bbox for i in letters]
    around = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
    return s.look(1, around, [], {}, [])


@pytest.mark.parametrize("turn", TURNS)
def test_a_box_on_a_line_with_unplaced_letters_holds_no_letters(turn):
    s = session.open_pdf(_pdf(turn, "/MadeUpSans"))
    text = "".join(g.ch for g in s.content(1).glyphs)
    for math in ("3 x 4 = 12", "5 x 6 = 30", "7 x 8 = 56"):      # the last one is in Helvetica, but it starts where the others end
        found = _looks(s, range(text.index(math), text.index(math) + len(math)))
        assert found["why"] == session.NOT_SURE and found["holds"]["glyphs"] == [-1], (turn, math)


@pytest.mark.parametrize("turn", [t for t in TURNS if t != "slanted"])
def test_a_line_of_its_own_is_still_found(turn):
    s = session.open_pdf(_pdf(turn, "/MadeUpSans"))
    text = "".join(g.ch for g in s.content(1).glyphs)
    found = _looks(s, range(text.index("2 x 9"), len(text)))
    assert (found["kind"], found["text"].replace(" ", "")) == ("marks", "2x9=18"), turn


@pytest.mark.parametrize("turn", TURNS)
def test_known_letters_are_found_whichever_way_they_run(turn):
    s = session.open_pdf(_pdf(turn, "/Helvetica"))
    text = "".join(g.ch for g in s.content(1).glyphs)
    found = _looks(s, range(text.index("5 x 6"), text.index("5 x 6") + 10))
    assert found["kind"] == "marks" and "5x6=30" in found["text"].replace(" ", ""), turn


def _with_power(left: float, up: float) -> dict:
    """8 + 5 = 13 with a small 2 at its end, `left` points back over the 3 and `up` points up."""
    end = 60 + 12 * 4 * .556 + 12 * 4 * .278 + 12 * 2 * .584      # where "8 + 5 = 13" ends in 12 pt Helvetica
    return _first(f"BT /F1 12 Tf 60 400 Td (8 + 5 = 13) Tj ET BT /F1 7 Tf {end - left} {400 + up} Td (2) Tj ET")


def _first(marks: str) -> dict:
    return _all(marks)[0]


def _all(marks: str) -> list:
    w = PdfWriter()
    page = w.add_blank_page(612, 792)
    s = StreamObject()
    s.set_data(marks.encode())
    page[N("/Contents")] = w._add_object(s)
    page[N("/Resources")] = DictionaryObject({N("/Font"): DictionaryObject({N("/F1"): w._add_object(DictionaryObject(
        {N("/Type"): N("/Font"), N("/Subtype"): N("/Type1"), N("/BaseFont"): N("/Helvetica")}))})})
    out = io.BytesIO()
    w.write(out)
    return session.open_pdf(out.getvalue()).read(1)["readings"]


@pytest.mark.parametrize("left", [1.7, 2, 2.5, 3])
@pytest.mark.parametrize("up", [4, 5, 5.5, 6, 6.5])
def test_a_power_printed_over_the_last_digit_is_never_dropped_in_silence(left, up):
    found = _with_power(left, up)
    assert found["status"] == "cant_tell" or "squared" in found["speech"], found


def test_a_power_beside_the_last_digit_is_read_as_before():
    assert "squared" in _with_power(0, 5)["speech"]


OVER = {"arc": "60 410 m 64 414 72 414 76 410 c S", "high arc": "60 413 m 64 418 72 418 76 413 c S", "hat": "60 409 m 64 412 l 68 409 l S",
        "slanted line": "60 410 m 74 413 l S", "filled arrow": "60 411 m 73 411 l 73 409.5 l 76 411.4 l 73 413 l 73 411.6 l 60 411.6 l f"}


@pytest.mark.parametrize("mark", OVER)
def test_a_bent_mark_over_the_letters_is_never_dropped_in_silence(mark):
    assert _first(f"BT /F1 12 Tf 60 400 Td (AB = 80 + 5) Tj ET 0.6 w {OVER[mark]}")["status"] == "cant_tell"


@pytest.mark.parametrize("marks", ["", "60 430 m 64 434 72 434 76 430 c S", "20 410 m 24 414 32 414 36 410 c S", "60 409 m 100 440 200 440 240 409 c S"])
def test_a_drawing_away_from_the_letters_changes_nothing(marks):
    assert _first(f"BT /F1 12 Tf 60 400 Td (AB = 80 + 5) Tj ET 0.6 w {marks}")["status"] == "ok"


@pytest.mark.parametrize("size", [12, 18, 24, 32, 44, 60, 80, 96])
def test_a_drawn_line_under_a_sign_is_never_dropped_in_silence(size):
    left = 40 + size * (.5 + .278)      # where the < stands
    line = f"{left} {400 - .1 * size - .07 * size} {.584 * size} {.07 * size} re f"
    assert _first(f"BT /F1 {size} Tf 40 400 Td (x < 5 + 2) Tj ET {line}")["status"] == "cant_tell"
    assert _first(f"BT /F1 {size} Tf 40 400 Td (x < 5 + 2) Tj ET")["status"] == "ok"


@pytest.mark.parametrize("size", [12, 32, 60, 80, 96])
def test_an_arc_over_big_letters_is_never_dropped_in_silence(size):
    x, y, em = 40, 400 + .8 * size, size
    arc = f"{x} {y} m {x + .3 * em} {y + .3 * em} {x + 1.1 * em} {y + .3 * em} {x + 1.33 * em} {y} c S"
    assert _first(f"BT /F1 {size} Tf 40 400 Td (AB = 5) Tj ET {.05 * em} w {arc}")["status"] == "cant_tell"


def test_a_short_line_under_a_plus_is_never_dropped_in_silence():
    left = 60 + 12 * (.5 + 2 * .278 + .584 + .556 + .278)
    assert _first(f"BT /F1 12 Tf 60 400 Td (y = 1 + 9) Tj ET {left + 1} 398.6 3 .5 re f")["status"] == "cant_tell"


@pytest.mark.parametrize("line", ["4x2 - 3x + 1 = 0", "6x2 = 24, find x.", "y = 5x3 - 2x2 + x", "x2 + 3x2 = 4x2"])
def test_a_flat_x_that_is_also_a_letter_on_its_line_is_asked_about(line):
    assert _first(f"BT /F1 12 Tf 60 400 Td ({line}) Tj ET")["status"] == "cant_tell"


@pytest.mark.parametrize("line", ["6x2 = 12", "3x4 = 12", "Find it: 8x4 = 32", "A box: 3x4 = 12"])
def test_a_typed_times_sign_is_still_read(line):
    found = _first(f"BT /F1 12 Tf 60 400 Td ({line}) Tj ET")
    assert found["status"] == "ok" and "multiplied by" in found["speech"], found


def test_a_raised_percent_sign_over_the_last_digit_is_never_dropped_in_silence():
    end = 60 + 12 * 4 * .556 + 12 * 4 * .278 + 12 * 2 * .584
    assert _first(f"BT /F1 12 Tf 60 400 Td (8 + 5 = 13) Tj ET BT /F1 7 Tf {end - 2} 405 Td (%) Tj ET")["status"] == "cant_tell"


@pytest.mark.parametrize("above", ["Solve for x. Show your work.", "Find the value of x", "1. 2x + 5 = 11", "What is x here?"])
def test_a_flat_x_under_a_heading_about_x_is_asked_about(above):
    pdf = f"BT /F1 12 Tf 60 400 Td (2. 6x2 = 24) Tj ET BT /F1 12 Tf 60 500 Td ({above}) Tj ET"
    assert [r["status"] for r in _all(pdf) if "six multiplied" in r["speech"]] == ["cant_tell"]


@pytest.mark.parametrize("line", ["y = 3x2", "3x2 + 2y = 12"])
def test_a_flat_x_beside_another_letter_is_asked_about(line):
    assert _first(f"BT /F1 12 Tf 60 400 Td ({line}) Tj ET")["status"] == "cant_tell"


@pytest.mark.parametrize("above", ["Area is length x width.", "Solve each one.", "Extra practice: next box", "4 x ____ = 12"])
def test_a_typed_times_sign_under_other_words_is_still_read(above):
    pdf = f"BT /F1 12 Tf 60 400 Td (2. 6x2 = 12) Tj ET BT /F1 12 Tf 60 500 Td ({above}) Tj ET"
    assert [r["status"] for r in _all(pdf) if "six multiplied" in r["speech"]] == ["ok"]


@pytest.mark.parametrize("name", "fgh")
def test_an_inverse_function_is_never_called_a_power_in_silence(name):
    pdf = f"BT /F1 12 Tf 60 400 Td ({name}) Tj ET BT /F1 7 Tf 67 405 Td (-1) Tj ET BT /F1 12 Tf 74 400 Td (\\(x\\) = x + 2) Tj ET"
    found = _first(pdf)
    assert "minus one" in found["speech"] and found["status"] == "cant_tell", found


def _lines(*lines) -> dict:
    marks = " ".join(f"BT /F1 12 Tf 60 {600 - 40 * k} Td ({line}) Tj ET" for k, line in enumerate(lines))
    return {r["speech"]: r["status"] for r in _all(marks)}


def test_a_big_and_a_small_letter_with_the_same_words_are_asked_about():
    found = _lines("The angle: A = 40", "The side: a = 12", "Another: b = 9")
    assert found["a equals forty"] == found["a equals twelve"] == "cant_tell" and found["b equals nine"] == "ok"


@pytest.mark.parametrize("line", ["(1,150) = P", "A = (1,150)", "(3,450) + 2 = 5", "A = (-2,150)", "A = (1,150, 3)", "A = (2,1,150)", "A = (1/2,150)", "A = (-2,150\\260)", "A = (-2,150.5)"])
def test_a_point_without_a_space_is_never_a_thousand_in_silence(line):
    assert "ok" not in _lines(line).values()


def test_a_thousand_is_still_read():
    assert _lines("Find it: 1,150 + 20 = 1,170") == {"one thousand one hundred fifty plus twenty equals one thousand one hundred seventy": "ok"}


@pytest.mark.parametrize("math", ["3 x 4 = 12", "2 \\(n + 4\\) = 18"])
def test_a_number_taken_for_a_question_number_is_asked_about(math):
    found = _all(f"BT /F1 12 Tf 60 600 Td (1\\) Is it true or false?) Tj ET BT /F1 12 Tf 60 570 Td ({math}) Tj ET BT /F1 12 Tf 60 540 Td (2\\) Is it true or false?) Tj ET")
    assert found and all(r["status"] == "cant_tell" for r in found), found


@pytest.mark.parametrize("lines", [["2x2 = 50", "x ="], ["6x2 + 3 = 27"], ["2x2 - 8 = 0"], ["6x3 - 4x2 = 14"], ["3x108 = 300000000"], ["1.5x2 = 13.5"]])
def test_a_flat_x_that_makes_a_false_sum_or_waits_for_an_answer_is_asked_about(lines):
    found = _lines("Solve each equation.", *lines)
    assert found and "ok" not in found.values(), found


@pytest.mark.parametrize("line", ["6x2 = 12", "6x2 + 3 = 15", "20 - 3x4 = 8", "1.5x2 = 3"])
def test_a_true_sum_with_a_flat_x_is_still_read(line):
    assert "ok" in _lines(line).values()


@pytest.mark.parametrize("line", ["A = (-10, 100)", "A = (-40, 250)", "(1,000 - 250) + 3 = 753"])
def test_a_point_with_a_space_is_still_read(line):
    assert "ok" in _lines(line).values()


@pytest.mark.parametrize("top, under", [("x + 3 = 7", "x = 4"), ("x + 5", "x = 3"), ("x > 3", "x < 5"), ("2x = 10", "x = 5"), ("6 + 4 = 10", "10 - 4 = 6")])
def test_an_underlined_step_with_the_next_one_under_it_is_never_a_fraction_in_silence(top, under):
    found = _all(f"BT /F1 12 Tf 60 400 Td ({top}) Tj ET 60 397.5 {6 * len(top)} .7 re f BT /F1 12 Tf 60 385 Td ({under}) Tj ET")
    assert found and not [r for r in found if r["status"] == "ok" and "over" in r["speech"]], found


def test_a_fraction_of_two_sums_is_still_read():
    assert _first("BT /F1 12 Tf 60 400 Td (x + 3) Tj ET 60 397.5 30 .7 re f BT /F1 12 Tf 60 385 Td (x - 4) Tj ET")["status"] == "ok"


def _raised(*bits) -> str:
    """Bits of 12 pt Helvetica one after the other; the ones that start with ^ are small and raised."""
    x, out = 60.0, ""
    for bit in bits:
        size, up, text = (7, 5, bit[1:]) if bit[0] == "^" else (12, 0, bit)
        out += f"BT /F1 {size} Tf {x:.2f} {400 + up} Td ({text}) Tj ET "
        x += size * sum({" ": .278, ".": .278, "/": .278, "x": .5, "=": .584, "+": .584, "-": .333 if up else .584, "\\": 0, "(": .333, ")": .333}.get(c, .556) for c in text)
    return out


@pytest.mark.parametrize("bits", [("8", "^1", "/2 + 2 = 10.5"), ("5", "^3", "/4 - 2 = 3.75"), ("6 - 1", "^1", "/3 = 4")])
def test_a_mixed_number_with_only_the_top_raised_is_never_a_power_in_silence(bits):
    found = _all(_raised(*bits))
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("bits", [("4x10", "^3", " = 4000"), ("3.2x10", "^4", " = 32000"), ("1.5x10", "^-2", " = 0.015"), ("2", "^3", "x5 = 40"),
                                  ("\\(3 + 4\\)x5 = 35",), ("5x\\(3 + 4\\) = 35",)])
def test_a_times_sign_typed_as_an_x_is_never_a_letter_in_silence(bits):
    found = _all(_raised(*bits))
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("bits", [("4x", "^2", " - 9 = 0"), ("5x\\(x + 1\\) = 10",), ("2x + 5 = 11",), ("10", "^3", " + 5 = 1005"), ("x", "^2", "/4 + 1 = 5")])
def test_a_letter_x_and_a_power_are_still_read(bits):
    assert [r["status"] for r in _all(_raised(*bits))] == ["ok"]


@pytest.mark.parametrize("above", ["Factor each expression.", "Simplify.", "Expand and simplify", "Factoring Practice", "Adding polynomials"])
def test_a_flat_x_on_a_page_about_algebra_is_asked_about(above):
    assert [status for words, status in _lines(above, "4x2 - 9").items() if "multiplied" in words] == ["cant_tell"]


@pytest.mark.parametrize("above, line", [("Find each answer.", "4x2 - 3"), ("Factor pairs", "4x2 - 3"), ("Simplify.", "3x4 = 12")])
def test_a_flat_x_on_a_page_about_numbers_is_still_read(above, line):
    assert [status for words, status in _lines(above, line).items() if "multiplied" in words] == ["ok"]


@pytest.mark.parametrize("sum_, wrong", [("5x2=5,000", True), ("4(2x2)=32", True), ("2x2>8", True), ("2x2=4=0", True), ("5x2=10", False), ("4(2x2)=16", False),
                                         ("2x500=1,000", False), ("6x2/3=4", False), ("3x4", False), ("3x4=", False), ("6/(2x0)=1", False), ("-2x3=-6", False), ("3+-=2", False), ("(2x3=6", False)])
def test_a_false_sum(sum_, wrong):
    assert session._false_sum(sum_) is wrong


def test_an_inverse_without_brackets_is_asked_about():
    assert "ok" not in [r["status"] for r in _all(_raised("f", "^-1", " = 2"))]
