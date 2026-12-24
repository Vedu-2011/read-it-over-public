"""Job 060, reviewer round 12: every page here once gave a wrong reading with status ok; now the reader says "can't tell" or reads it
right. The browser-made pages of that round are rebuilt from the places their marks had. The last tests keep good readings alive."""
import pytest

from engine import reader

from .pdfmaker import make_pdf, type0_font
from .test_adversary import HF
from .test_adversary_ink import speeches
from .test_adversary_r6 import bar, ok, t, width

FROM = {ch: 65 + k for k, ch in enumerate("\u2192\u203e\u00af\u02d9~\u221a\u2212\u00f7\u03c0\u00d7")}


def page(*parts, bars=()) -> list[str]:
    """(text, x, y, size) in Helvetica, the marks in FROM from a second font that names them, and drawn bars (x, y, width).
    The readings that are sure."""
    out = "".join(bar(*b) for b in bars)
    for s, x, y, size in parts:
        for ch in s:
            if ch in FROM:
                out += f"BT /Z {size} Tf {x:.2f} {y} Td <{FROM[ch]:04x}> Tj ET\n"
                x += 0.6 * size
            else:
                out += t(ch, round(x, 2), y, size) if ch != " " else ""
                x += width(ch, size)
    fonts = dict(HF, **{"/Z": lambda w: type0_font(w, {c: ch for ch, c in FROM.items()}, 600)})
    return [s for status, s in speeches(make_pdf(out.encode("latin-1"), fonts)) if status == "ok"]


def in_line(*parts, x: float = 72.0) -> list[str]:
    """Text, or (top, bottom) for a stacked fraction, beside each other."""
    placed, bars = [], []
    for p in parts:
        if isinstance(p, str):
            placed.append((p, x, 640, 12))
            x += sum(7.2 if ch in FROM else width(ch, 12) for ch in p)
            continue
        wide = max(sum(5.1 if ch in FROM else width(ch, 8.5) for ch in half) for half in p)
        for half, y in zip(p, (644.5, 635)):
            own = sum(5.1 if ch in FROM else width(ch, 8.5) for ch in half)
            placed.append((half, x + 0.7 + (wide - own) / 2, y, 8.5))
        bars.append((x + 0.7, 643, wide))
        x += wide + 1.4
    return page(*placed, bars=bars)


def raised(*parts, x: float = 72.0) -> list[str]:
    """Text, and (text,) for a small raised mark, beside each other."""
    placed = []
    for p in parts:
        s, y, size = (p, 640, 12) if isinstance(p, str) else (p[0], 644.8, 8)
        placed.append((s, x, y, size))
        x += sum(0.6 * size if ch in FROM else width(ch, size) for ch in s)
    return page(*placed)


@pytest.mark.parametrize("parts", [
    ("3", ("x", "2"), " + 1 = 5"), ("y = \u22122", ("x", "3"), " + 1"), ("5", ("a", "b"), " = 10"), ("x = 2", ("\u03c0", "3")), ("0.5", ("1", "4"), " = 2"),
    ("100", ("r", "12"), " = 5"), ("60", ("mi", "h"), " \u00d7 2 = 120"), ("v = 25", ("m", "s")), ("5", ("m", "s"), " + 3", ("m", "s"), " = 8", ("m", "s")),
])
def test_a_number_before_a_fraction_is_no_sum(parts):
    """"3 x/2" was read "three and x over two"."""
    assert not any(" and " in s for s in in_line(*parts))


@pytest.mark.parametrize("mark, x, y", [("\u2192", 73.0, 647), ("\u203e", 73.5, 647), ("\u02d9", 74.0, 647.6), ("~", 73.0, 635.3)])
def test_a_mark_over_or_under_a_letter_is_not_dropped(mark, x, y):
    assert page((mark, x, y, 8.5), ("v = 3", 72, 640, 12)) == []


@pytest.mark.parametrize("mark", ["\u00af", "\u02d9"])
def test_a_repeating_mark_over_a_digit_is_not_dropped(mark):
    assert page((mark, 72 + width("0.", 12) + 1, 650, 8.5), ("0.3 + 1", 72, 640, 12)) == []


