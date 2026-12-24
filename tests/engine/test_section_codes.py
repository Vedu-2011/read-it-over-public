"""Job fh7 050 step 4: "2-A" on a line of its own is the name of a section (a real book reads that way), not a subtraction."""
import pytest

from .test_adversary_r6 import ok, said, t


@pytest.mark.parametrize("words", ["2-A", "3-F", "1-B", "1-A 2-B 3-C", "(2-A)", "2-A 3/4"])
def test_a_section_name_is_never_sure(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words", ["2 - A", "5-x", "2-A = 5"])
def test_a_subtraction_still_reads(words):
    assert len(ok(t(words))) == 1, said(t(words))
