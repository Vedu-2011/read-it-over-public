"""Marks typed for something other than math, laid out the way Google Docs and LaTeX store them (engine/lookalikes.py).
Each must not read as sure math; the same math typed the usual way must stay sure."""
from __future__ import annotations

import io

import pytest
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject

from engine import read
from tests.engine.pdfmaker import _stream, cmap, make_pdf
from tests.engine.test_adversary import HELVETICA_WIDTHS
from tests.engine.test_adversary_ink import speeches
from tests.engine.test_adversary_r6 import t
from tests.engine.test_tables import _cell_width, _fonts

EXTRA = {"\u00b7": 278, "\u00d7": 584, "\u2013": 556}
EN = "\u2013"
DOT = "\u00b7"


def _width(c: str) -> int:
    return HELVETICA_WIDTHS[ord(c) - 32] if 32 <= ord(c) < 127 else EXTRA.get(c, 556)


def gdocs(lines=(), runs=(), rects=(), size=11):
    """A Google Docs page: Arial as one Type0 font, one text command per run; rects are filled boxes (table borders)."""
    cids: dict[str, int] = {}

    def hexs(s):
        return "".join(f"{cids.setdefault(c, len(cids) + 3):04X}" for c in s)
    ops = ["1 0 0 -1 0 792 cm\n0 0 0 rg\n"]
    runs = [(s, 72, 150 + 40 * k, size) for k, s in enumerate(lines)] + list(runs)
    for s, x, y, sz in runs:
        ops.append(f"BT 0 Tr /Font7 {sz} Tf 1 0 0 -1 {x} {y} Tm 0 0 Td [<{hexs(s)}>] TJ ET\n")
    for x, y, w, h in rects:
        ops.append(f"{x} {y} {w} {h} re f\n")

    def font(writer):
        widths = ArrayObject()
        for c, cid in sorted(cids.items(), key=lambda kv: kv[1]):
            widths += [NumberObject(cid), ArrayObject([NumberObject(_width(c))])]
        desc = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType2"),
            NameObject("/BaseFont"): NameObject("/MUFUZY+Arial"), NameObject("/DW"): NumberObject(1000),
            NameObject("/W"): widths, NameObject("/CIDToGIDMap"): NameObject("/Identity"),
            NameObject("/CIDSystemInfo"): DictionaryObject({
                NameObject("/Registry"): NameObject("/Adobe"), NameObject("/Ordering"): NameObject("/Identity"),
                NameObject("/Supplement"): NumberObject(0)})})
        f = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"),
            NameObject("/BaseFont"): NameObject("/MUFUZY+Arial"), NameObject("/Encoding"): NameObject("/Identity-H"),
            NameObject("/DescendantFonts"): ArrayObject([writer._add_object(desc)])})
        f[NameObject("/ToUnicode")] = _stream(writer, cmap({cid: c for c, cid in cids.items()}, one_byte=False))
        return writer._add_object(f)
    return make_pdf("".join(ops).encode("latin-1"), {"/Font7": font})


def sure(pdf: bytes, page: int = 0) -> list[str]:
    return [r["speech"] for r in read(pdf, "doc", pages=[page]) if r["status"] == "ok"]


# --- LaTeX: math mode puts a thin space (3 mu) after every comma, so $(2,500)$ prints as "(2, 500)" ---
TEX_SIZE = 10.909
CMR = {**{str(d): 500 for d in range(10)}, "=": 778, "(": 389, ")": 389, ",": 278, "+": 778}
CMMI = {"a": 529}
TEX_FONTS = {"/R": CMR, "/I": CMMI}


def _tex_font(writer, widths):
    chars = sorted(widths)
    codes = {ch: i + 1 for i, ch in enumerate(chars)}
    w = ArrayObject()
    for ch in chars:
        w += [NumberObject(codes[ch]), ArrayObject([NumberObject(widths[ch])])]
    desc = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType0"),
                             NameObject("/BaseFont"): NameObject("/LMRoman"), NameObject("/DW"): NumberObject(500),
                             NameObject("/W"): w,
                             NameObject("/CIDSystemInfo"): DictionaryObject({
                                 NameObject("/Registry"): NameObject("/Adobe"), NameObject("/Ordering"): NameObject("/Identity"),
                                 NameObject("/Supplement"): NumberObject(0)})})
    s = DecodedStreamObject()
    s.set_data(cmap({c: ch for ch, c in codes.items()}, one_byte=False))
    f = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"),
                          NameObject("/BaseFont"): NameObject("/LMRoman"), NameObject("/Encoding"): NameObject("/Identity-H"),
                          NameObject("/DescendantFonts"): ArrayObject([writer._add_object(desc)]),
                          NameObject("/ToUnicode"): writer._add_object(s)})
    return writer._add_object(f), codes


