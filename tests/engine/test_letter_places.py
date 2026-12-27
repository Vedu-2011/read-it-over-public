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


def _drawn(marks: str) -> bytes:
    w = PdfWriter()
    page = w.add_blank_page(612, 792)
    s = StreamObject()
    s.set_data(marks.encode())
    page[N("/Contents")] = w._add_object(s)
    page[N("/Resources")] = DictionaryObject({N("/Font"): DictionaryObject({N("/F1"): w._add_object(DictionaryObject(
        {N("/Type"): N("/Font"), N("/Subtype"): N("/Type1"), N("/BaseFont"): N("/Helvetica")}))})})
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def _all(marks: str) -> list:
    return session.open_pdf(_drawn(marks)).read(1)["readings"]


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


@pytest.mark.parametrize("top, under", [("2 + 3", "5 x 4"), ("2 + 3 + 4", "5 + 4"), ("3x + 4x", "7x"), ("5\\(x + 2\\) - 3", "5x + 10 - 3"), ("20 / 5", "4 + 9")])
def test_a_line_right_under_a_step_is_not_a_fraction_bar_in_silence(top, under):
    found = _all(f"BT /F1 12 Tf 60 400 Td ({top}) Tj ET 60 398.4 {6 * len(top)} .7 re f BT /F1 12 Tf 60 384 Td ({under}) Tj ET")
    assert found and not [r for r in found if r["status"] == "ok" and "over" in r["speech"]], found


def _rows(*lines, left=60) -> list:
    return _all(" ".join(f"BT /F1 12 Tf {left} {700 - 40 * k} Td ({line}) Tj ET" for k, line in enumerate(lines)))


@pytest.mark.parametrize("lines", [("1.3x + 5 = 20", "2.4x - 1 = 15", "3.2x + 7 = 9"), ("1 y = 3x + 2", "2 y = 2x - 1"), ("5 \\(x + 3\\) = 10", "6 \\(x - 1\\) = 12"),
                                   ("1 - 3x + 4 = 7", "2 - 5x - 4 = 9", "3 - 2x + 1 = 7"), ("1 y = 3x + 2",), ("4* 5x + 3 = 8",), ("1.5 + 4 = 9", "2.7 - 4 = 2")])
def test_a_question_number_stuck_to_its_math_is_never_read_as_part_of_it_in_silence(lines):
    found = _rows(*lines)
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("lines", [("1.3x + 5 = 20", "7.4x - 1 = 15"), ("1.5 + 2.5 = 4", "2.5 + 2.5 = 5"), ("2.4x - 1 = 15", "1.3x + 5 = 20"), ("3x + 5 = 20", "4x - 1 = 15"),
                                   ("5 - 3 = 2", "6 - 3 = 3"), ("5\\(x + 3\\) = 10", "6\\(x - 1\\) = 12"), ("3 + 4 = 7", "4 + 4 = 8")])
def test_numbers_that_do_not_count_up_or_belong_to_the_math_are_read(lines):
    assert [r["status"] for r in _rows(*lines)] == ["ok"] * len(lines)


@pytest.mark.parametrize("line", ["5x-3 = ____", "-4x-2 =", "5x-3 = -15", "50%x8 = 4", "5x$3 = $15", "5x\\(3 + 4\\) = y"])
def test_an_x_that_may_be_a_times_sign_beside_a_sign_is_asked_about(line):
    found = _all(_raised(line))
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("line", ["5x - 3 = 12", "5x-3 = 12", "-4x - 2 = 10", "5x\\(x + 4\\) = 0"])
def test_an_x_beside_a_sign_in_an_equation_is_still_read(line):
    assert [r["status"] for r in _all(_raised(line))] == ["ok"]


@pytest.mark.parametrize("bits", [("10", "^2", "/5 = 20"), ("4", "^2", "/2 = 8"), ("20 - 4", "^2", "/8 = 18")])
def test_a_power_over_a_number_that_comes_out_right_is_read(bits):
    assert [r["status"] for r in _all(_raised(*bits))] == ["ok"]


@pytest.mark.parametrize("bits", [("4x10", "^n", " = 4")])
def test_a_times_sign_before_a_power_with_a_letter_is_asked_about(bits):
    assert "ok" not in [r["status"] for r in _all(_raised(*bits))]


@pytest.mark.parametrize("first, line", [("1\\) Solve for n.", "3 n + 6 = 21"), ("1\\) Solve for x.", "2 x + 4 = 10"), ("1\\) Simplify.", "2 |n + 4| = 18"), ("1\\) Find x.", "2 x \\(6 + 1\\) = 14")])
def test_a_number_with_a_space_before_a_letter_is_never_dropped_in_silence(first, line):
    found = _rows(first, line)
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("lines", [("V = Bh", "b = 3"), ("A = bh", "B = 7")])
def test_a_big_and_a_small_letter_in_a_product_are_asked_about(lines):
    assert [r["status"] for r in _rows(*lines)] == ["cant_tell"] * 2


@pytest.mark.parametrize("line", ["A = \\(x+1,150\\)", "B = \\(x-1,150\\)"])
def test_a_point_with_a_letter_before_the_comma_is_asked_about(line):
    assert "ok" not in [r["status"] for r in _rows(line)]


@pytest.mark.parametrize("letter", ["f", "h", "p"])
def test_the_inverse_of_any_letter_is_asked_about(letter):
    assert "ok" not in [r["status"] for r in _all(_raised(letter, "^-1", "\\(x\\) = 2x + 1"))]


def test_room_for_x_makes_a_flat_x_a_letter():
    assert [status for words, status in _lines("6x2 = 12     x =").items() if "multiplied" in words] == ["cant_tell"]


def test_a_page_that_is_listed_twice_gets_its_words_both_times():
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject
    w = PdfWriter(clone_from=io.BytesIO(_pdf("straight", "/Helvetica")))
    tree = w._root_object["/Pages"]
    tree[N("/Kids")] = ArrayObject([tree["/Kids"][0].indirect_reference] * 3)
    tree[N("/Count")] = NumberObject(3)
    out = io.BytesIO()
    w.write(out)
    s = session.open_pdf(out.getvalue())
    readings = [r for n in (1, 2, 3) for r in s.read(n)["readings"]]
    fixed, report = s.fix(readings, {r["id"]: "words" for r in readings})
    pages = PdfReader(io.BytesIO(fixed)).pages
    marks = [p.get_contents().get_data().count(b"/Formula") for p in pages]
    assert s.count == len(pages) == 3 and len(report["formulas_written"]) == len(readings) and marks[0] and marks == [marks[0]] * 3
    assert len({p.indirect_reference.idnum for p in pages}) == 3


@pytest.mark.parametrize("line", ["5xn = 45", "8xm = 64", "2.4 = 8", "1/ 3x + 5 = 20", "1b 6 + 7 = 13"])
def test_a_times_sign_or_a_question_number_typed_tight_is_asked_about(line):
    found = _all(_raised(line))
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("line", ["5xy = 20", "2.5 = x", "1/3x + 5 = 20", "2.4 = 2.4"])
def test_two_letters_and_a_plain_decimal_are_still_read(line):
    assert [r["status"] for r in _all(_raised(line))] == ["ok"]


