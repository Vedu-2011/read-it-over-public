"""Job 040 step 7: pages a reviewer built to make the engine say something wrong with status ok. Each one must now be
read right, or come back cant_tell. A wrong ok reading is the worst bug there is."""
import engine
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

from .pdfmaker import make_pdf, simple_font
from .test_finder import FONTS

# Helvetica's real widths for codes 32-126: its word space is 0.278 em, under the 0.3 em limit for joining digits.
HELVETICA_WIDTHS = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278] + [556] * 10 + [
    278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556,
    278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334,
    260, 334, 584]


def helvetica(writer):
    ref = simple_font(writer)
    # Signs past "~" need a width too, or every page with one is refused for that reason alone.
    more = {0x96: 556, 0x97: 1000, 0xB0: 400, 0xB1: 584, 0xB2: 333, 0xB3: 333, 0xBA: 365, 0xD7: 584, 0xF7: 584}
    widths = HELVETICA_WIDTHS + [more.get(c, 556) for c in range(32 + len(HELVETICA_WIDTHS), 256)]
    ref.get_object()[NameObject("/Widths")] = ArrayObject([NumberObject(v) for v in widths])
    return ref


def symbol(writer):
    """The standard Symbol font with no /Encoding, as older Word and PostScript files write it."""
    return writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Symbol"), NameObject("/FirstChar"): NumberObject(32),
        NameObject("/LastChar"): NumberObject(255), NameObject("/Widths"): ArrayObject([NumberObject(550)] * 224)}))


HF = {"/F1": helvetica, "/S": symbol}


def text(s: str, x: float = 72, y: float = 600, size: float = 12, font: str = "/F1") -> str:
    return f"BT {font} {size} Tf {x} {y} Td ({s}) Tj ET\n"


def readings(content: str, fonts=None) -> list[tuple[str, str]]:
    pdf = make_pdf(content.encode("latin-1"), fonts or HF)
    return [(r["status"], r["speech"]) for r in engine.read(pdf, "t")]


def never_wrong_ok(content: str, wrong: list[str], fonts=None) -> list[tuple[str, str]]:
    got = readings(content, fonts)
    assert got, "the page should still be found"
    for status, speech in got:
        assert not (status == "ok" and speech in wrong), (status, speech)
    return got


# ---- 3: an ordinary word space is narrower than the join limit in Helvetica and Times
def test_a_word_space_between_two_numbers_never_joins_them_with_ok():
    never_wrong_ok(text("Find 5 + 2 3 and 4."), ["five plus twenty three"])
    never_wrong_ok(text("x + 2 = 3 4"), ["x plus two equals thirty four"])


def test_a_typed_mixed_number_is_not_read_as_one_number():
    never_wrong_ok(text("y = 2 3/4"), ["y equals twenty three divided by four"])
    never_wrong_ok(text("y = 2 3/4"), ["y equals two three divided by four"], FONTS)


def test_digits_set_close_together_still_read_as_one_number():
    assert readings(text("x + 12 = 345")) == [("ok", "x plus twelve equals three hundred forty five")]


# ---- 5: a table border drawn one cell at a time
def test_a_ratio_table_with_one_border_piece_per_cell_is_not_read_as_fractions():
    c = text("Cups", 60, 647) + text("Flour", 60, 629) + "56 642 54 0.5 re f\n"
    for k, (a, b) in enumerate([("2", "3"), ("4", "6"), ("6", "9")]):
        x = 110 + 30 * k
        c += text(a, x + 12, 647) + text(b, x + 12, 629) + f"{x} 642 30 0.5 re f\n"
    for status, _ in readings(c):
        assert status == "cant_tell"


# ---- 2: a column sum is not a fraction
def test_a_column_sum_is_not_read_as_a_fraction():
    c = text("47", 100, 640) + text("+", 84, 624) + text("15", 100, 624) + "98 619 16 0.8 re f\n" + text("62", 100, 606)
    never_wrong_ok(c, ["plus fifteen over sixty two", "plus fifteen sixty seconds"])
    c = text("8", 100, 640) + text("-", 88, 624) + text("5", 100, 624) + "98 619 10 0.8 re f\n" + text("3", 100, 606)
    never_wrong_ok(c, ["minus five thirds"])


