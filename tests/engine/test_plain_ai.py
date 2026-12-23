"""The scorer that compares this app with plain Claude must not count a difference in wording as a miss."""
from engine.dev.plain_ai import match


def test_end_power_before_a_closing_bracket_is_only_wording():
    mine = "open parenthesis two to the power of minus four end power close parenthesis to the power of minus one"
    theirs = "open parenthesis two to the power of minus four close parenthesis to the power of minus one"
    assert match([mine], [theirs]) == [True]


def test_end_power_that_changes_the_math_still_counts():
    assert match(["two to the power of x plus one end power plus three"], ["two to the power of x plus one plus three"]) == [False]