def _mixed(*wholes) -> list:
    """Each whole number with a drawn 1/2 after it and then x = 5, one under the other."""
    return _all(" ".join(f"BT /F1 12 Tf 60 {600 - 60 * k} Td ({n}) Tj ET BT /F1 8 Tf 69 {606 - 60 * k} Td (1) Tj ET BT /F1 8 Tf 69 {595 - 60 * k} Td (2) Tj ET "
                         f"68 {603.5 - 60 * k} m 75 {603.5 - 60 * k} l S BT /F1 12 Tf 77 {600 - 60 * k} Td (x = 5) Tj ET" for k, n in enumerate(wholes)))


def test_whole_numbers_that_count_up_before_a_fraction_are_asked_about():
    found = _mixed(1, 2, 3)
    assert len(found) == 3 and {r["status"] for r in found} == {"cant_tell"}, found
    found = _mixed(4, 2, 7)
    assert [r["speech"] for r in found if r["status"] == "ok"] == ["four and one half x equals five", "two and one half x equals five", "seven and one half x equals five"], found


HALVES = "BT /F1 12 Tf 60 608 Td (m + 3) Tj ET 60 603 m 93 603 l S BT /F1 12 Tf 73 591 Td (x) Tj ET"


@pytest.mark.parametrize("more, half", [("", True), (" 60 580 m 60 625 l S 93 580 m 93 625 l S", False)])
def test_the_top_of_a_fraction_alone_is_seen_as_half_of_it(more, half):
    """The engine reads this fraction. When it takes only the top, the bar right under it is in no reading. In a table the line belongs to the table."""
    page = session.open_pdf(_drawn(HALVES + more)).content(1)
    top = {"glyphs": [{"i": g.i} for g in page.glyphs if g.origin[1] > 603]}
    low = {"glyphs": [{"i": g.i} for g in page.glyphs if g.origin[1] < 603]}
    assert [session._other_half(page, r, set()) for r in (top, low)] == [half, half]
    bars = {tuple(round(v, 1) for v in line.bbox) for line in page.lines}
    assert not session._other_half(page, top, bars)


def test_a_whole_fraction_and_a_line_under_words_are_no_half():
    assert [r["status"] for r in _all(HALVES)] == ["ok"]
    page = session.open_pdf(_drawn("BT /F1 12 Tf 60 608 Td (3 + 4 = 7) Tj ET 60 603 m 300 603 l S BT /F1 12 Tf 60 591 Td (5) Tj ET")).content(1)
    assert not session._other_half(page, {"glyphs": [{"i": g.i} for g in page.glyphs if g.origin[1] > 603]}, set())


@pytest.mark.parametrize("line, part, cut", [("4a - 7 = 2", "- 7 = 2", True), ("4a - 7 = 2", "4a", True), ("4a - 7 = 2", "4a - 7 = 2", False), ("4\\) - 7 = 2", "- 7 = 2", False),
                                             ("Find - 7 = 2", "- 7 = 2", False), ("3 + 4 = 7 - so it is right", "3 + 4 = 7", True), ("3 + 4 = 7 is right", "3 + 4 = 7", False)])
def test_a_line_that_goes_on_over_a_sign_is_seen_as_cut_short(line, part, cut):
    page = session.open_pdf(_drawn(f"BT /F1 12 Tf 60 600 Td ({line}) Tj ET")).content(1)
    text = line.replace("\\", "")
    start = text.index(part)
    reading = {"glyphs": [{"i": g.i} for g in page.glyphs if start <= g.i < start + len(part)]}
    assert session._cut_short(page, reading) is cut


@pytest.mark.parametrize("before, line, after", [("1. 3x + 5 = 20", "2.4x - 1 = 15", "3. 5x = 10"), ("1.x + 5 = 20", "2.3x - 1 = 15", "3.y - 4 = 9"), ("1.Solve for x: x + 1 = 3", "2.5x + 2 = 14", "3.Find y when y = 2"),
                                                 ("1\\) 3x + 5 = 20", "2.4x - 1 = 15", "3\\) 5x = 10"), ("1 - Solve x + 3 = 7", "2 - 5x + 4 = 9", "3 - Find y + 1 = 3")])
def test_one_question_number_stuck_to_the_math_is_asked_about_between_two_that_are_not(before, line, after):
    found = _all(" ".join(f"BT /F1 12 Tf 60 {600 - 40 * k} Td ({t}) Tj ET" for k, t in enumerate((before, line, after))))
    middle = [r["status"] for r in found if 550 < (r["bbox"][1] + r["bbox"][3]) / 2 < 580]
    assert middle and "ok" not in middle, found


def test_a_decimal_under_its_own_question_number_is_read():
    assert _lines("1. Solve this one.", "2.4x - 1 = 15", "2. Solve this one too.")["two point four x minus one equals fifteen"] == "ok"


@pytest.mark.parametrize("lines", [("12 / 3 =", "14 / 2 =", "15 / 5 ="), ("8 / 2 = 4", "10 / 2 = 5"), ("3 * 4 = 12", "4 * 5 = 20"), ("2 * x = 10", "3 * x = 12"),
                                   ("1 yd = 3 ft", "1 kg = 1000 g", "1 hr = 60 min"), ("1 week = 7 days", "2 gallons = 8 quarts", "3 gallons = 12 quarts")])
def test_sums_with_a_slash_and_facts_about_units_are_not_question_numbers(lines):
    page = session.open_pdf(_drawn(" ".join(f"BT /F1 12 Tf 60 {600 - 40 * k} Td ({t}) Tj ET" for k, t in enumerate(lines))))
    assert not session._numbered(page.content(1), page.read(1)["readings"])


@pytest.mark.parametrize("marks", ["BT /F1 12 Tf 60 400 Td (4) Tj ET BT /F1 7 Tf 67 405 Td (-) Tj ET", "BT /F1 12 Tf 60 414 Td (5 -) Tj ET 58 410 30 .7 re f BT /F1 12 Tf 65 396 Td (3) Tj ET",
                                   "BT /F1 12 Tf 60 400 Td (8 * ) Tj ET", "BT /F1 12 Tf 60 400 Td (8/) Tj ET"])
def test_a_piece_that_ends_in_a_sign_does_not_cost_the_page(marks):
    assert "x plus one equals two" in [r["speech"] for r in _all(marks + " BT /F1 12 Tf 60 300 Td (x + 1 = 2) Tj ET")]


def test_a_raised_one_before_a_slash_is_asked_about_even_when_it_would_be_right_as_a_power():
    assert [r["status"] for r in _all("BT /F1 12 Tf 60 400 Td (4) Tj ET BT /F1 7 Tf 67 405 Td (1) Tj ET BT /F1 12 Tf 71.5 400 Td (/2 = 2) Tj ET")] == ["cant_tell"]


def _drop(rows: list, up: int = 40) -> list:
    """Each row is a list of (left side, text)."""
    return _all(" ".join(f"BT /F1 12 Tf {x} {600 - up * k} Td ({t}) Tj ET" for k, row in enumerate(rows) for x, t in row))


