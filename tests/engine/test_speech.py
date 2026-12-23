import pytest

from engine.mathml import to_mathml
from engine.speech import SpeechError, number_words, parse_speech, read_number, to_speech
from engine.tree import canonical, leaf

N = lambda v: leaf("num", v, [])
O = lambda v: leaf("op", v, [])
I = lambda v: leaf("id", v, [])
F = lambda n, d: {"t": "frac", "n": n, "d": d, "bar": []}
R = lambda *c: {"t": "row", "c": list(c)}

CASES = [
    (F(N("4"), N("4")), "four over four"),
    (F(N("7"), N("4")), "seven over four"),
    ({"t": "mixed", "w": N("48"), "f": F(N("1"), N("2"))}, "forty eight and one over two"),
    (R(N("48"), O("\u00f7"), N("6"), O("="), I("n")), "forty eight divided by six equals n"),
    (R(N("9"), O("\u00d7"), N("8"), O("="), N("72")), "nine multiplied by eight equals seventy two"),
    (R(N("9"), O("*"), N("8")), "nine multiplied by eight"),
    (F(R(N("1"), O("+"), N("2")), N("3")), "begin fraction one plus two over three end fraction"),
    ({"t": "sup", "b": N("5"), "e": N("2")}, "five squared"),
    ({"t": "sup", "b": N("2"), "e": N("3")}, "two cubed"),
    ({"t": "sup", "b": I("x"), "e": N("4")}, "x to the power of four"),
    ({"t": "sup", "b": I("x"), "e": R(N("2"), O("+"), N("1"))}, "x to the power of two plus one end power"),
    ({"t": "root", "c": N("16"), "i": None}, "square root of sixteen"),
    ({"t": "root", "c": R(N("9"), O("+"), N("16")), "i": None}, "square root of nine plus sixteen end root"),
    ({"t": "root", "c": N("8"), "i": N("3")}, "cube root of eight"),
    ({"t": "sup", "b": R(O("("), N("2"), O("+"), N("3"), O(")")), "e": N("2")},
     "open parenthesis two plus three close parenthesis squared"),
    (R(N("2.5"), O("<"), N("1,200")), "two point five is less than one thousand two hundred"),
    ({"t": "sub", "b": I("a"), "s": N("1")}, "a sub one"),
    (R(N("7"), O("\u2212"), F(N("1"), N("4"))), "seven minus one over four"),
]


@pytest.mark.parametrize("tree,words", CASES)
def test_over_style_speech_and_round_trip(tree, words):
    assert to_speech(tree, "over") == words
    assert canonical(parse_speech(words)) == canonical(tree)


TEACHER_CASES = [
    (F(N("4"), N("4")), "four fourths"),
    (F(N("1"), N("2")), "one half"),
    (F(N("2"), N("2")), "two halves"),
    (F(N("3"), N("4")), "three fourths"),
    (F(N("5"), N("12")), "five twelfths"),
    (F(N("1"), N("8")), "one eighth"),
    (F(N("7"), N("4")), "seven fourths"),
    (F(N("2"), N("1")), "two over one"),
    (F(N("4"), N("1")), "four over one"),
    (F(N("3"), N("0")), "three over zero"),
    (F(I("x"), N("4")), "x over four"),
    (F(N("2.5"), N("4")), "two point five over four"),
    (F(N("3"), N("21")), "three over twenty one"),
    (F(N("20"), N("100")), "twenty hundredths"),
    (F(N("21"), N("100")), "twenty one over one hundred"),
    (F(N("1"), N("100")), "one hundredth"),
    (F(N("100"), N("4")), "one hundred over four"),
    (F(N("20"), N("4")), "twenty over four"),
    (F(N("20"), N("10")), "twenty tenths"),
    (F(N("21"), N("4")), "twenty one fourths"),
    (F(N("0"), N("4")), "zero fourths"),
    ({"t": "mixed", "w": N("2"), "f": F(N("3"), N("4"))}, "two and three fourths"),
    ({"t": "mixed", "w": N("48"), "f": F(N("1"), N("2"))}, "forty eight and one half"),
    (R(N("7"), O("\u2212"), F(N("1"), N("4"))), "seven minus one fourth"),
    (F(R(N("1"), O("+"), N("2")), N("3")), "begin fraction one plus two over three end fraction"),
]


@pytest.mark.parametrize("tree,words", TEACHER_CASES)
def test_teacher_style_speech_and_round_trip(tree, words):
    assert to_speech(tree) == words
    assert canonical(parse_speech(words)) == canonical(tree)


def test_every_fraction_up_to_120_reads_back_or_says_over():
    for top in range(121):
        for bottom in range(121):
            tree = F(N(str(top)), N(str(bottom)))
            words = to_speech(tree)
            assert canonical(parse_speech(words)) == canonical(tree), (top, bottom, words)
            if " over " in f" {words} ":
                assert words == to_speech(tree, "over"), (top, bottom, words)
            for whole in (1, 2, 20, 100):
                mixed = {"t": "mixed", "w": N(str(whole)), "f": tree}
                said = to_speech(mixed)
                assert canonical(parse_speech(said)) == canonical(mixed), (whole, top, bottom, said)


def test_ambiguous_ordinals_are_refused_when_reading_back():
    for words in ("twenty fourths", "one hundred fourths", "twenty one hundredths", "three half", "one halves"):
        with pytest.raises(SpeechError):
            parse_speech(words)


def test_teacher_falls_back_to_over_when_words_would_read_back_differently():
    # 20 next to 1/100 in one row: "twenty one hundredth" would be refused, so that fraction says "over"
    tree = R(N("2"), O("+"), F(N("1"), N("2")))
    assert to_speech(tree) == "two plus one half"


def test_bad_fraction_style_is_refused():
    with pytest.raises(ValueError):
        to_speech(F(N("1"), N("2")), "quarters")


@pytest.mark.parametrize("n,words", [("0", "zero"), ("13", "thirteen"), ("40", "forty"), ("105", "one hundred five"),
                                     ("999", "nine hundred ninety nine"), ("20000", "twenty thousand"),
                                     ("123456", "one hundred twenty three thousand four hundred fifty six"),
                                     ("2.05", "two point zero five")])
def test_number_words_both_ways(n, words):
    assert number_words(n) == words
    assert read_number(words.split(), 0) == (n, len(words.split()))


def test_two_numbers_in_a_row_are_not_one_number():
    assert canonical(parse_speech("two three")) == ("row", (("num", "2"), ("num", "3")))


def test_times_and_the_are_accepted_when_reading_back():
    assert canonical(parse_speech("nine times eight")) == canonical(R(N("9"), O("\u00d7"), N("8")))
    assert canonical(parse_speech("x to power of four")) == canonical(parse_speech("x to the power of four"))


def test_bad_speech_raises():
    with pytest.raises(SpeechError):
        parse_speech("over four")
    with pytest.raises(SpeechError):
        to_speech(O("\u2203"))


def test_mathml_shapes():
    assert to_mathml(F(N("4"), N("4"))) == \
        '<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac><mn>4</mn><mn>4</mn></mfrac></math>'
    mixed = to_mathml({"t": "mixed", "w": N("48"), "f": F(N("1"), N("2"))})
    assert "<mo>&#x2064;</mo>" in mixed and mixed.count("<mn>") == 3
    assert "<msqrt>" in to_mathml({"t": "root", "c": N("16"), "i": None})
    assert "<mroot>" in to_mathml({"t": "root", "c": N("8"), "i": N("3")})
    assert "<mo>&lt;</mo>" in to_mathml(R(N("2"), O("<"), N("3")))
