"""Job fh7 050 step 3b (strict read, item 3): a person's answer to a "Can't tell" never costs a sure piece its place in
the PDF. Two pieces in one marked run used to go out together when one of them could not be cut out."""
import engine
import engine.fix as F
from engine.fix import fix

from .test_fix_tagged import tagged_pdf

SURE = b"BT /F1 12 Tf 72.1 600 Td (Is 3 + 4 = 7 true?) Tj ET "
STUCK = b"BT /F1 12 Tf 72 %d Td (Is 5 + 1 = 6 true?) Tj ET "       # a cut here could move a mark on a pixel edge
FREE = b"BT /F1 12 Tf 72.1 %d Td (Is 2 + 6 = 8 true?) Tj ET "


def page(*lines: bytes):
    pdf = tagged_pdf(b"/P <</MCID 0>> BDC " + b"".join(lines) + b"EMC\n", [("P", [0])])
    readings = engine.read(pdf, "t")
    for r in readings:                                 # every piece but the first is one the app was not sure of
        if not r["speech"].startswith("three"):
            r["status"], r["why"] = "cant_tell", "layout_mismatch"
    return pdf, readings, {r["speech"].split()[0]: r["id"] for r in readings}


def guesses(readings, *ids):
    return {r["id"]: r["speech"] for r in readings if r["id"] in ids}


def test_an_answer_that_cannot_be_cut_out_leaves_the_sure_piece_in():
    pdf, readings, ids = page(SURE, STUCK % 560)
    assert fix(pdf, readings)[1]["formulas_written"] == [ids["three"]]
    report = fix(pdf, readings, guesses(readings, ids["five"]))[1]
    assert report["formulas_written"] == [ids["three"]]
    (left,) = [e for e in report["formulas_skipped"] if e["id"] == ids["five"]]
    assert left["why"] == "page_already_tagged" and left["tag_why"] == "cut_on_a_pixel_edge"


def test_good_answers_still_go_in_beside_a_stuck_one():
    pdf, readings, ids = page(SURE, STUCK % 560, FREE % 520)
    report = fix(pdf, readings, guesses(readings, ids["five"], ids["two"]))[1]
    assert sorted(report["formulas_written"]) == sorted([ids["three"], ids["two"]])


def test_an_answer_that_only_hurts_the_sure_piece_is_left_out(monkeypatch):
    """The failure can be blamed on the sure piece, or stop the whole plan: then the answers are tried one by one."""
    pdf, readings, ids = page(SURE, FREE % 560, FREE.replace(b"2 + 6 = 8", b"9 - 5 = 4") % 520)
    real = F.split_marked
    for how in ("blame", "stop"):
        def split(ops, content, marked, owners, bars, next_mcid, view):
            new_ops, segments, failed = real(ops, content, marked, owners, bars, next_mcid, view)
            if 1 in owners.values():                    # the second reading of the page is in the plan
                if how == "stop":
                    raise F.CannotSplit("math_crosses_two_pieces")
                if 0 in owners.values():
                    return new_ops, {}, {0: "math_crosses_two_pieces"}
            return new_ops, segments, failed
        monkeypatch.setattr(F, "split_marked", split)
        answers = guesses(readings, ids["two"], ids["nine"])
        report = fix(pdf, readings, answers)[1]
        assert ids["three"] in report["formulas_written"], how
        (left,) = [e for e in report["formulas_skipped"] if e["id"] == ids["two"]]
        assert left["tag_why"] == F.PUSHES
        monkeypatch.undo()


def test_on_a_page_without_tags_a_sure_piece_takes_its_marks_first():
    from .test_adversary import HF
    from .test_adversary_r6 import t
    from .pdfmaker import make_pdf
    pdf = make_pdf(t("Is 3 + 4 = 7 true?").encode("latin-1"), HF)
    (sure,) = engine.read(pdf, "t")
    other = {**sure, "id": "p1-e0", "status": "cant_tell", "why": "layout_mismatch"}
    report = fix(pdf, [other, sure], {"p1-e0": "three"})[1]
    assert report["formulas_written"] == [sure["id"]]