def test_question_numbers_that_count_up_along_a_line_are_asked_about():
    found = _drop([[(60, "1.5x = 10"), (200, "2.3x = 12"), (340, "3.4x = 20")]])
    assert len(found) == 3 and "ok" not in [r["status"] for r in found], found
    found = _drop([[(60, "1\\) 3x = 9"), (200, "2.3x = 12"), (340, "3\\) 4x = 20")]])
    assert "ok" not in [r["status"] for r in found if 190 < r["bbox"][0] < 230], found


def test_decimals_and_sums_beside_their_own_question_numbers_are_read():
    """The lines above and below do not hide the number that stands right before a sum."""
    found = _drop([[(60, "1\\)"), (78, "1.453 + 1.5"), (200, "2\\)"), (218, "3.28 + 0.076"), (340, "3\\)"), (358, "5.054 + 8.76")],
                   [(60, "4\\)"), (78, "15.37 + 2.849"), (200, "5\\)"), (218, "6.784 + 2.35"), (340, "6\\)"), (358, "7.3 + 6.67")]], up=22)
    assert len(found) == 6 and {r["status"] for r in found} == {"ok"}, found


def test_the_line_of_a_table_parts_a_question_number_from_the_sum_beside_it():
    page = session.open_pdf(_drawn("BT /F1 12 Tf 60 600 Td (1.) Tj ET BT /F1 12 Tf 80 600 Td (2.5x = 10) Tj ET 74 590 m 74 620 l S")).content(1)
    own = sorted((g for g in page.glyphs if g.bbox[0] > 76 and g.ch.strip()), key=lambda g: g.bbox[0])
    assert not session._stands_before(page, own, {})
    page = session.open_pdf(_drawn("BT /F1 12 Tf 60 600 Td (1.) Tj ET BT /F1 12 Tf 80 600 Td (2.5x = 10) Tj ET")).content(1)
    own = sorted((g for g in page.glyphs if g.bbox[0] > 76 and g.ch.strip()), key=lambda g: g.bbox[0])
    assert session._stands_before(page, own, {})
    assert not session._stands_before(page, own, {g.i: "the question beside it" for g in page.glyphs if g.bbox[0] < 76})


@pytest.mark.parametrize("line", ["a 3 + 4 = 7", "d 3x = 9", "b7 + 6 = 13", "1 -5 + 3 = -2", "1 -3 + 5 = 2", "2:4 + 6 = 10", "5:2x + 1 = 9", "3/7 + 2 = 9", "7.5*7 = 35", "a - 3 + 5 = 8", "c - 9/3 = 3",
                                  "x = 3 * x = 5", "4 + 5 * 3 + 6 * 2 + 7", "0.5 / 50% / 1 / 2", "5 * 6   \\(1\\)", "3x + 5 = 20   \\(2\\)"])
def test_a_question_number_a_second_fact_or_the_marks_in_the_math_are_asked_about(line):
    found = _all(_raised(line))
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("line", ["x = 3 * 5", "3/7 + 2/7 = 5/7", "7.5*2 = 15", "x - 3 + 5 = 8", "a - 3 = 5", "a - b + 5 = 8", "5 - 4 = 4", "2:3 = 4:6", "3\\(2\\) = 6", "f\\(2\\) = 5", "3 + 4\\(2\\)",
                                  "20 = 4 * 5 = 5 * 4", "1 / 2 / 3 = 1/6"])
def test_sums_that_only_look_like_that_are_still_read(line):
    found = _all(_raised(line))
    assert [r["status"] for r in found] == ["ok"], found


def test_a_unit_fact_with_two_slashes_is_not_two_facts():
    found = _all(_raised("6.0 m / 144 mm = 600 cm / 144 mm = 4.2 cm/mm"))
    page = session.open_pdf(_drawn(_raised("6.0 m / 144 mm = 600 cm / 144 mm = 4.2 cm/mm"))).content(1)
    assert found and not any(session._two_facts(page, r) for r in found)


def test_one_area_is_no_fact_about_a_unit():
    assert [r["status"] for r in _rows("1 area = 5 * 3", "2 area = 4 * 5", "3 area = 2 * 6")] == ["cant_tell"] * 3


def test_a_page_listed_in_two_branches_keeps_the_letters_of_its_branch():
    """The fonts and the size of the page may stand on the branch it hangs from. Its copy hangs somewhere else, so it takes them along."""
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject
    w = PdfWriter(clone_from=io.BytesIO(_pdf("straight", "/Helvetica")))
    tree = w._root_object["/Pages"]
    page = tree["/Kids"][0].get_object()
    first = DictionaryObject({N("/Type"): N("/Pages"), N("/Count"): NumberObject(1), N("/Kids"): ArrayObject([page.indirect_reference]), N("/Parent"): tree.indirect_reference,
                              N("/Resources"): page["/Resources"], N("/MediaBox"): page["/MediaBox"]})
    fonts, size = str(page["/Resources"]["/Font"].get_object().keys()), [float(v) for v in page["/MediaBox"]]
    del page["/Resources"], page["/MediaBox"]
    first_ref = w._add_object(first)
    page[N("/Parent")] = first_ref
    second = w._add_object(DictionaryObject({N("/Type"): N("/Pages"), N("/Count"): NumberObject(1), N("/Kids"): ArrayObject([page.indirect_reference]), N("/Parent"): tree.indirect_reference,
                                             N("/MediaBox"): ArrayObject([NumberObject(0), NumberObject(0), NumberObject(50), NumberObject(50)])}))
    tree[N("/Kids")] = ArrayObject([first_ref, second])
    tree[N("/Count")] = NumberObject(2)
    out = io.BytesIO()
    w.write(out)
    s = session.open_pdf(out.getvalue())
    readings = [r for n in (1, 2) for r in s.read(n)["readings"]]
    assert readings
    fixed, _ = s.fix(readings, {r["id"]: "words" for r in readings})
    pages = PdfReader(io.BytesIO(fixed)).pages
    assert len(pages) == 2
    for p in pages:
        assert str(p["/Resources"]["/Font"].get_object().keys()) == fonts and [float(v) for v in p.mediabox] == size


@pytest.mark.parametrize("line", ["Station 12 - 3x + 5 = 20", "Homework 7 - 3x = 9", "Equation 1 - 3x + 5 = 20", "Station 1 (3x + 5 = 20)", "Team 3 (4 + 1) * 2", "Station 1.3x + 5 = 20", "Station 1 * 3x + 5 = 20", "Card 101 - 5x = 30",
                                  "1.2 x + 5 = 9", "3 + 4 = 7 - 4 + 3 = 7", "x = 3 - y = 5", "5 + 6 = 11 T", "3x + 5 = 20 A", "2x + 3y A", "2x + 3 - 2 pts", "x + 5 = 9 \\(x2\\)", "Graph 3 - y = 2x"])
def test_a_card_number_or_an_answer_letter_in_the_math_is_asked_about(line):
    found = _all(_raised(line))
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("line", ["Solve 5 - 3x = 2", "Find 12 - 3x if x = 2", "Station 4 + 5 = 9", "1.2 m = 120 cm", "1.2x + 5 = 9", "5 = 8 - 3 = 5", "x + 5 = 9 - 2", "A = 3 B", "P = 2l + 2w", "2x + 3 - 2 parts", "V = 12 L",
                                  "Because 5 - 3 = 2", "Note 9 - 4 = 5"])
def test_sums_after_a_word_and_with_letters_are_still_read(line):
    found = _all(_raised(line))
    assert found and found[0]["status"] == "ok", found