def test_small_words_under_max_are_not_dropped():
    assert page(("x", 81, 634, 8.5), ("max 2x + 1", 72, 640, 12)) == []


@pytest.mark.parametrize("parts", [("A ", ("1", "2")), ("D ", "\u2212", ("x", "2")), ("A ", ("x", "2")), ("(C) x + ", ("1", "2"))])
def test_a_choice_letter_is_no_part_of_the_math(parts):
    assert not any(s.startswith(("a ", "d ", "open")) for s in in_line(*parts))


def test_a_choice_letter_before_a_root():
    x = 72 + width("F ", 12)
    assert page(("F ", 72, 640, 12), ("\u221a", x, 640, 12), ("16", x + 7.2, 640, 12), bars=[(x + 7.2, 650.5, 13.4)]) == []


@pytest.mark.parametrize("text", ["-2 -1 +1", "+2 -5 +3", "-3  +3"])
def test_signed_numbers_in_a_row_are_a_list(text):
    assert ok(t(text)) == []


@pytest.mark.parametrize("parts", [
    (("5", "8"), " in. + ", ("1", "8"), " in."), (("3", "4"), " of a pizza + ", ("1", "4")), (("1", "2"), " of 8 = 4"), (("a", "b"), " : ", ("c", "d")),
])
def test_a_fraction_is_not_cut_out_of_its_sum(parts):
    assert in_line(*parts) == []


@pytest.mark.parametrize("text", [
    "3 times the quantity x + 5", "3 times the quantity x + 5 = 21", "3 + 5 all over 2", "x + 5 quantity squared", "n choose 2 + 1", "log of x + 5",
    "x over 2 + 3", "5 + 3 factorial",
])
def test_words_that_change_the_math(text):
    assert ok(t(text)) == []


@pytest.mark.parametrize("parts", [
    ("x + 5 = 12", ("1",)), ("The rate is 5 \u00d7 4 = 20", ("3",), "."), ("the (n + 1)", ("th",), " term"), ("x", ("o",), " + 30"),
    ("30", ("0",), " + 60", ("0",), " = 90", ("0",)), ("$5", ("99",), " + $3"), ("P(A", ("c",), ") = 1 - P(A)"), ("A", ("T",), " + 1 = 3"),
])
def test_raised_marks_that_are_no_power(parts):
    assert raised(*parts) == []


@pytest.mark.parametrize("text, says", [
    ("3/4 \u00f7 1/2 = 3/2", "three fourths divided by one half equals three halves"), ("6 \u00f7 1/2 = 12", "six divided by one half equals twelve"),
    ("5 + 2/3 \u00f7 4/5", "five plus two thirds divided by four fifths"),
])
def test_dividing_by_a_typed_fraction(text, says):
    assert page((text, 72, 640, 12)) == [says]


@pytest.mark.parametrize("text", ["6\u00f71/2 = 12", "6 \u00f7 1 / 2 = 12"])
def test_a_slash_after_a_division_sign_that_could_be_both(text):
    assert page((text, 72, 640, 12)) == []


@pytest.mark.parametrize("parts", [("{2", ("1", "2"), ", 3}"), ("{", ("1", "2"), ", ", ("3", "4"), "}")])
def test_the_braces_of_a_set_are_not_dropped(parts):
    assert in_line(*parts) == []


@pytest.mark.parametrize("text", ["x = 5 \u2192 y = 3", "3 + 5 = 8 \u2192 8 + 2 = 10"])
def test_an_arrow_between_two_sums(text):
    assert page((text, 72, 640, 12)) == []


@pytest.mark.parametrize("parts, says", [
    (("2", ("1", "2"), " + 1", ("1", "4"), " = 3", ("3", "4")), "two and one half plus one and one fourth equals three and three fourths"),
    (("Eat ", ("1", "2"), " of the pizza."), "one half"), (("x = ", ("1", "2")), "x equals one half"),
])
def test_mixed_numbers_and_fractions_are_still_read(parts, says):
    assert in_line(*parts) == [says]


