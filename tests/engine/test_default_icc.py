"""Job fh4 080: a page that swaps DeviceCMYK (or Gray, RGB) for an ICC profile with the same number of parts.

Printed test papers often carry /DefaultCMYK as an ICCBased profile with /N 4. The colour numbers then still say how
dark the paint is, the same as for an ICCBased space a page names itself (already trusted by its /N), so "0 0 0 1 k"
is black ink. Any other Default (a tint function, a profile with the wrong number of parts) is still never trusted."""
import pytest
from pypdf.generic import ArrayObject, NameObject, NumberObject

from .pdfmaker import _stream
from .test_adversary_ink import POST, PRE, WRONG, speeches
from .test_adversary_r3 import never_ok
from .test_adversary_r5 import TWO, _white_separation, _with_colour_spaces


def _icc(n: int):
    return lambda w: ArrayObject([NameObject("/ICCBased"), _stream(w, b"profile", {"/N": NumberObject(n)})])


def _icc_with(n: int, alternate):
    return lambda w: ArrayObject([NameObject("/ICCBased"), _stream(w, b"junk", {"/N": NumberObject(n), "/Alternate": alternate(w)})])


def _default(name: str, space):
    return lambda w: {NameObject(name): space(w)}


def test_black_ink_under_a_default_cmyk_profile_is_read():
    content = PRE + POST + "0 0 0 1 k " + TWO
    assert ("ok", WRONG) in speeches(_with_colour_spaces(content, _default("/DefaultCMYK", _icc(4))))


def test_black_ink_under_a_default_gray_or_rgb_profile_is_read():
    assert ("ok", WRONG) in speeches(_with_colour_spaces(PRE + POST + "0 g " + TWO, _default("/DefaultGray", _icc(1))))
    assert ("ok", WRONG) in speeches(_with_colour_spaces(PRE + POST + "0 0 0 rg " + TWO, _default("/DefaultRGB", _icc(3))))


def test_white_ink_under_a_default_cmyk_profile_is_still_never_ok():
    never_ok(_with_colour_spaces(PRE + POST + "0 0 0 0 k " + TWO, _default("/DefaultCMYK", _icc(4))), WRONG)


def test_a_default_profile_with_the_wrong_number_of_parts_is_never_ok():
    never_ok(_with_colour_spaces(PRE + POST + "0 0 0 1 k " + TWO, _default("/DefaultCMYK", _icc(3))), WRONG)
    never_ok(_with_colour_spaces(PRE + POST + "0 g " + TWO, _default("/DefaultGray", _icc(4))), WRONG)


def test_a_default_cmyk_tint_function_is_never_ok():
    never_ok(_with_colour_spaces(PRE + POST + "0 0 0 1 k " + TWO, _default("/DefaultCMYK", _white_separation)), WRONG)


@pytest.mark.parametrize("alternate, sure", [(lambda w: NameObject("/DeviceGray"), True), (_white_separation, False)])
def test_the_space_a_viewer_falls_back_on_must_be_the_plain_one_too(alternate, sure):
    pdf = _with_colour_spaces(PRE + POST + "0 g " + TWO, _default("/DefaultGray", _icc_with(1, alternate)))
    assert (("ok", WRONG) in speeches(pdf)) is sure