def test_letters_that_name_the_questions_are_asked_about_and_letters_that_are_added_to_are_not():
    assert "ok" not in [r["status"] for r in _rows("a 5\\262 + 1 = 26", "b 3 + 4 = 7", "c 9 - 2 = 7")]
    assert [r["status"] for r in _rows("a + 3 = 5", "b - 4 = 2", "c - 7 = 1")] == ["ok"] * 3


@pytest.mark.parametrize("line", ["\\267 -3 + 5 = 2", "\\267 -2x = 8", "* -7 + 2 = -5"])
def test_a_bullet_is_never_said_as_a_times_sign_with_nothing_before_it(line):
    found = _all(_raised(line))
    assert found and not any(r["status"] == "ok" and r["speech"].startswith("multiplied") for r in found), found


@pytest.mark.parametrize("line", ["1.1 - 3x = 9", "1.6 -3x = 9", "1.3 -4 + 1 = -3", "2.1 - 5 + 6 = 11", "1b - 3x + 5 = 9", "2b -3x = 9", "4b \\(x + 1\\)", "A - 2x + 3 = 9", "N - 5x = 30", "7 - 3x + 5 = 20", "12 - x = 5", "\\(9\\) - 5x = 30",
                                  "Your turn 1 - 3x + 5 = 20", "Try 1 - 3x = 9", "Solution 2 - 5x = 30", "Station 1a - 3x + 5 = 20", "Station 1/ 3x = 9", "Station: 1 - 3x = 9", "Your turn 2 \\(x + 1\\)\\(x + 2\\)", "1-1 x + 5 = 9",
                                  "\\( \\) 5 + 6 = 11", "\\(1a\\) 3x = 9", "2nd - x = 5", "a - 3x = 9", "a/ 3x + 5 = 20"])
def test_a_questions_own_name_before_the_math_is_asked_about(line):
    found = _all(_raised(line))
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("line", ["3x + 5 = 20 \\(+2\\)", "2x + 3 \\(1.5\\)", "2x + 3 \\(1+1\\)", "4x + 3y \\(2m\\)", "5 + 6 = 11 / 1", "5 + 6 = 11 S", "3x + 5 = 20 R", "3x = 9 c", "A = lw T", "5 + 6 = 11 \\( /2\\)", "2x + 3y -1",
                                  "5 + 6 = 11 +1", "5 * 6 = 30 / 2", "2x + 3 - 2 Pts", "2x + 3 - 3 stars", "3x = 15 - x = 5", "3x + 5 = 20 - 5x = 30", "5 > 3 - 2 < 4", "x > 3 - x < 5", "2x + 1 = 5 - y = 5", "3x + 5 = 20 - A", "x = 3 * y = 5",
                                  "x = 3 * x = 5", "2 + 3 = 5 * 4 + 1 = 5"])
def test_points_scores_answer_letters_and_second_facts_are_asked_about(line):
    found = _all(_raised(line))
    assert found and "ok" not in [r["status"] for r in found], found


@pytest.mark.parametrize("line", ["Solve 5 - 3x = 2", "What is 5 - 3x", "1. 5 - 3x = 2", "3a - 2b", "3a - 5 = 1", "x - 3y = 9", "a - 5 = b", "5 - 3 = 2", "12.5 - 3.2", "4 - 1 = 3", "x = 5 - 2 = 3", "2 < x - 1 < 5", "180 - x = 40",
                                  "A = b * h = 5 * 3 = 15", "V = l * w * h = 5 * 4 * 3 = 60", "d = r * t = 60 * 2 = 120", "r = d / t = 120 / 2 = 60", "x = 20 / 3 = 6.67", "2x + 3 = 9", "3x - 4 = 11",
                                  "3x - 4 + 2"])
def test_plain_subtractions_and_formulas_with_their_numbers_are_still_read(line):
    found = _all(_raised(line))
    assert found and found[0]["status"] == "ok", found


def test_lines_that_count_up_with_a_dash_are_asked_about_whatever_comes_after_it():
    assert "ok" not in [r["status"] for r in _rows("3 - 4 + 5", "4 - 2 + 3", "5 - 8 + 1")]
    assert [r["status"] for r in _rows("9 - 4 + 5", "3 - 2 + 3", "7 - 5 + 1")] == ["ok"] * 3


@pytest.mark.parametrize("line", ["Model 12 - 5 =", "Circumference 3.14 * 10 =", "Cost 2.50 + 3.75 =", "Perimeter 2 (8 + 5) =", "2.5 (4) = 10", "Solving 5 - 3x = 2"])
def test_a_word_before_the_math_that_is_no_name(line):
    assert set(_lines(line).values()) == {"ok"}


def test_equations_with_one_letter_each_are_not_a_list_of_letters():
    assert list(_lines("a - 4 = 5", "b - 3 = 2", "c - 8 = 1").values()) == ["ok"] * 3


@pytest.mark.parametrize("own", [{}, {"/Rotate": 90}])
def test_a_page_listed_under_a_turned_and_cropped_branch_too_looks_the_same(own):
    """One page under two branches, and a whole branch listed twice: only the second branch turns and crops what hangs from it."""
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject
    for whole in (False, True):
        w = PdfWriter(clone_from=io.BytesIO(_pdf("straight", "/Helvetica")))
        tree = w._root_object["/Pages"]
        page = tree["/Kids"][0].get_object()
        size = [float(v) for v in page["/MediaBox"]]
        for key, value in own.items():
            page[N(key)] = NumberObject(value)
        first = w._add_object(DictionaryObject({N("/Type"): N("/Pages"), N("/Count"): NumberObject(1), N("/Kids"): ArrayObject([page.indirect_reference]), N("/Parent"): tree.indirect_reference}))
        page[N("/Parent")] = first
        second = w._add_object(DictionaryObject({N("/Type"): N("/Pages"), N("/Count"): NumberObject(1), N("/Kids"): ArrayObject([first if whole else page.indirect_reference]), N("/Parent"): tree.indirect_reference,
                                                 N("/Rotate"): NumberObject(180), N("/CropBox"): ArrayObject([NumberObject(0), NumberObject(0), NumberObject(50), NumberObject(50)])}))
        tree[N("/Kids")] = ArrayObject([first, second])
        tree[N("/Count")] = NumberObject(2)
        out = io.BytesIO()
        w.write(out)
        s = session.open_pdf(out.getvalue())
        readings = [r for n in (1, 2) for r in s.read(n)["readings"]]
        assert len(readings) >= 2
        fixed, report = s.fix(readings, {r["id"]: "words" for r in readings})
        assert not report["pages_not_fixed"]
        pages = PdfReader(io.BytesIO(fixed)).pages
        assert [(p.rotation % 360, [float(v) for v in p.cropbox]) for p in pages] == [(own.get("/Rotate", 0), size)] * 2


def test_a_page_whose_parent_is_nothing_still_opens():
    from pypdf.generic import NullObject
    w = PdfWriter(clone_from=io.BytesIO(_pdf("straight", "/Helvetica")))
    tree = w._root_object["/Pages"]
    page = tree["/Kids"][0].get_object()
    page[N("/Parent")] = NullObject()
    tree[N("/Kids")].append(page.indirect_reference)
    tree[N("/Count")] = NumberObject(2)
    out = io.BytesIO()
    w.write(out)
    s = session.open_pdf(out.getvalue())
    assert s.count == 2 and [r for n in (1, 2) for r in s.read(n)["readings"]]


