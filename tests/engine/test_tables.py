"""Job 050 (fh4) step 2: the cells of a table read as one sum. A row "-4  -2  0" whose cells sit a little apart was read
"minus four minus twenty" with status ok: the 2 and the 0 were two cells, not twenty. Each cell of a table, a number
line, a row of answer choices or a grid of problems is put down by its own text command, so digits of one number that
were placed apart, or that have a drawn table rule between them, now give "can't tell". Numbers typed in one go, kerned
LaTeX exponents and the thin space LaTeX puts after a comma stay sure.
"""
import pytest

from .pdfmaker import make_pdf, type0_font
from .test_adversary import HF
from .test_adversary_ink import speeches
from .test_adversary_r6 import t, width

SIGNS = {"\u2212": 65, "\u00d7": 66, "\u00f7": 67}
SIGN_WIDTH = 0.6


def _fonts():
    return dict(HF, **{"/Z": lambda w: type0_font(w, {c: ch for ch, c in SIGNS.items()}, 600)})


def _mark(ch: str, x: float, y: float, size: float) -> tuple[str, float]:
    """One mark by its own text command, like a cell writer does. Returns the drawing and its width."""
    if ch in SIGNS:
        return f"BT /Z {size} Tf {x:.2f} {y} Td <{SIGNS[ch]:04x}> Tj ET\n", SIGN_WIDTH * size
    return (t(ch, round(x, 2), y, size) if ch != " " else ""), width(ch, size)


def _cell_width(cell: str, size: float) -> float:
    return sum(SIGN_WIDTH * size if ch in SIGNS else width(ch, size) for ch in cell)


def cells(texts, gap: float, x: float = 72, y: float = 640, size: float = 12, extra: str = "") -> bytes:
    """A row of cells, each mark placed by its own command, `gap` points between cells."""
    out = extra
    for cell in texts:
        for ch in cell:
            drawn, w = _mark(ch, x, y, size)
            out += drawn
            x += w
        x += gap
    return make_pdf(out.encode("latin-1"), _fonts())


def no_ok(got, *wrong: str):
    assert got, "the page should still be found"
    for status, speech in got:
        assert not (status == "ok" and any(w in speech for w in wrong)), got


# --- rows without rules: cells a point or two apart -------------------------------------------------------------

@pytest.mark.parametrize("gap", [1, 1.5, 2.5])
def test_row_of_cells_is_not_one_big_number(gap):
    no_ok(speeches(cells(["\u22124", "\u22122", "0"], gap)), "twenty")


def test_cells_of_a_sum_table_do_not_make_forty_five():
    no_ok(speeches(cells(["3", "+", "4", "5"], 1.5)), "forty five")


@pytest.mark.parametrize("gap", [1, 2, 3])
def test_number_line_labels_are_not_one_number(gap):
    labels = ["\u22123", "\u22122", "\u22121", "0", "1", "2", "3"]
    no_ok(speeches(cells(labels, gap)), "ten", "thousand", "hundred", "twelve", "twenty")


def test_grid_of_problems_answers_do_not_join():
    no_ok(speeches(cells(["2+3=", "5", "4\u22121=", "3"], 2)), "fifty four")
    no_ok(speeches(cells(["6\u00d72", "12", "8\u00f74", "2"], 1.5)), "thousand", "forty two")


# --- ruled tables: a rule between two cells, even when the cells nearly touch ------------------------------------

def _ruled(rule: str) -> bytes:
    """Two cells "2+3" and "45" typed in one go each, 0.5 pt apart, with a table rule drawn in the gap."""
    size, x, y = 12, 72, 640
    w = _cell_width("2+3", size)
    xr = x + w + 0.25
    out = {
        "fill": f"{xr - 0.3:.2f} {y - 5} 0.6 18 re f\n",
        "stroke": f"0.5 w {xr:.2f} {y - 5} m {xr:.2f} {y + 13} l S\n",
        "boxes": f"0.5 w {x - 3} {y - 5} {xr - x + 3:.2f} 18 re S {xr:.2f} {y - 5} 20 18 re S\n",
        "one path": f"0.5 w {x - 3} {y - 5} m {x - 3} {y + 13} l {xr:.2f} {y - 5} m {xr:.2f} {y + 13} l "
                    f"{xr + 20:.2f} {y - 5} m {xr + 20:.2f} {y + 13} l S\n",
    }[rule]
    out += t("2+3", x, y, size) + t("45", round(x + w + 0.5, 2), y, size)
    return make_pdf(out.encode("latin-1"), _fonts())


@pytest.mark.parametrize("rule", ["fill", "stroke", "boxes", "one path"])
def test_rule_between_cells_splits_the_number(rule):
    no_ok(speeches(_ruled(rule)), "three hundred forty five")


# --- what must stay sure -----------------------------------------------------------------------------------------

def test_number_placed_mark_by_mark_at_the_font_width_stays_sure():
    got = speeches(cells(["\u22124", "+", "25", "=", "21"], 0))
    assert ("ok", "minus four plus twenty five equals twenty one") in got, got


def test_thin_space_after_a_comma_stays_one_number():
    size, x, y = 12, 72, 640
    out = t("x", x, y, size) + t("=", x + width("x ", size), y, size)
    x += width("x = ", size)
    out += t("3,", x, y, size)
    out += t("150", round(x + width("3,", size) + 2.0, 2), y, size)
    got = speeches(make_pdf(out.encode("latin-1"), _fonts()))
    assert ("ok", "x equals three thousand one hundred fifty") in got, got


def test_small_exponent_with_a_hair_of_kerning_stays_sure():
    size, x, y = 12, 72, 640
    out = t("x", x, y, size)
    sx, small = x + width("x", size) + 0.3, 7
    out += t("1", round(sx, 2), y + 5, small) + t("2", round(sx + width("1", small) + 0.3, 2), y + 5, small)
    got = speeches(make_pdf(out.encode("latin-1"), _fonts()))
    assert ("ok", "x to the power of twelve") in got, got
