"""Job 040 step 7, reviewer round 5: clips that cut most of a letter away, Type3 glyphs that paint nothing,
colour spaces a viewer swaps or bends, dashed outline text, notes with no drawing of their own and string escapes
pypdf reads another way. Each page here was built by a reviewer whose only job was to get a wrong reading with ok.
"""
from pypdf.generic import ArrayObject, DictionaryObject, FloatObject, NameObject, NumberObject

from engine import ink

from .pdfmaker import _stream
from .test_adversary import HF
from .test_adversary_ink import D, POST, PRE, WRONG, edit, page, speeches
from .test_adversary_r3 import never_ok, type3

TWO = f"BT /F1 12 Tf {D} 600 Td (2) Tj ET\n"
PLUS_2 = "three x plus seven equals two"
SECOND_TWO = (158.724, 597.0, 165.396, 609.0)      # the box of the second 2 in "= 22"


def _nums(*values):
    return ArrayObject([FloatObject(v) for v in values])


def test_the_plain_page_still_reads_ok():
    assert ("ok", WRONG) in speeches(page(PRE + TWO + POST))


# --- clips --------------------------------------------------------------------------------------------------------

def test_a_text_clip_of_spaces_is_never_ok():
    # spaces paint no area, so a clip made of them hides the second 2 completely
    clip = f"q BT /F1 40 Tf 7 Tr {D - 2} 590 Td (  ) Tj ET "
    never_ok(page(PRE + POST + clip + f"BT /F1 12 Tf 0 Tr {D} 600 Td (2) Tj ET Q\n"), WRONG)


def test_a_text_clip_of_one_period_is_never_ok():
    clip = f"q BT /F1 100 Tf 7 Tr {D - 8} 570 Td (.) Tj ET "
    never_ok(page(PRE + POST + clip + f"BT /F1 12 Tf 0 Tr {D} 600 Td (2) Tj ET Q\n"), WRONG)


def test_tiny_clip_boxes_on_the_test_points_are_never_ok():
    # one 0.1 pt box on each point the old test looked at: every point passes, but almost none of the 2 shows
    s = 0.05
    rects = " ".join(f"{x - s} {y - s} {2 * s} {2 * s} re" for x, y in ink.core_points(SECOND_TWO))
    never_ok(page(PRE + POST + f"q {rects} W n {TWO}Q\n"), WRONG)


def test_a_curved_clip_that_misses_the_letter_is_never_ok():
    # the curve's control points make a big box around the 2, but the curve itself passes below it
    a = (D - 62, 558)
    path = f"{a[0]} {a[1]} m {a[0] + 130} {a[1]} {a[0]} {a[1] + 130} {a[0]} {a[1]} c h"
    never_ok(page(PRE + POST + f"q {path} W n {TWO}Q\n"), WRONG)


def test_a_clip_that_cuts_the_top_off_the_line_is_never_ok():
    # with the top cut away a 7 has no bar and reads as a 1, and a 2 loses its curve
    clip = "q 0 0 612 605 re W n "
    never_ok(page(clip + PRE + "Q\n" + TWO + POST), WRONG, "three x plus seven equals twenty two")


def test_a_wide_clip_around_the_whole_line_still_reads():
    assert ("ok", WRONG) in speeches(page(f"q 40 560 400 80 re W n {PRE}{TWO}{POST}Q\n"))


# --- Type3 glyphs that paint nothing --------------------------------------------------------------------------------

def _type3_two(proc):
    fonts = dict(HF, **{"/T3": lambda w: type3(w, {50: ("two", proc, 556)})})
    return page(PRE + POST + f"BT /T3 12 Tf {D} 600 Td (2) Tj ET\n", fonts)


BOX = "40 0 476 700 re"


def test_a_type3_two_that_paints_nothing_is_never_ok():
    for proc in (b"556 0 d0", f"556 0 d0 {BOX} n".encode()):
        never_ok(_type3_two(proc), WRONG)


def test_a_type3_two_painted_white_is_never_ok():
    for proc in (f"556 0 d0 1 g {BOX} f".encode(), f"556 0 d0 1 1 1 rg {BOX} f".encode()):
        never_ok(_type3_two(proc), WRONG)


def test_a_type3_two_clipped_away_is_never_ok():
    for proc in (f"556 0 d0 0 0 0 0 re W n {BOX} f".encode(), f"556 0 d0 5000 5000 1 1 re W n {BOX} f".encode()):
        never_ok(_type3_two(proc), WRONG)


# --- colour spaces ----------------------------------------------------------------------------------------------

def _with_colour_spaces(content, spaces):
    def add(w, p):
        p["/Resources"][NameObject("/ColorSpace")] = DictionaryObject(spaces(w))
    return edit(page(content), add)


def _white_separation(_w):
    fn = DictionaryObject({NameObject("/FunctionType"): NumberObject(2), NameObject("/Domain"): _nums(0, 1),
                           NameObject("/C0"): _nums(1, 1, 1), NameObject("/C1"): _nums(1, 1, 1),
                           NameObject("/N"): FloatObject(1)})
    return ArrayObject([NameObject("/Separation"), NameObject("/Spot"), NameObject("/DeviceRGB"), fn])