def test_a_file_i_fixed_before_already_has_words_for_all_its_math():
    """Also where its words have no math word in them."""
    s = session.open_pdf(_pdf("straight", "/Helvetica"))
    readings = s.read(1)["readings"]
    out, report = s.fix(readings, {r["id"]: "six of four" for r in readings})
    assert len(report["formulas_written"]) == len(readings) > 0
    s = session.open_pdf(out)
    again = s.read(1)["readings"]
    assert len(again) == len(readings)
    same, report = s.fix(again, {r["id"]: "other words" for r in again})
    assert [f["tag_why"] for f in report["formulas_skipped"]] == ["already_spoken"] * len(again)
    assert b"other words" not in same


def test_words_on_a_photo_around_the_math_are_not_words_for_it():
    from pypdf.generic import TextStringObject
    s = session.open_pdf(_pdf("straight", "/Helvetica"))
    readings = s.read(1)["readings"]
    out, _ = s.fix(readings, {r["id"]: "six of four" for r in readings})
    w = PdfWriter(clone_from=io.BytesIO(out))
    for o in w._objects:
        if isinstance(o, DictionaryObject) and o.get("/S") == "/Formula":
            o[N("/S")], o[N("/Alt")] = N("/Figure"), TextStringObject("a photo")
    out = io.BytesIO()
    w.write(out)
    s = session.open_pdf(out.getvalue())
    again = s.read(1)["readings"]
    _, report = s.fix(again, {r["id"]: "other words" for r in again})
    assert again and {f["tag_why"] for f in report["formulas_skipped"]} == {"tag_has_its_own_words"}


@pytest.mark.parametrize("lines", [("8 - 3 =", "9 - 3 =", "10 - 3 ="), ("11 - 5 = 6", "12 - 5 = 7", "13 - 5 = 8"), ("3. 1 x 5 = 5",), ("4. 1 m = 100 cm",), ("5. f (x) = 2x + 1",), ("7 = ___ - 2",),
                                   ("P = R - C",), ("x = 180 - A",), ("A - 5 = 10",), ("T - 32 = 50",), ("5 + 7 = 12 L",), ("10 - 3 = 7 g",), ("90 - x = 35",)])
def test_everyday_lines_are_read_without_a_question(lines):
    assert "cant_tell" not in _lines(*lines).values()


@pytest.mark.parametrize("lines", [("1 - 1/2 = 2/4", "2 - 1/3 = 2/6", "3 - 1/4 = 2/8"), ("1 - 5 + 6 = 11", "2 - 7 + 8 = 15", "3 - 2 + 2 = 4"), ("7 - 3x + 5 = 20", "12 - x = 5", "19 - 4x = 8"),
                                   ("1 x + 5 = 9",), ("3. a x + 5 = 9",), ("5 + 6 = 11 S",), ("5 + 6 = ___ - 7 + 8 = ___",), ("3x + 5 = 20 - B",)])
def test_lines_that_can_be_a_question_with_its_number_are_still_asked(lines):
    assert "ok" not in _lines(*lines).values()


@pytest.mark.parametrize("words, why", [("Equation.DSMT4", "tag_has_its_own_words"), ("image1.png", "tag_has_its_own_words"), ("Formula", "tag_has_its_own_words"), ("x plus one", "already_spoken")])
def test_a_formula_tag_with_a_file_name_has_no_words_yet(words, why):
    from pypdf.generic import TextStringObject
    s = session.open_pdf(_pdf("straight", "/Helvetica"))
    readings = s.read(1)["readings"]
    out, _ = s.fix(readings, {r["id"]: "six of four" for r in readings})
    w = PdfWriter(clone_from=io.BytesIO(out))
    for o in w._objects:
        if isinstance(o, DictionaryObject) and o.get("/S") == "/Formula":
            for key in ("/Alt", "/ActualText"):
                if key in o:
                    o[N(key)] = TextStringObject(words)
    out = io.BytesIO()
    w.write(out)
    s = session.open_pdf(out.getvalue())
    again = s.read(1)["readings"]
    _, report = s.fix(again, {r["id"]: "other words" for r in again})
    assert again and {f["tag_why"] for f in report["formulas_skipped"]} == {why}


@pytest.mark.parametrize("line", ["2A - 2x + 1 = 7", "1A - 3x + 5 = 20", "1i - 3x = 9", "1\\(b\\) - 5x = 30", "[ ] 5 + 6 = 11", "[_] 5 + 6 = 11", "\\(__\\) 5 + 6 = 11", "Fig. 1 - x + 5", "Sec. 4 - 5x = 30", "Hw. 4 - 5x = 30",
                                  "Prob. 6 x + 5 = 9", "3x + 5 = 20 [1.5]", "5 + 6 = ___ [0.5]", "3x + 5 = 20 [/2]", "3x + 5 = 20 [_/1]", "3x + 5 = 20 \\(10%\\)", "3x + 5 = 20 \\(5 min\\)", "3x + 5 = 20 \\(1/2\\)", "5 + 6 = 11 \\(1/1\\)",
                                  "x = 5 \\(-1\\)", "5 + 6 = 12 \\(-1\\)", "3x = 15 [-5]", "3x = 15 \\(*3\\)", "y = mx + b \\(2.4\\)", "2x + y = 5 \\(3-1\\)", "y = mx + b \\(4c\\)", "y = mx + b \\(ii\\)", "y = mx + b \\(c\\)", "y = mx + b \\(*\\)",
                                  "\\(x + 1\\)\\(x - 2\\) x = 2", "2\\(x + 1\\) 3\\(x + 2\\)", "\\(2, 3\\) \\(4, 5\\)", "\\(2, 3\\) y = 2x + 1", "f\\(x\\) = 2x + 1 f\\(3\\)", "2\\(3 + 4\\) 14", "-3 + \\(-4\\) -7", "3x = 15 -5", "5 + 6 = 11 \\( \\)",
                                  "3x + 5 = 20 [ ]", "x + 5 = 9 \\(4, 14\\)", "m = 4 \\(-2, 3\\)", "x + 3 = 8 {3, 4, 5}", "3x + 5 = 20 k", "3x + 2x 5x", "7x - 4x 3x", "2x + 5x 3 = 21", "y = 2x 5"])
def test_print_beside_the_math_is_never_part_of_it_in_silence(line):
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("line", ["3 * 4 = 12", "3x + 2x = 5x", "2\\(x + 1\\) = 2x + 2", "2\\(3 + 4\\) = 14", "-3 + \\(-4\\) = -7", "\\(x + 1\\)\\(x - 2\\) = 0", "f\\(x\\) = 2x + 1", "f\\(3\\) = 2\\(3\\) + 1", "\\(2, 3\\)",
                                  "x = 5 cm", "5 cm + 3 cm = 8 cm", "\\(3 + 4\\) x 2", "y = -2x + 5", "y = 3x -2", "5 - \\(-3\\) = 8", "P = 2\\(l + w\\)", "x = {-5, 5}", "2x + 3y = 12", "y = 3\\(-2\\)",
                                  "5 + 6 = ___", "3x - 5 > 10", "x = -3", "\\(4 + 2\\) * 3", "2 + 3 \\(4\\) = 14"])
