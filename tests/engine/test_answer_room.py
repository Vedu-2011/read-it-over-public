"""Job fh4 080 step 2: "8 + 11 =" with blank paper after it is a whole problem that asks for the answer there.

The "=" belongs to the reading ("eight plus eleven equals") only when the room after it is empty: nothing printed or
drawn there, no answer printed further along the row, and no next line that may be the rest of the math."""
import pytest

from .test_adversary_r6 import bar, line, ok, said, t


@pytest.mark.parametrize("content,speech", [
    (t("1.   8 + 11 ="), ["eight plus eleven equals"]),
    (t("x + 2 ="), ["x plus two equals"]),
    (t("Find 8 + 11 =", y=660) + t("Next, add the tens.", y=600), ["eight plus eleven equals"]),
    (t("8 + 11 =") + t("6 - 2 =", x=330), ["eight plus eleven equals", "six minus two equals"]),
    (t("1.   6 - 15 =", y=660) + t("2.   7 + 3 = 10", y=630), ["six minus fifteen equals", "seven plus three equals ten"]),
    (t("6 - 15 =", y=660) + t("-6 - 15 =", y=630), ["six minus fifteen equals", "minus six minus fifteen equals"]),
    (t("f)   6 - 15 =", y=660) + t("2)   Complete the table below:", y=630), ["six minus fifteen equals"]),
])
def test_an_equals_with_room_to_write_is_read(content, speech):
    assert ok(content) == speech


def test_an_answer_in_the_next_cell_of_a_table_is_another_cell():
    wall = "300 630 0.6 24 re f\n"                     # the upright wall between two cells of a table
    assert ok(wall + t("a)   6 - 15 =") + t("a)   -9", x=330))[:1] == ["six minus fifteen equals"]
    assert not any(s.endswith("equals") for s in ok(t("a)   6 - 15 =") + t("a)   -9", x=330)))


def test_table_rows_drawn_above_and_below_do_not_fill_the_room():
    rows = bar(60, 651, 300) + bar(60, 631, 300)      # the row lines of a table, about 1 em above and below
    assert ok(rows + t("8 + 11 =", y=640)) == ["eight plus eleven equals"]


@pytest.mark.parametrize("content", [
    t("8 + 11 =      19"),                             # the answer is printed close by
    t("8 + 11 =                    19"),               # ... or far along the row, as in an answer key
    t("8 + 11 =                    Answer:"),          # something else is printed along the row
    t("3 + 4 = 7 ="),                                  # an "=" already stands between equal sides
    t("x + 2 =", y=660) + t("5", y=630),               # the next line may be the rest of the math
    t("a + b =", y=660) + t("c + d = 4", y=630),       # ... even when it has an "=" of its own
    t("x + 2 =", y=660) + t("= 5", y=630),             # ... or starts with one
    t("Check it in the equation 2(a + 1) + 5 =", y=660) + t("13, and we find that", y=645),   # a sentence goes on below
    t("8 + 11 =") + bar(140, 638, 30),                 # a line drawn in the room
    t("8 + 11 =") + "120 636 0.6 14 re f\n",           # an upright line, such as a box side, in the room
])
def test_an_equals_without_clear_room_is_never_sure_with_its_equals(content):
    assert not any(s.endswith("equals") for s in ok(content))


def test_the_rest_of_the_math_on_the_next_line_is_still_doubted():
    readings = said(t("x + 2 =", y=660) + t("5", y=630))
    assert readings and all(status != "ok" for status, _ in readings)


# Step 2c: a staircase of lines that each end in "=" and a drawn answer line ("F0 + F1 = ____") is one problem a line.
def test_a_staircase_of_answer_lines_is_one_problem_a_line():
    content = line("a + b =", ("blank", 40), y=660) + line("a + b + c =", ("blank", 40), y=630)
    assert ok(content) == ["a plus b equals blank", "a plus b plus c equals blank"]


@pytest.mark.parametrize("content", [
    line("a + b =", ("blank", 40), y=660) + t("c + d", y=630),          # the next line has no room of its own
    line("a + b =", ("blank", 40), y=660) + line("= c", ("blank", 40), y=630),   # ... or starts with "="
    line("a + b", y=660) + line("+ c =", ("blank", 40), y=630),         # the first line has no "=" at all
])
def test_a_line_that_may_go_on_is_still_doubted(content):
    readings = said(content)
    assert readings and all(status != "ok" for status, _ in readings)