def test_fractions_stacked_as_answer_choices_still_read():
    c = ""
    for k, (a, b) in enumerate([("2", "1"), ("2", "2"), ("4", "1")]):
        y = 640 - 36 * k
        c += text(a, 110, y + 8) + f"108 {y + 4} 10 0.6 re f\n" + text(b, 110, y - 6)
    assert [s for s, _ in readings(c, FONTS)] == ["ok", "ok", "ok"]


# ---- 4: a stacked mixed number with a wide gap
def test_a_whole_number_left_out_before_a_fraction_makes_it_cant_tell():
    c = text("2", 100) + text("3", 112, 607) + "110 604.5 10 0.6 re f\n" + text("4", 112, 594)
    never_wrong_ok(c, ["three fourths"], FONTS)


# ---- 6: the Symbol font's own encoding
def test_symbol_font_with_no_encoding_reads_pi_and_theta():
    got = readings(text("C = 2", 72) + text("p", 101, 600, 12, "/S") + text("r", 107.6))
    assert got and all("two p r" not in s for _, s in got)
    assert any("\u03c0" in s for _, s in got)
    got = readings(text("2", 72) + text("q", 80, 600, 12, "/S") + text(" = 90", 88))
    assert all("two q" not in s for _, s in got)


# ---- 7: text turned upside down or mirrored
def test_upside_down_or_mirrored_text_is_never_ok():
    for matrix in ("-1 0 0 -1 300 600", "-1 0 0 1 300 600"):
        for status, _ in readings(f"BT /F1 12 Tf {matrix} Tm (x + 15 = 21) Tj ET\n"):
            assert status == "cant_tell"


# ---- 1: ink nobody can see
PRE, POST = text("Solve 3x + 7 = 2"), text("for x.", 180)


def test_a_white_box_over_a_digit_makes_the_reading_cant_tell():
    never_wrong_ok(text("Solve 3x + 7 = 22 for x.") + "1 g 158 597 9 13 re f 0 g\n",
                   ["three x plus seven equals twenty two"])


def test_a_picture_over_a_digit_makes_the_reading_cant_tell():
    c = text("Solve 3x + 7 = 22 for x.") + "q 100 0 0 13 158 597 cm BI /W 1 /H 1 /CS /G /BPC 8 ID \xff EI Q\n"
    never_wrong_ok(c, ["three x plus seven equals twenty two"])


def test_text_outlined_in_white_is_not_read():
    c = PRE + "q 1 G BT 1 Tr /F1 12 Tf 168 600 Td (2) Tj ET Q\n" + POST
    never_wrong_ok(c, ["three x plus seven equals twenty two"])


def test_hollow_text_with_a_dark_outline_is_read():
    c = PRE + "q 1 g 0 G 0.6 w BT 2 Tr /F1 12 Tf 168 600 Td (5) Tj ET Q\n" + POST
    never_wrong_ok(c, ["three x plus seven equals two"])


def test_a_digit_clipped_away_is_not_read():
    c = PRE + "q 0 0 1 1 re W n " + text("2", 168) + "Q\n" + POST
    never_wrong_ok(c, ["three x plus seven equals twenty two"])


def test_a_clip_around_the_whole_page_changes_nothing():
    c = "q 0 0 612 792 re W n " + text("Solve 3x + 7 = 22 for x.") + "Q\n"
    assert readings(c) == [("ok", "three x plus seven equals twenty two")]


def test_a_digit_squashed_to_a_hairline_is_never_ok():
    c = PRE + "BT /F1 12 Tf 1 0 0 0.05 168 600 Tm (8) Tj ET\n" + POST
    never_wrong_ok(c, ["three x plus seven equals twenty eight"])


# ---- 8: the font's text map says one digit, its own glyph name says another
def test_a_text_map_that_disagrees_with_the_glyph_name_on_a_digit_is_never_ok():
    for lie in ({0x38: "3"}, {0x35: " "}):
        fonts = dict(HF, **{"/F3": lambda w, lie=lie: simple_font(w, width=500, to_unicode=lie)})
        code = next(iter(lie))
        c = text("Solve 3x + 7 = 2") + text(chr(code), 158.724, 600, 12, "/F3") + text("for x.", 170)
        never_wrong_ok(c, ["three x plus seven equals twenty three", "three x plus seven equals two"], fonts)