@pytest.mark.parametrize("parts, says", [
    (("5", ("0",), " = 1"), "five to the power of zero equals one"), (("25", ("0",), " = 1"), "twenty five to the power of zero equals one"),
    (("1000 = 10", ("3",)), "one thousand equals ten cubed"), (("x", ("2",), " + 1"), "x squared plus one"),
    (("3 \u00d7 3 \u00d7 3 = 3", ("3",)), "three multiplied by three multiplied by three equals three cubed"),
])
def test_real_powers_are_still_read(parts, says):
    assert raised(*parts) == [says]


@pytest.mark.parametrize("text, says", [
    ("5 - 3 + 2", "five minus three plus two"), ("5 - 3 = 2", "five minus three equals two"), ("Choose (3,4) now.", "open parenthesis three comma four close parenthesis"),
    ("A = 2 + 3", "a equals two plus three"),
])
def test_plain_lines_are_still_read(text, says):
    assert ok(t(text)) == [says]


def test_a_power_before_a_typed_slash_does_not_stop_the_reader():
    """This stopped the whole file for one commit."""
    assert raised("v = 3 \u00d7 10", ("8",), " m/n") == ["v equals three multiplied by ten to the power of eight end power m divided by n"]
    assert raised("v = 3 \u00d7 10", ("8",), " m/s") == []          # a speed, not a division (fh7 050)


@pytest.mark.parametrize("parts", [("x", ("2",), " 3/4"), ("E = mc", ("2",), " 1/2"), ("v = 3 \u00d7 10", ("8",), " 1/2")])
def test_a_typed_fraction_right_after_a_power(parts):
    assert raised(*parts) == []


def test_other_parts_before_a_typed_slash_do_not_stop_the_reader():
    x = 72 + 7.2
    for s in in_line("v = 2", ("1", "2"), " m/s") + in_line("A = ", ("1", "2"), " b/2") + page(("\u221a", 72, 640, 12), ("16", x, 640, 12), (" 3/4 = 3", x + 13.4, 640, 12), bars=[(x, 650.5, 13.4)]):
        assert "one half" in s


@pytest.mark.parametrize("parts", [(("5", "8"), " in. - ", ("1", "8"), " in."), (("5", "8"), " in. \u2212 ", ("1", "8"), " in.")])
def test_a_minus_after_a_unit_goes_on(parts):
    assert in_line(*parts) == []


@pytest.mark.parametrize("text", ["12 \u00f7 6/2 = 1", "100 \u00f7 10/5 = 2"])
def test_a_large_number_over_a_small_one_after_a_division_sign(text):
    assert page((text, 72, 640, 12)) == []


@pytest.mark.parametrize("parts, says", [
    (("3", ("1", "4"), " = 2", ("5", "4")), "three and one fourth equals two and five fourths"), (("5 = 4", ("3", "3")), "five equals four and three thirds"),
    (("1", ("4", "4"), " = 2"), "one and four fourths equals two"),
])
def test_regrouped_mixed_numbers_are_still_read(parts, says):
    assert in_line(*parts) == [says]


@pytest.mark.parametrize("parts", [("2", ("3", "2"), " = 3"), ("6", ("5", "4"), " + 1")])
def test_a_number_before_a_fraction_larger_than_one(parts):
    assert in_line(*parts) == []


@pytest.mark.parametrize("parts, says", [
    (("1 \u00d7 1 \u00d7 1 = 1", ("3",)), "one multiplied by one multiplied by one equals one cubed"),
])
def test_zero_and_one_with_powers(parts, says):
    assert raised(*parts) == [says]


@pytest.mark.parametrize("parts", [
    ("c", ("2",), " = 5", ("2",), " + 7", ("2",), " - 2(5)(7) cos 60", ("0",)), ("x", ("2",), " + 30", ("0",), " = 90", ("0",)),
    ("s = 5", ("2",), " (30", ("0",), ")"), ("30", ("0",), " + 60", ("0",), " = 90", ("2",)), ("40 + 60 = 100", ("0",)),
    ("90", ("0",), " \u00f7 360", ("0",), " \u00d7 5", ("2",)), ("45", ("0",), " + 3", ("2",), " \u00d7 5 = 90", ("0",)), ("15", ("0",), " + 2", ("3",)),
    ("15", ("0",), " - 20", ("0",), " = -5", ("2",)), ("1 \u00d7 1 = 1", ("12",)),
])
def test_degrees_next_to_a_real_power(parts):
    assert raised(*parts) == []


