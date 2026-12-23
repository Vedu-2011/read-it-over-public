"""Round 8 of the reviewer who tries to make the reader say something wrong and call it sure."""
import pytest
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

from .pdfmaker import _stream, cmap, make_pdf
from .test_adversary_ink import speeches
from .test_adversary_r6 import bar, line, ok, t
from .test_adversary_r7 import GLYPH, PLAIN, SAYS, page, truetype, tt
from .test_fontfile import compact, font

M = "\xd7"


@pytest.mark.parametrize("words", [
    # the first choice's letter is not the answer
    "3 + 4 x 2 =   A. 14   B. 11   C. 10", f"6 {M} 7 =  A. 42  B. 48  C. 36", "2x + 3x =   F. 5x   G. 6x", "-4 + 9 =  a. -5  b. 5  c. 13",
    # inches
    "1 ft = 12 in", "x = 12 in.", "A = 12 in\xb2", f"5 {M} 3 in",
    # a letter that belongs to the math
    "a -5 = 12", "a (b + c) = ab + ac", "a (x + 2)", "a b = 12", "a 3 = 15",
    # ratios
    "a:b = c:d", "x:y = 2:3", "x:3 = 4:6", "P:Q:R = 1:2:3", "The ratio x:y = 2:3 is given.",
    # a word minus a number
    "Total \x96 20 = 80", "Sam \x96 4 = 9", "cost -5 = 12", "Score -5 = 12",
    # words after that change it
    "x = 4 or less", "x = 5 or more", "x = 5 and a half", "n = 10 at least", "n = 10 at most", "x > 3 and < 8", "x > 3 but less than 8",
    "x > 3 or equal to 3", "y = 2x add 3", "y = x take away 3", "y = x to the third", "x = 6 (mod 4)",
    # words before that change it
    "Find half of 6 + 8.", "Double 3 + 4.", "2 more than 3 + 1", "Find the reciprocal of 3 + 5.",
    # the name of what is worked out
    "GCF(12, 18) = 6", "LCM(4, 6) = 12", "HCF(12, 18) = 6",
    # units with a capital letter
    "P = 2(5) + 2(3) = 16 Feet", "A = 20 Square Feet", "P = 16 Meters", "t = 3 Hours",
    # a number with a comma before a unit, a letter O between numbers
    "1,000 g = 1 kg", "5 O 3 = 8",
])
def test_what_stands_beside_the_math_is_not_dropped(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("words,speech", [
    ("100 cm = 1 m", "one hundred centimeters equals one m"), ("0.5 km = 500 m", "zero point five kilometers equals five hundred m"),
    ("a - b = 3", "a minus b equals three"), ("a \x96 b = 3", "a minus b equals three"), ("a - (b - c) = 5", "a minus open parenthesis b minus c close parenthesis equals five"),
    ("B   x > 2", "x is greater than two"), ("3 + 4 = 7 (True)", "three plus four equals seven"), ("Solve 3x + 7 = 22 in the box.", "three x plus seven equals twenty two"),
])
def test_what_is_whole_is_still_read(words, speech):
    assert speech in ok(t(words))


def test_a_typed_root_covers_the_whole_bracket():
    def root(words):
        return ok("BT /S 12 Tf 72 640 Td (\\326) Tj ET\n" + t(words, 79, 640))
    inside = "square root of open parenthesis nine plus sixteen close parenthesis end root"
    assert root("(9 + 16) = 5") == [inside + " equals five"]
    assert root("(9 + 16)/2") == [inside + " divided by two"]


@pytest.mark.parametrize("sign", ["+", "-"])
def test_fractions_added_in_a_column_are_one_sum(sign):
    column = line(("frac", "5", "6"), x=88, y=640) + t(sign, 74, 610) + line(("frac", "1", "3"), x=88, y=610) + bar(68, 594, 34)
    assert ok(column) == []


def by_number(draws: str, says: str, moved: dict[str, str] | None = None):
    """A font of the kind Word and Chrome write: codes are drawing numbers, checked only by the file inside."""
    data = truetype({(3, 1): GLYPH}, {g: PLAIN[c] for c, g in GLYPH.items()})

    def build(w):
        d = DictionaryObject({NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/Flags"): NumberObject(32),
                              NameObject("/FontFile2"): _stream(w, data)})
        to = NameObject("/Identity")
        if moved:
            table = list(range(64))
            for code, drawn in moved.items():
                table[GLYPH[ord(code)]] = GLYPH[ord(drawn)]
            to = _stream(w, b"".join(g.to_bytes(2, "big") for g in table))
        inner = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType2"),
                                  NameObject("/BaseFont"): NameObject("/ABCDEF+Made"), NameObject("/DW"): NumberObject(500),
                                  NameObject("/FontDescriptor"): w._add_object(d), NameObject("/CIDToGIDMap"): to})
        codes = {GLYPH[ord(c)]: s for c, s in zip(draws, says)}
        f = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"),
                              NameObject("/BaseFont"): NameObject("/ABCDEF+Made"), NameObject("/Encoding"): NameObject("/Identity-H"),
                              NameObject("/DescendantFonts"): ArrayObject([w._add_object(inner)]),
                              NameObject("/ToUnicode"): _stream(w, cmap(codes, one_byte=False))})
        return w._add_object(f)
    codes = "".join("%04X" % GLYPH[ord(c)] for c in draws)
    content = f"BT /F1 14 Tf 72 640 Td <{codes}> Tj ET".encode()
    return [s for status, s in speeches(make_pdf(content, {"/F1": build})) if status == "ok"]