def test_a_text_map_that_agrees_with_the_glyph_name_still_reads():
    fonts = dict(HF, **{"/F3": lambda w: simple_font(w, width=500, to_unicode={0x38: "8"})})
    c = text("Solve 3x + 7 = 2") + text("8", 158.724, 600, 12, "/F3") + text("for x.", 170)
    assert ("ok", "three x plus seven equals twenty eight") in readings(c, fonts)


# ---- round 2 ---------------------------------------------------------------------------------------------------
W101 = sum(HELVETICA_WIDTHS[ord(c) - 32] for c in "101") * 12 / 1000


def test_a_raised_or_lowered_glyph_name_gives_no_plain_digit():
    from engine.glyphnames import glyph_unicode
    assert glyph_unicode("two.sups") is None and glyph_unicode("three.dnom") is None
    assert glyph_unicode("two") == "2" and glyph_unicode("two.alt") == "2"


def test_a_superscript_two_mapped_to_a_plain_2_is_never_ok():
    fonts = {"/F1": lambda w: simple_font(w, width=500, to_unicode={0xB2: "2"})}
    never_wrong_ok(text("x\xb2 = 9"), ["x two equals nine", "x2 equals nine", "x equals nine"], fonts)
    for status, speech in readings(text("x\xb2 = 9"), fonts):
        assert status != "ok", speech


def test_a_small_digit_after_a_number_is_not_joined_into_it():
    for drop in (0, 1, 1.5):
        c = f"BT /F1 12 Tf 72 600 Td (101) Tj /F1 7 Tf {W101:.3f} {-drop} Td (2) Tj /F1 12 Tf 4 {drop} Td ( = 5) Tj ET\n"
        never_wrong_ok(c, ["one thousand twelve equals five"])
    never_wrong_ok("BT /F1 12 Tf 72 600 Td (x = 4) Tj /F1 7 Tf 27 1.5 Td (2) Tj ET\n", ["x equals forty two"])


def test_a_number_base_written_low_does_not_split_the_number():
    for drop in (2, 2.5):
        c = f"BT /F1 12 Tf 72 600 Td (101) Tj /F1 7 Tf {W101:.3f} {-drop} Td (2) Tj /F1 12 Tf 4 {drop} Td ( = 5) Tj ET\n"
        never_wrong_ok(c, ["ten one sub two equals five"])


def test_a_power_kerned_into_its_base_is_never_dropped_with_ok():
    w = sum(HELVETICA_WIDTHS[ord(c) - 32] for c in "y = 3x") * 12 / 1000
    for dx in (-1.6, -2.0, -2.4):
        c = f"BT /F1 12 Tf 72 600 Td (y = 3x) Tj /F1 7 Tf {w + dx:.3f} 5 Td (2) Tj ET\n"
        never_wrong_ok(c, ["y equals three x"])


def test_a_drawn_minus_sign_is_never_left_out_with_ok():
    never_wrong_ok("70 603.5 6 1 re f\n" + text("5 + x = 2", 78), ["five plus x equals two"])
    never_wrong_ok("0.9 w 70 604 m 76 604 l S\n" + text("5 + x = 2", 78), ["five plus x equals two"])


def test_math_that_wraps_onto_the_next_line_is_never_ok_in_pieces():
    cases = {
        "seven equals twenty two": text("Solve 3x +", 72, 600) + text("7 = 22 for x.", 72, 586),
        "three equals twelve": text("so x = 4 \xd7", 72, 600) + text("3 = 12.", 72, 586),
        "twenty two plus y": text("Solve 3x + 7 =", 72, 600) + text("22 + y for x.", 72, 586),
        "minus two equals twenty": text("Solve 3x + 7", 72, 600) + text("- 2 = 20 for x.", 72, 586),
        "minus five equals seven": text("Ann had 12 apples and ate 5, so 12", 72, 600) + text("-5 = 7.", 72, 586),
    }
    for wrong, c in cases.items():
        never_wrong_ok(c, [wrong, "three x plus seven", "x equals four"])


def test_two_equations_stacked_as_a_system_still_read():
    c = text("x + 2y = 8", 72, 600) + text("-2x + y = -6", 72, 580)
    got = readings(c)
    assert ("ok", "x plus two y equals eight") in got, got