@pytest.mark.parametrize("parts", [
    ("2", ("5", "4"), " = 2", ("1", "2")), ("3", ("5", "4"), " = ", ("15", "4"), " = 3", ("3", "4")), ("2", ("3", "2"), " \u00d7 1", ("1", "2"), " = 4", ("1", "2")),
    ("3", ("3", "2"), " = 4", ("1", "2")), ("2", ("3", "2"), " + 4", ("3", "2"), " = 9"), ("2", ("5", "4"), " = 2", ("5", "4")), ("2", ("5", "4"), " \u00d7 2", ("1", "2")),
])
def test_a_number_times_a_fraction_is_no_mixed_number(parts):
    assert in_line(*parts) == []


@pytest.mark.parametrize("text", [
    "3 times the quantity x + 5", "3 times the quantity of x + 5", "y - the quantity x + 5", "x the quantity x + 5 = 3", "sin the quantity x + 5",
    "3 times the sum x + 5", "two times the entire big quantity x + 5", "3 times the quantity: x + 5",
])
def test_words_that_do_something_to_the_whole_sum(text):
    assert [s for s in ok(t(text)) if "five" in s] == []


@pytest.mark.parametrize("parts", [("5 - 4 = 1", ("2",)), ("3 - 3 = 0", ("2",)), ("x = 6 - 5 = 1", ("2",)), ("x = 2 \u00d7 6 = 12", ("2",))])
def test_a_footnote_after_a_small_answer(parts):
    assert raised(*parts) == []


@pytest.mark.parametrize("parts", [
    (("5", "8"), " in.-", ("1", "8"), " in."), (("5", "8"), " in. -", ("1", "8"), " in."), (("5", "8"), " inch. - ", ("1", "8"), " in."),
    (("5", "8"), " sq. in. - ", ("1", "8"), " sq. in."),
])
def test_other_ways_to_go_on_after_a_unit(parts):
    assert in_line(*parts) == []


@pytest.mark.parametrize("parts, says", [
    ((("1", "2"), " of the class - see page 4."), "one half"), (("2/3 \u00f7 5/4 = 8/15",), "two thirds divided by five fourths equals eight fifteenths"),
    (("5", ("1", "2"), " \u00f7 3/2"), "five and one half divided by three halves"),
])
def test_right_readings_the_last_review_wanted_back(parts, says):
    assert in_line(*parts) == [says]


def test_degrees_inside_a_fraction():
    """The part of a circle: 90 degrees over 360 degrees, times 3.14 times 6 squared."""
    placed = [("90", 72, 648, 12), ("0", 85.4, 652.5, 8), ("360", 72, 632, 12), ("0", 92.1, 636.5, 8), (" \u00d7 3.14 \u00d7 6", 98, 640, 12)]
    assert page(*placed, bars=[(71, 643.5, 27)]) == []


@pytest.mark.parametrize("body", [
    "(3 + 4 = 7 ~)", "(~ 3 + 4 = 7)", "(3 + 4 = 7) Tj ET BT /F1 0 Tf 72 700 Td (hello ~ * 5)",     # these three stopped the engine
    "(1/2)", "(5 < 6)", "(7)", "(x = 7)", "(3x)", "(12 + 5 ~)",
    "(3) Tj /F1 12 Tf 8 0 Td (+ 4 = 7)", "(x) Tj /F1 12 Tf 0 0 Td (^ + 1 = 5)",
])
def test_letters_of_size_0_stop_nothing_and_are_never_sure(body):
    """Found by the random pages (engine.dev.fuzz): letters printed at font size 0."""
    got = speeches(make_pdf(f"BT /F1 0 Tf 72 700 Td {body} Tj ET".encode(), HF))      # an engine stop warns, and that fails the test
    assert [s for status, s in got if status == "ok"] == []