def test_a_font_with_numbered_drawings_is_checked_against_its_file():
    assert by_number("1 + 2 = 3", "1 + 2 = 3") == ["one plus two equals three"]
    assert by_number("1 + 7 = 3", "1 + 2 = 3") == []                       # the text map lies about the 7
    assert by_number("1 + 2 = 3", "1 + 2 = 3", {"2": "7"}) == []           # the code of 2 is sent to the drawing of 7


def test_a_code_the_text_map_leaves_out_is_checked_too():
    lying = {**GLYPH, ord("2"): GLYPH[ord("7")]}
    data = truetype({(3, 1): lying}, {g: PLAIN[c] for c, g in GLYPH.items()})
    part = {c: s for c, s in SAYS.items() if c != ord("2")}
    assert page("1 + 2 = 3", tt(data, to_unicode=part)) == []
    assert page("1 + 2 = 3", tt(truetype({(1, 0): lying}, {g: PLAIN[c] for c, g in GLYPH.items()}), 4, None, SAYS)) == []


def test_a_compact_font_kept_in_an_opentype_file_is_checked():
    inner = compact({**PLAIN, ord("2"): "seven"})
    whole = b"OTTO\0\1" + bytes(6) + b"CFF " + bytes(4) + (28).to_bytes(4, "big") + len(inner).to_bytes(4, "big") + inner
    assert page("1 + 2 = 3", font(whole, to_unicode=SAYS)) == []


def test_one_line_of_a_tall_brace_is_not_the_whole_answer():
    brace = "".join(f"BT /S 12 Tf 96 {y} Td (\\{c}) Tj ET\n" for c, y in (("354", 652), ("355", 640), ("356", 628)))
    lines = t("f(x) =", 60, 640) + t("x + 1", 106, 650) + t("2x = 4", 106, 630)
    assert "two x equals four" in ok(lines)
    assert "two x equals four" not in ok(lines + brace)


def test_two_fractions_with_and_between_them_are_two_answers():
    # The demo file lost four answers ("A  2/4 and 6/8") to the rule for "5 and 1/2", and no check saw it.
    assert ok(line("A   ", ("frac", "2", "4"), " and ", ("frac", "6", "8"))) == ["two fourths", "six eighths"]
    assert "one half" not in ok(line("5 and ", ("frac", "1", "2")))


def test_same_choice_in_the_browser_and_on_a_desktop():
    """A tie between two writing levels goes to the first letter, never to the order inside a set: that order is different in
    the browser's 32-bit Python, and one algebra book was read differently there."""
    import re
    from pathlib import Path

    from engine.beside import _usual
    assert _usual([5.0, 3.0]) == 5.0 and _usual([3.0, 5.0]) == 3.0 and _usual([3.0, 5.0, 5.0]) == 5.0
    for f in Path(__file__).parents[2].joinpath("engine").glob("*.py"):
        assert not re.search(r"(max|min)\(set\([^()]*\), *key=|next\(iter\(set\(", f.read_text()), f.name


def _root_over_fraction(before, top, bottom, after="", y=640):
    from .test_adversary_r6 import width
    x = 72 + width(before)
    w = max(width(top), width(bottom)) + 4
    left = x + 0.549 * 12
    out = t(before, 72, y) + f"BT /S 12 Tf {x} {y} Td (\\326) Tj ET\n" + bar(left, y + 17, w) + bar(left + 1, y + 3.3, w - 2)
    out += t(top, left + (w - width(top)) / 2, y + 6) + t(bottom, left + (w - width(bottom)) / 2, y - 7.5)
    return out + (t(after, left + w + 1, y) if after else "")


@pytest.mark.parametrize("y", [640, 500.7, 322.9, 99.01])
@pytest.mark.parametrize("top,bottom", [("1", "4"), ("9", "16"), ("16", "9")])
def test_words_beside_a_root_over_a_fraction_are_seen(top, bottom, y):
    """The line's level is the text's, not the top number's: "negative" stood lower than the 1 of 1/4 and was missed."""
    for before in ("negative ", "opposite ", "minus ", "sqrt "):
        assert ok(_root_over_fraction(before, top, bottom, y=y)) == []
    assert ok(_root_over_fraction("", top, bottom, " squared", y=y)) == []
    assert len(ok(_root_over_fraction("", top, bottom, y=y))) == 1


@pytest.mark.parametrize("whole,top,bottom", [("1", "1", "2"), ("2", "1", "12"), ("2", "13", "24"), ("12", "1", "2")])
def test_words_beside_a_mixed_number_are_seen(whole, top, bottom):
    for before in ("negative ", "opposite ", "sqrt "):
        assert ok(line(before + whole, ("frac", top, bottom))) == []
    assert len(ok(line(whole, ("frac", top, bottom)))) == 1