def test_the_plain_lines_next_to_those_are_read(line):
    assert set(_lines(line).values()) == {"ok"}


def test_words_in_a_mark_inside_my_formula_tag_are_words_for_it():
    """The engine puts the words of a fraction in a span inside the Formula tag. Opened again, that math has its words. It is not "no safe place"."""
    s = session.open_pdf(_drawn("BT /F1 12 Tf 60 400 Td (y =) Tj ET BT /F1 12 Tf 86 408 Td (3) Tj ET 84 405 11 .7 re f BT /F1 12 Tf 86 393 Td (4) Tj ET BT /F1 12 Tf 100 400 Td (+ 5) Tj ET"))
    readings = s.read(1)["readings"]
    out, report = s.fix(readings, {r["id"]: "four, then x bar" for r in readings})
    assert len(report["formulas_written"]) == len(readings) == 1
    s = session.open_pdf(out)
    again = s.read(1)["readings"]
    _, report = s.fix(again, {r["id"]: "other" for r in again})
    assert again and {f["tag_why"] for f in report["formulas_skipped"]} == {"already_spoken"}


@pytest.mark.parametrize("line", ["[1] 5 + 6 = 11", "[2] 12 / 4", "|-8| = 8 |5| = 5", "-2\\(x + 4\\) -2x - 8", "x^2 - 9 \\(x + 3\\)\\(x - 3\\)", "a + b b + a", "2\\(x + 1\\) x + 1",
                                  "2x + 3 \\(x = 4\\)", "2x + 3 x = 4", "3x + 5 = 20 [0.5 pt]", "3x + 5 = 20 \\(0.5 pt\\)", "3x = 15 \\(L4\\)", "5 + 6 = 11 -0.5", "7 x 8 \\(1/2\\)", "3 y = 2x", "1 -4x = 12", "x = 5 - B"])
def test_the_next_thing_on_the_line_is_never_read_into_the_math(line):
    """An answer, the next problem, points in brackets, or what the letter is, one space after the math."""
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("line", ["A = l w", "\\(3 + 4\\) cm", "1 yd = 3 ft", "y = 2x - 1", "x = 5 - 0.5", "2x + 3x = 10", "|-8| = 8", "a + b = b + a", "x = 180 - A", "17 / 5 = 3 R2"])
def test_the_plain_lines_next_to_these_are_read(line):
    assert set(_lines(line).values()) == {"ok"}


@pytest.mark.parametrize("line, false", [("1. 5+6= 2. 7+8= 3. 9-4=", "equals two"), ("1. 5 + 6 = 2. 7 + 8 =", "equals two"), ("10. 12 / 3 = 11. 24 / 6 =", "equals eleven"), ("13. -3 + 5 = 14. 2 + 2 =", "equals fourteen"),
                                         ("1. 5 + 6 = ___ 2. 7 + 8 = ___", "blank two"), ("a. 5 + 6 = b. 7 + 8 =", "equals b"), ("5. x + 3 = 6. y - 4 =", "equals six")])
def test_the_next_question_number_is_never_the_answer(line, false):
    said = {r["speech"]: r["status"] for r in _all(f"BT /F1 12 Tf 60 700 Td ({line}) Tj ET")}
    assert not [s for s, status in said.items() if status == "ok" and s.endswith(false)]


def test_an_answer_at_the_end_of_a_sentence_is_still_the_answer():
    assert "ok" in {r["status"] for r in _all("BT /F1 12 Tf 60 700 Td (5 + 6 = 11. Then add 3.) Tj ET")}


@pytest.mark.parametrize("line", ["1.\\) 5 + 6 = 2.\\) 7 + 8 =", "1. 3 ft = 4. 5 yd = 7. 2 mi =", "10.\\) 3 ft = 11.\\) 5 yd =", "1. x = 5. y =", "1b. 7 + 8 = 1c. 9 + 4 ="])
def test_a_question_number_is_not_the_answer_however_it_is_printed(line):
    said = [(r["speech"], r["status"]) for r in _all(f"BT /F1 12 Tf 60 700 Td ({line}) Tj ET")]
    assert not [s for s, status in said if status == "ok" and s.endswith(("equals two", "equals four", "equals eleven", "equals five", "equals one c", "equals seven"))]


@pytest.mark.parametrize("line", ["-4 * 5 -20", "-2\\(3\\) -6", "x = 5 -1", "5 + 6 = 11 -1/2", "3x + 5 = 20 \\(0.5 ea\\)", "[1.5] -3 + 8", "___ -4 + 6 = 2", "24 = 3 * ___ 8", "x + 3 x = 4",
                                  "x = 5 x + 7", "x = 50 y = 130", "25% + 10% 35%", "x = 10% 2x = 20%", "5 |-5|", "[1] $5 + $3", "1 yd = 3 ft 1 mi = 5,280 ft", "5 cm + 3 cm = 8 cm 6 cm + 2 cm = 8 cm",
                                  "9m + 4n - 2m 7m + 4n", "n + 3 n - 2", "2 + 3 * 4 \\(2 + 3\\) * 4", "-20 + 16 Add -20 + 16", "Max 5 + 3"])
def test_two_things_side_by_side_are_never_one(line):
    """The answer, the next problem, a score or a word, one space after the math."""
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("line", ["2\\(x + 1\\) = 8", "2 ft > 1 ft", "y = -2 \\(x + 1\\)\\(x - 3\\)", "25% + 10% = 35%", "|-7| = 7", "-4 * 5 = -20", "x = -5", "y = -3x + 7",
                                  "5 cm + 3 cm = 8 cm", "$5 + $3 = $8", "\\(x + 3\\)\\(x - 2\\) = 0", "9m + 4n - 2m", "n + 3n - 2", "-2x - 3x = -5x", "4 + ___ = 10"])
def test_the_plain_lines_next_to_two_things_are_read(line):
    assert set(_lines(line).values()) == {"ok"}


@pytest.mark.parametrize("room, sure", [(1, True), (5, False)])
def test_a_whole_number_a_space_before_a_fraction_may_be_the_answer_beside_it(room, sure):
    """4x = 3 and then 3 over 4 with a word's room between them: three and three fourths, or the answer three fourths?"""
    at = 94 + room
    said = {r["status"] for r in _all(f"BT /F1 12 Tf 60 700 Td (4x = 3) Tj ET BT /F1 12 Tf {at} 708 Td (3) Tj ET {at - 1} 705 9 .7 re f BT /F1 12 Tf {at} 693 Td (4) Tj ET")}
    assert ("ok" in said) is sure


def test_by_and_my_in_a_line_with_letters_are_not_words():
    assert not session.A_WORD.search("Ax + By = C") and session.A_WORD.search("5x = 10 By -2") and session.A_WORD.search("x + 5 = 12 Add -5")