def tex(items, y=600) -> bytes:
    """items: (font, text) runs, one text command each, or a number = extra space in mu."""
    writer = PdfWriter()
    pg = writer.add_blank_page(612, 792)
    fonts, codes = DictionaryObject(), {}
    for name, widths in TEX_FONTS.items():
        ref, codes[name] = _tex_font(writer, widths)
        fonts[NameObject(name)] = ref
    pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
    x, ops = 100.0, ["BT"]
    for it in items:
        if isinstance(it, (int, float)):
            x += it * TEX_SIZE / 18
            continue
        f, txt = it
        ops.append(f"{f} {TEX_SIZE} Tf 1 0 0 1 {x:.3f} {y} Tm [" + " ".join(f"<{codes[f][c]:04X}>" for c in txt) + "] TJ")
        x += sum(TEX_FONTS[f][c] for c in txt) * TEX_SIZE / 1000
    ops.append("ET")
    s = DecodedStreamObject()
    s.set_data("\n".join(ops).encode())
    pg[NameObject("/Contents")] = writer._add_object(s)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def pair(a, b, space=3):
    return [("/R", "("), ("/R", a), ("/R", ","), space, ("/R", b), ("/R", ")")]


def test_a_latex_point_is_never_a_sure_thousands_number():
    assert sure(tex([("/I", "a"), 5, ("/R", "="), 5] + pair("2", "500")), 1) == []
    assert sure(tex(pair("3", "400") + [4, ("/R", "+"), 4] + pair("1", "100")), 1) == []


def test_a_latex_point_that_cannot_be_a_number_and_a_tight_thousands_number_stay_sure():
    assert sure(tex(pair("2", "50") + [4, ("/R", "+"), 4] + pair("1", "10")), 1) != []
    assert sure(tex([("/I", "a"), 5, ("/R", "="), 5] + pair("3", "400", space=0)), 1) == \
        ["a equals open parenthesis three thousand four hundred close parenthesis"]


def test_a_tight_raised_dot_between_digits_is_not_sure_times():
    for s in ("0" + DOT + "5 \u00d7 8 = 4", "x = 2" + DOT + "5", "3" + DOT + "5 + 1" + DOT + "25 = 4" + DOT + "75"):
        assert sure(gdocs([s])) == [], s


def test_a_spaced_raised_dot_stays_sure_times():
    assert sure(gdocs(["3 " + DOT + " 5 = 15"])) == ["three multiplied by five equals fifteen"]


def test_a_tight_en_dash_between_numbers_is_not_sure_minus():
    for s in ("x = 3" + EN + "5", "y = 10" + EN + "12", "8" + EN + "3 = 5"):
        assert sure(gdocs([s])) == [], s


def test_a_spaced_en_dash_and_a_tight_hyphen_stay_sure_minus():
    assert sure(gdocs(["8 " + EN + " 3 = 5"])) == ["eight minus three equals five"]
    assert sure(gdocs(["8-3 = 5"])) == ["eight minus three equals five"]


def _footnote(before, mark, after, size=11, x=72, y=150):
    """Google Docs sets a footnote mark about 0.58 of the text size, raised about 0.35 em, right after its word."""
    def wide(s, sz):
        return sum(_width(c) for c in s) * sz / 1000
    runs = [(before, x, y, size)]
    x += wide(before, size) + 0.3
    runs.append((mark, x, y - size * 0.35, size * 0.58))
    x += wide(mark, size * 0.58) + 0.3
    return runs + [(after, x, y, size)]


def test_a_footnote_mark_on_a_number_is_not_a_sure_power():
    assert sure(gdocs(runs=_footnote("In 2019", "1", " the town grew."))) == []
    assert sure(gdocs(runs=_footnote("There were 365", "1", " days."))) == []
    assert sure(gdocs(runs=_footnote("By 2019", "2", " the town grew."))) == []


def test_real_powers_in_sentences_stay_sure():
    assert sure(gdocs(runs=_footnote("What is 5", "2", "?"))) == ["five squared"]
    assert sure(gdocs(runs=_footnote("The value of 3", "2", " is nine."))) == ["three squared"]
    assert sure(gdocs(runs=_footnote("Write 10", "1", " in standard form."))) == ["ten to the power of one"]


def test_a_times_dot_beside_a_decimal_stays_sure():
    assert sure(gdocs(["0.5" + DOT + "8 = 4"])) == ["zero point five multiplied by eight equals four"]


def _division(gap):
    """Long division in a table: 21 over the top border of the cell holding 84, divisor 4 in the cell to the left."""
    return gdocs(runs=[("21", 110, 130, 12), ("4", 106 - gap - 7, 146, 12), ("84", 110, 146, 12)],
                 rects=[(106, 134, 22, 0.75)])


def test_long_division_with_no_bracket_is_not_a_sure_fraction():
    for gap in (14, 22):
        assert sure(_division(gap)) == [], gap


def test_two_fractions_side_by_side_stay_sure():
    pdf = gdocs(runs=[("3", 80, 130, 12), ("4", 80, 146, 12), ("5", 130, 130, 12), ("8", 130, 146, 12)],
                rects=[(78, 134, 10, 0.75), (128, 134, 10, 0.75)])
    assert sorted(sure(pdf)) == ["five eighths", "three fourths"]


