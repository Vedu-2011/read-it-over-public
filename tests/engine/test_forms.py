"""Job 040 step 4: math drawn inside a Form XObject (a drawn table or group) is read, and the fix report says the page
was not fixed and why, instead of quietly leaving the math as plain text."""
import engine
from engine.fix import FORM_WHY, fix

from .pdfmaker import make_pdf
from .test_finder import FONTS
from .test_fix import compare

PAGE = b"BT /F1 12 Tf 72 700 Td (Look at the table.) Tj ET\nq /Fm0 Do Q\n"
TABLE = (b"0.5 w 72 560 m 300 560 l S\n"
         b"BT /F1 12 Tf 80 600 Td (y = 3x + 2) Tj ET\n")


def made():
    return make_pdf(PAGE, FONTS, forms={"/Fm0": (TABLE, [1, 0, 0, 1, 0, 0])})


def test_math_inside_a_form_is_read():
    readings = engine.read(made(), "t")
    assert [(r["status"], r["speech"]) for r in readings] == [("ok", "y equals three x plus two")]


def test_fix_lists_the_page_as_not_fixed_and_says_why(tmp_path):
    pdf = made()
    readings = engine.read(pdf, "t")
    out, report = fix(pdf, readings)
    assert report["formulas_written"] == []
    assert report["pages_not_fixed"] == [{"page": 1, "formulas": ["p1-e1"], "why": FORM_WHY}]
    assert {"id": "p1-e1", "why": "inside_form_xobject"} in report["formulas_skipped"]
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    assert compare(str(a), str(b))["same"]


def test_a_page_with_no_form_math_has_nothing_in_the_list():
    pdf = make_pdf(b"BT /F1 12 Tf 72 700 Td (Solve y = 3x + 2 now.) Tj ET\n", FONTS)
    _, report = fix(pdf, engine.read(pdf, "t"))
    assert report["pages_not_fixed"] == [] and report["formulas_written"] == ["p1-e1"]