@pytest.mark.parametrize("line", ["2:3 = 8:___", "2:3 = 8: ____", "2 : 3 = 8 : ___", "1:4 = 3:?", "2:3:5 = 4:6:___", "3:4 = 9:", "___:12 = 2:3", "?:12 = 2:3", "__ : 12 = 2 : 3"])
def test_a_ratio_with_an_empty_place_is_never_cut_there(line):
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("line", ["2:3 = 4:6", "12 : 3 = 4 : 1", "2:3 = 4:6. Why?", "Is it true: 5 + 6 = 11"])
def test_a_whole_ratio_is_read(line):
    assert "ok" in _lines(line).values()


def _two(above, below, right=0, step=16):
    return {r["speech"]: r["status"] for r in _all(f"BT /F1 12 Tf 60 700 Td ({above}) Tj ET BT /F1 12 Tf {60 + right} {700 - step} Td ({below}) Tj ET")}


@pytest.mark.parametrize("above, below, right", [("3a + 4b - 2a + 7b", "+ 5", 0), ("6. 3a + 4b - 2a + 7b", "+ 5", 13), ("3a + 4b - 2a + 7b", "- 5", 0), ("6. 3a + 4b - 2a + 7b", "-5", 13), ("$12.50 + $3.25", "+ $4.75", 0),
                                                 ("6. 2x + 7 - 5x", "= 3x - 11", 13), ("6. 3x + 5 = 20 - 4x", "+ 11", 0), ("3a + 4b -", "2a + 7b + 5", 0), ("\\(x + 3\\)\\(x -", "2\\) + 4x - 1", 0)])
def test_a_problem_too_long_for_its_column_is_never_half_read(above, below, right):
    assert "ok" not in _two(above, below, right).values()


def test_the_line_goes_on_below_even_with_the_next_column_close_by():
    said = {r["speech"]: r["status"] for r in _all("BT /F1 12 Tf 60 700 Td (6. 3a + 4b - 2a) Tj ET BT /F1 12 Tf 152 700 Td (7. 8 + 9) Tj ET BT /F1 12 Tf 60 684 Td (+ 7b) Tj ET")}
    assert not [s for s, status in said.items() if status == "ok" and "four b" in s]


@pytest.mark.parametrize("above, below", [("-3 + 5", "-4 + 2"), ("1. -3 + 5", "2. -4 + 2"), ("3x + 4", "4 + 5"), ("3x + 4", "5x - 2")])
def test_two_problems_one_under_the_other_are_read(above, below):
    assert set(_two(above, below).values()) == {"ok"}


@pytest.mark.parametrize("line", ["3x + 5 = 20 - 4x + 11. 2x + 7 - 5x", "-2x + 9 = 4x - 1514. 5x + 3"])
def test_the_next_columns_number_is_no_part_of_the_line(line):
    assert not [s for s, status in _lines(line).items() if status == "ok" and "equals" in s]


@pytest.mark.parametrize("line", ["5 + 6 x = 11", "3 * 4 n = 12", "180 - 110 y = 70", "-8 + 3 x = -5", "5\\(3\\) + 2 y = 17", "\\(8 - 3\\)/5 m = 1", "$5 + $3 x = $8", "90 - 35 x = 55", "2, 5, 8, 11 d = 3", "24, 36 GCF = 12",
                                  "45 + 9 total = 54", "8 * 5 A = 40", "54/9 n = 6", "3\\(4\\) - 5 f\\(4\\) = 7", "3, 9, 27, 81 +3"])
def test_an_answer_with_a_letter_a_space_after_the_problem_is_no_factor(line):
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("line", ["5 + 6x = 11", "90 - 35x = 55", "5/8 x = 3", "3x + 5 = 20", "12 = 4n"])
def test_a_number_at_its_letter_is_a_factor(line):
    assert set(_lines(line).values()) == {"ok"}


@pytest.mark.parametrize("line", ["x/y y/x", "a/b y/x", "1/x x + 3", "x = 5/x x + 3", "y = -x x/y", "-2\\(x + 1\\) x/3", "3x = 12 /3 /3", "{2} 5 + 6", "12 * 7 Area = 84", "9 + 6 x > 14", "30% of 90 n = 27", "2:3 = 4:___ = 6:___"])
def test_two_things_with_a_stroke_or_a_note_between_are_asked_about(line):
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("line", ["20% of 50 = 10", "What is 20% of 50?", "15% of x = 30", "12/3/2 = 2", "5 cm + 3 cm = 8 cm", "126.5 mm x 2840 km/mm = 359,000 km"])
def test_percent_of_and_units_are_read(line):
    assert "ok" in _lines(line).values()


@pytest.mark.parametrize("above, below, right", [("90 + 35 + 40", "+ 15", 0), ("12% + 35% + 18%", "+ 20%", 0), ("3 \\225 4 \\225 5", "\\225 6", 0), ("40 * 1.25 = 50 * 2 = 100", "= 25 * 4", 0),
                                                 ("6. 4 + \\(3x + 2x - 5\\)", "+ \\(5x - 4x + 7\\)", 13)])
def test_more_problems_that_go_on_below_are_never_half_read(above, below, right):
    assert "ok" not in _two(above, below, right).values()


def test_a_problem_at_double_spacing_is_never_half_read():
    assert "ok" not in _two("3a + 4b - 2a + 7b", "+ 5", 0, 24).values()


@pytest.mark.parametrize("above", ["BT /F1 12 Tf 60 700 Td (3x) Tj ET BT /F1 7 Tf 72.7 705 Td (2) Tj ET BT /F1 12 Tf 80 700 Td (- 5x + 2x) Tj ET BT /F1 7 Tf 130 705 Td (2) Tj ET BT /F1 12 Tf 137 700 Td (+ 8x) Tj ET"])
def test_a_problem_with_powers_that_goes_on_below_is_never_half_read(above):
    said = {r["speech"]: r["status"] for r in _all(above + " BT /F1 12 Tf 60 684 Td (- 4) Tj ET")}
    assert "ok" not in said.values()
    assert "ok" in {r["status"] for r in _all(above)}


@pytest.mark.parametrize("line", ["A = 8 * 5 A = 40", "Area = 3 * 4 Area = 12", "Mean = 24 / 6 Mean = 4", "Area = 9 * 2 Perimeter = 22", "GCF = 4 LCM = 24", "rate = 120 / 2 rate = 60", "Mean = 5 Median = 4 Mode = 3"])
def test_two_named_answers_on_one_line_are_asked_about(line):
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("line", ["6% tax on $25 = $1.50", "mean of 2, 4, 6 = 4"])
def test_the_end_of_a_line_that_is_wrong_on_its_own_is_asked_about(line):
    assert not [s for s, status in _lines(line).items() if status == "ok" and "equals" in s]


@pytest.mark.parametrize("line", ["V = 3 cm = 30 mm", "P = 2L + 2W", "3 ft = 36 in = 1 yd", "1 mile = 5,280 feet", "A = 12", "y = 12 + 5x"])
def test_one_name_and_units_are_read(line):
    assert "ok" in _lines(line).values()


STACKED = "BT /F1 9 Tf 62 706 Td (%s) Tj ET BT /F1 9 Tf 62 694 Td (%s) Tj ET 0.7 w 60 703 m 74 703 l S BT /F1 12 Tf 77.5 700 Td (%s) Tj ET"


