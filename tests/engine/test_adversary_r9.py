"""Round 9 of the reviewers (job 060): every page here once gave a wrong reading with status ok."""
import pytest

from .test_adversary_r6 import ok, t


@pytest.mark.parametrize("words", [
    "Pick five q + 84 now.", "The total is q + 84 all squared.", "The value is two (x + 3) now.",
    "The value x + 3 = 7 all doubled is big.",
])
def test_words_right_beside_the_math_that_change_it(words):
    assert ok(t(words)) == []