def test_a_word_of_size_0_beside_a_line_does_not_lose_the_file():
    content = (b"BT /F1 12 Tf 72 600 Td (3 + 4 = 7) Tj ET 72 560 60 0.5 re f "
               b"BT /F1 12 Tf 74 563 Td (Name) Tj ET BT /F1 0 Tf 100 556 Td (key) Tj ET")
    assert ("ok", "three plus four equals seven") in speeches(make_pdf(content, HF))


@pytest.mark.parametrize("parts", [
    ("1 \u00d7 1 = 1", ("3",)), ("1 \u00d7 1 \u00d7 1 \u00d7 1 = 1", ("3",)), ("0 \u00d7 0 = 0", ("3",)), ("1 = 1", ("3",)), ("1 \u00d7 1 \u00d7 1 = 1", ("2",)),
    ("x + 10", ("0",), " = 90"), ("x = 10", ("0",)), ("10", ("0",), " + x = 90"),
])
def test_a_footnote_after_1_or_0_and_ten_degrees(parts):
    assert raised(*parts) == []


@pytest.mark.parametrize("parts, says", [
    (("10", ("3",), " + 10", ("0",), " = 1001"), "ten cubed plus ten to the power of zero equals one thousand one"),
    (("7 \u00d7 10", ("0",), " = 7"), "seven multiplied by ten to the power of zero equals seven"),
    (("10", ("0",), " = 1"), "ten to the power of zero equals one"),
])
def test_ten_to_the_power_of_zero(parts, says):
    assert raised(*parts) == [says]


@pytest.mark.parametrize("unit", ["m.", "kg.", "cup.", "yard.", "mile.", "cup", "gallon."])
@pytest.mark.parametrize("tight", [True, False])
def test_the_second_half_of_a_sum_with_units(unit, tight):
    got = in_line(("5", "8"), f" {unit} -" + ("" if tight else " "), ("1", "8"), f" {unit}")
    assert [s for s in got if "minus" in s] == []


@pytest.mark.parametrize("text", ["twice the sum x + 5", "the product of 3 and the sum x + 5", "half the sum x + 5"])
def test_words_that_multiply_the_sum(text):
    assert page((text, 72, 640, 12)) == []


@pytest.mark.parametrize("text, says", [("Find the sum: 3 + 5", "three plus five"), ("Find the product: 3 \u00d7 5", "three multiplied by five"),
                                        ("Solve 3 + 5 = 8", "three plus five equals eight")])
def test_words_that_only_ask(text, says):
    assert page((text, 72, 640, 12)) == [says]


@pytest.mark.parametrize("letter", ["x", "m", "n", "k", "a"])
def test_a_letter_after_the_last_fraction_is_not_dropped(letter):
    for parts in ((("5", "8"), f" {letter} + ", ("1", "8"), f" {letter}"), ("3 + ", ("1", "8"), f" {letter}"), ("3 + ", ("1", "8"), f" {letter}. Find it.")):
        assert [s for s in in_line(*parts) if not s.endswith(letter)] == []


@pytest.mark.parametrize("text", ["2c. \u22123 + 8 = 5", "Double facts: \u22123 + 8 = 5", "Second half: \u22123 + 8 = 5"])
def test_labels_and_headings_are_no_units_and_no_words_that_multiply(text):
    assert page((text, 72, 640, 12)) == ["minus three plus eight equals five"]


def test_the_next_answer_to_pick_is_no_letter_of_the_fraction():
    assert in_line("3 \u00d7 ", ("1", "8"), "  c. 4 \u00d7 ", ("1", "8")) == ["three multiplied by one eighth", "four multiplied by one eighth"]


@pytest.mark.parametrize("parts, says", [(("10", ("0",), " \u00d7 7 = 7"), "ten to the power of zero multiplied by seven equals seven"),
                                         (("5 \u00f7 10", ("0",), " = 5"), "five divided by ten to the power of zero equals five")])
def test_ten_to_the_power_of_zero_beside_a_times_sign(parts, says):
    assert raised(*parts) == [says]