@pytest.mark.parametrize("top, bottom, rest, read", [("12", "4", "x = 3", False), ("3", "4", "n = 75%", False), ("48", "6", "n = 8", False), ("2", "3", "x = 6", True)])
def test_a_stacked_fraction_and_what_it_comes_to(top, bottom, rest, read):
    assert ("ok" in {r["status"] for r in _all(STACKED % (top, bottom, rest))}) is read


@pytest.mark.parametrize("line", ["First, 3 + 4 = 7", "5 + 5, 6 + 4, 7 + 3", "Solve \\(show steps\\): 3x + 5 = 20"])
def test_plain_lines_are_read_without_a_question(line):
    assert "ok" in _lines(line).values()


@pytest.mark.parametrize("above, below, step", [("3x + 2y = 16", "+ 3x - 2y = 8", 16), ("2. -3 + 5 = ___", "-4", 24)])
def test_a_line_of_its_own_below_does_not_make_the_one_above_unsure(above, below, step):
    said = _two(above, below, 0, step)
    assert [s for s, status in said.items() if status == "ok" and "equals" in s]


@pytest.mark.parametrize("above, below, right", [("20 + -11 + -7", "+ 2", 0), ("-5 + -8 + 12 + -3", "+ -6", 0), ("9 + ___ + ___ + 1", "= 15", 0), ("AB + BC + CD", "+ DA = 24", 0), ("12 cm * 5 cm * 3", "cm", 0), ("2 thousands + 5", "hundreds", 0),
                                                 ("4 lb 6 oz + 3 lb 12", "oz", 0), ("7 x 6 + 8 x 9 x", "2", 0), ("8 x 12 = 8 x 10 + 8", "x 2", 0), ("45,000 - 12,500 \\226", "8,750", 0), ("245 / 12 = 20", "R 5", 0), ("sin 30 + cos 60", "+ tan 45", 0),
                                                 ("\\(10\\)\\(-5\\)\\(2\\)", "\\(-3\\) = 300", 0), ("2x + 3 >", "6y + 4", 0), ("25% of 80 + 10%", "of 50", 0)])
def test_signs_units_and_brackets_that_go_on_below_are_never_half_read(above, below, right):
    assert "ok" not in _two(above, below, right).values()


@pytest.mark.parametrize("line", ["6/8 = 3:__", "3/4 = 9:___", "75% = 3:___", "___:8 = 3/4", "3, 5, __, 9 n = 7", "4, 8, __, 16 + 4", "2, 4, ?, 16 r = 2", "5, 10, x, 20 x = 15"])
def test_a_place_left_open_before_or_after_is_asked_about(line):
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("below", ["\\(a\\) 2", "\\(A\\) 12 \\(B\\) 13", "\\(2 pts\\)", "\\(0, 1\\)"])
def test_choices_and_points_under_a_problem_leave_it_alone(below):
    said = _two("1. 3x + 5x", below, 13)
    assert [s for s, status in said.items() if status == "ok" and "three x plus five x" in s]


@pytest.mark.parametrize("line", ["1. 7 = 8", "length = 2 feet = 24 inches", "2/3 x = 6"])
def test_true_or_false_and_units_are_read(line):
    assert "ok" in _lines(line).values()


@pytest.mark.parametrize("top, bottom, rest", [("5", "6", "d = 0.83"), ("1", "3", "x = 33%")])
def test_a_stacked_fraction_and_what_it_rounds_to_is_asked_about(top, bottom, rest):
    assert "ok" not in {r["status"] for r in _all(STACKED % (top, bottom, rest))}


def test_a_line_that_starts_with_a_stacked_fraction_under_a_sign_is_asked_about():
    above = "BT /F1 12 Tf 60 728 Td (y = 2x + 4 -) Tj ET "
    assert "ok" not in {r["status"] for r in _all(above + STACKED % ("1", "3", "x + 2")) if "third" in r["speech"]}


@pytest.mark.parametrize("line", ["AB = 2x AC = 5x", "V = Bh A = 12", "AB + BC = AC AB = 5", "P = 2l + 2w A = 20"])
def test_two_facts_are_asked_about_when_the_first_ends_in_a_letter(line):
    assert "ok" not in _lines(line).values()


def test_a_damaged_page_is_not_called_an_empty_one():
    doc = session.open_pdf(_drawn("BT /F1 12 Tf 60 700 Td (3x + 5 = 20) Tj ET"), "")
    page = doc.content(1)
    page.glyphs, page.broken = [], True
    with pytest.raises(ValueError):
        doc.read(1)


@pytest.mark.parametrize("above, below", [("7 \\327 12 = 7 \\327 10 + 7", "\\327 2 = 84"), ("60% of 45 = 0.6", "\\327 45 = 27"), ("2 X 10,000 + 6 X", "1,000"), ("12 cm + 8 cm + 15", "cm = 35 cm"), ("10 cm x 5 cm x 2", "cm."), ("12 cm - 8", "cm. Find the rest."), ("12 feet x 9", "feet."), ("8 m + 5 m + 3", "m."), ("8 m + 5 m + 3", "m\\)"), ("3 ft = 36", "in."), ("5m + 8m + 3", "m"), ("4 m x 3", "m. A second rug is 5 m by 2 m."), ("4 m x 3 m x 2", "m. I want to cover half."), ("2 L + 3", "L. $5 each."), ("5 m x 3", "m. 4 friends share it."), ("5m x 3m x 2", "m. Find its volume."), ("8 m + 5 m + 3", "m = ____ m"), ("5 hundreds + 2", "hundreds = 700"),
                                          ("240 miles \\367 4", "hours = 60 mph"), ("1.5 L + 0.75 L + 0.5", "L = 2.75 L"), ("8,300 \\367 9 = 922 r", "2"), ("245 \\367 12 = 20", "r 5"), ("\\(-10\\)\\(-5\\)\\(2\\)", "+ 5"), ("90 + 35", "- -6")])
def test_the_second_line_of_a_sum_or_a_measure_is_never_dropped(above, below):
    data = _drawn(" ".join(f"BT /F1 12 Tf 60 {y} Td ({t}) Tj ET" for y, t in ((700, above), (685, below))))
    writer = PdfWriter(io.BytesIO(data))      # with the signs for times and divided by
    writer.pages[0]["/Resources"]["/Font"]["/F1"][N("/Encoding")] = N("/WinAnsiEncoding")
    out = io.BytesIO()
    writer.write(out)
    assert "ok" not in {r["status"] for r in session.open_pdf(out.getvalue()).read(1)["readings"]}


@pytest.mark.parametrize("line", ["yards = 4 feet = 12", "hours = 2 minutes = 120", "Q3, 5 + 4", "3 cm, 5 cm, 7 n = 4", "Legs: 6, 8 c = 10", "Sequence: 8, 11 d = 3", "Skip count by 5: 5, 10 + 5"])
def test_two_units_and_items_of_a_list_are_asked_about(line):
    assert "ok" not in _lines(line).values()


@pytest.mark.parametrize("above, below", [("f\\) 2g + 5 = 11", "g\\) 3h + 2 = 8"), ("3m + 5 = 20", "m + 4 = 9"), ("l. 5 m + 3", "m. 4 + 5"), ("\\(-2\\)\\(-3\\)", "\\(-4\\)\\(-5\\)")])
def test_two_problems_one_under_the_other_are_both_read(above, below):
    assert set(_two(above, below, 0).values()) == {"ok"}