@pytest.mark.parametrize("words", ["Roll a number cube (1-6).", "Complete problems (1-12).", "Spin the spinner (1-8) twice."])
def test_a_range_in_brackets_is_not_sure(words):
    assert not sure(gdocs([words]), 0)


@pytest.mark.parametrize("words", ["8 ___ 2 = 4", "12 ___ 7 = 5", "9 ___ 3 = 27"])
def test_a_number_before_a_missing_sign_blank_is_not_dropped_for_sure(words):
    assert not sure(gdocs([words]), 0)


def test_a_blank_after_a_sure_problem_number_stays_sure():
    assert sure(gdocs(["1.   ___ + 4 = 7"]), 0)


def test_a_small_table_frame_filled_as_one_path_splits_cells():
    size, x, y = 12, 72, 640
    wa = _cell_width("2+3", size)
    xr = x + wa + 0.25
    right = xr + 25
    frame = (f"{x-3} {y-5} {right-x+3:.2f} 0.5 re {x-3} {y+13} {right-x+3:.2f} 0.5 re "
             f"{x-3} {y-5} 0.5 18.5 re {right:.2f} {y-5} 0.5 18.5 re {xr-0.25:.2f} {y-5} 0.5 18.5 re f\n")
    ops = frame + t("2+3", x, y, size) + t("45", round(x + wa + 0.5, 2), y, size)
    assert "two plus three hundred forty five" not in [s for st, s in speeches(make_pdf(ops.encode("latin-1"), _fonts()))
                                                       if st == "ok"]


@pytest.mark.parametrize("words,wrong", [
    ("A. 3 + 4 B. 5 + 3 C. 6 + 2", "three plus four b"),
    ("a. 3 + 4 b. 5 + 3", "three plus four b"),
    ("A 3 + 4 B 5 + 3", "three plus four b five plus three"),
    ("(A) 3 + 4 (B) 5 + 3", "three plus four open parenthesis b close parenthesis five plus three"),
])
def test_the_next_answer_choice_letter_is_never_sure_math(words, wrong):
    assert wrong not in sure(gdocs([words]), 0)


def test_the_last_answer_choice_and_a_spaced_product_stay_sure():
    assert "six plus two" in sure(gdocs(["A. 3 + 4 B. 5 + 3 C. 6 + 2"]), 0)
    assert sure(gdocs(["5 + 2x = 9"]), 0) == ["five plus two x equals nine"]


@pytest.mark.parametrize("words", ["Addition Practice (K-2)", "Grade: K-2", "K-12", "Task Card A-1", "(B-2)"])
def test_a_capital_letter_code_with_a_hyphen_is_not_sure(words):
    assert not sure(gdocs([words]), 0)


@pytest.mark.parametrize("words", ["4-1: Adding Fractions", "3-1 to 3-4 Review", "6-1 to 6-3 Quiz", "3-1, 3-2 Quiz"])
def test_lesson_numbers_are_not_sure_subtraction(words):
    assert not sure(gdocs([words]), 0)


def test_a_lowercase_letter_minus_a_number_stays_sure():
    assert sure(gdocs(["x-2 = 5"]), 0) == ["x minus two equals five"]


@pytest.mark.parametrize("words,wrong", [
    ("A. y = 2x B. y = x + 2", "y equals two x b"),
    ("(A) x + 2 (B) x - 2", "x plus two open parenthesis b close parenthesis x minus two"),
    ("(A) 1/2 (B) 3/4", "one divided by two open parenthesis b close parenthesis"),
    ("(A) 4n (B) n + 4", "four n open parenthesis b close parenthesis n plus four"),
    ("2. 7 \u00d7 8 = 56 (D)", "seven multiplied by eight equals fifty six open parenthesis d close parenthesis"),
    ("6 \u00d7 7 = 42 T F", "six multiplied by seven equals forty two t f"),
    ("6 \u00d7 7 = 42 (T/F)", "six multiplied by seven equals forty two open parenthesis t over f close parenthesis"),
    ("Q1. 3 + 4 = 7 Q2. 5 + 3 = 8", "three plus four equals seven q"),
    ("12 \u00f7 3 = 4 Q2.", "twelve divided by three equals four q"),
])
def test_a_label_letter_after_a_finished_term_is_never_sure(words, wrong):
    assert wrong not in sure(gdocs([words]), 0)


@pytest.mark.parametrize("words", ["f(x) = 2x + 1", "y = 2x + 3", "3(x + 2) = 12", "h = g (x) + 1", "y = e (b)",
                                   "y = 2 (x) + 4"])
def test_letters_in_real_algebra_stay_sure(words):
    assert sure(gdocs([words]), 0)


@pytest.mark.parametrize("words", ["The score is 3-2 in the ninth inning.", "The score was 14-7 at half time.",
                                   "For grades k-2"])
def test_scores_and_grade_bands_in_a_sentence_are_not_sure(words):
    assert not sure(gdocs([words]), 0)


def test_the_second_code_in_a_list_is_not_sure():
    assert "three minus two" not in sure(gdocs(["3-1, 3-2"]), 0)