def test_a_default_gray_that_turns_black_white_is_never_ok():
    spaces = lambda w: {NameObject("/DefaultGray"): _white_separation(w)}     # noqa: E731
    never_ok(_with_colour_spaces(PRE + POST + "/DeviceGray cs 0 sc " + TWO, spaces), WRONG)
    never_ok(_with_colour_spaces(PRE + POST + "0 g " + TWO, spaces), WRONG)


def test_a_default_rgb_is_never_ok():
    spaces = lambda w: {NameObject("/DefaultRGB"): _white_separation(w)}      # noqa: E731
    never_ok(_with_colour_spaces(PRE + POST + "0 0 0 rg " + TWO, spaces), WRONG)


def test_a_calrgb_with_a_tiny_gamma_is_never_ok():
    # gamma 0.001 makes 0.1 grey come out white
    cal = lambda g: lambda _w: {NameObject("/CR"): ArrayObject([NameObject("/CalRGB"), DictionaryObject({  # noqa: E731
        NameObject("/WhitePoint"): _nums(0.9505, 1, 1.089), NameObject("/Gamma"): _nums(g, g, g)})])}
    never_ok(_with_colour_spaces(PRE + POST + "/CR cs 0.1 0.1 0.1 sc " + TWO, cal(0.001)), WRONG)
    assert ("ok", WRONG) in speeches(_with_colour_spaces(PRE + POST + "/CR cs 0.1 0.1 0.1 sc " + TWO, cal(1.8)))


# --- dashed outline text ------------------------------------------------------------------------------------------

def test_dashed_outline_text_is_never_ok():
    # a dash of 1 then a gap of 1000 draws one dot of the 2's outline
    never_ok(page(PRE + POST + f"q [1 1000] 2 d 0 J 1 w BT 1 Tr /F1 12 Tf {D} 600 Td (2) Tj ET Q\n"), WRONG)


def test_solid_outline_text_still_reads():
    assert ("ok", WRONG) in speeches(page(PRE + POST + f"q [] 0 d BT 2 Tr /F1 12 Tf {D} 600 Td (2) Tj ET Q\n"))


# --- notes with no drawing of their own --------------------------------------------------------------------------

def _note(extra, rect):
    def add(w, p):
        a = DictionaryObject({NameObject("/Type"): NameObject("/Annot"), NameObject("/F"): NumberObject(4),
                              NameObject("/Rect"): _nums(*rect)})
        for key, value in extra.items():
            a[NameObject(key)] = value
        p[NameObject("/Annots")] = ArrayObject([w._add_object(a)])
    return edit(page(PRE + TWO + POST), add)


OVER_TWO = (D - 0.5, 595, D + 8, 611)


def test_a_white_square_or_circle_note_without_a_drawing_is_never_ok():
    white = _nums(1, 1, 1)
    for kind in ("/Square", "/Circle"):
        never_ok(_note({"/Subtype": NameObject(kind), "/IC": white, "/C": white}, OVER_TWO), WRONG)


def test_an_ink_note_without_a_drawing_is_never_ok():
    pen = DictionaryObject({NameObject("/W"): NumberObject(14)})
    never_ok(_note({"/Subtype": NameObject("/Ink"), "/C": _nums(1, 1, 1), "/BS": pen,
                    "/InkList": ArrayObject([_nums(D, 603, D + 7, 603)])}, OVER_TWO), WRONG)
    # a thin black stroke through the = sign turns it into "not equal"
    thin = DictionaryObject({NameObject("/W"): NumberObject(1)})
    never_ok(_note({"/Subtype": NameObject("/Ink"), "/C": _nums(0, 0, 0), "/BS": thin,
                    "/InkList": ArrayObject([_nums(143.2, 598, 147.6, 608.5)])}, (141, 596, 150, 610)), WRONG)


def test_a_link_far_from_the_math_still_reads():
    assert ("ok", WRONG) in speeches(_note({"/Subtype": NameObject("/Link")}, (300, 100, 400, 120)))


# --- string escapes ---------------------------------------------------------------------------------------------

def test_an_octal_escape_above_377_is_never_ok():
    # a viewer keeps the low 8 bits (\465 shows "5"); pypdf keeps the four characters
    for escape in (r"\465", r"\462"):
        got = never_ok(page(PRE + POST + f"BT /F1 12 Tf {D} 600 Td ({escape}) Tj ET\n"), PLUS_2, WRONG)
        assert got, "the page should still be found"


def test_a_backslash_before_a_digit_that_is_not_an_escape_is_never_ok():
    # a viewer drops the backslash in "\8" and shows 8
    never_ok(page(PRE + POST + f"BT /F1 12 Tf {D} 600 Td (\\8) Tj ET\n"), PLUS_2)


def test_a_normal_octal_escape_still_reads():
    assert ("ok", WRONG) in speeches(page(PRE + POST + f"BT /F1 12 Tf {D} 600 Td (\\062) Tj ET\n"))
