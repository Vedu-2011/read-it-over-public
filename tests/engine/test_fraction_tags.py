"""fh2 job 230: a formula drawn in parts becomes one marked piece with its words, and its math goes with it as MathML.

Preview (Apple's PDFKit) hands over a Formula's words only when it holds one piece; Firefox needs the MathML then."""
import io
from xml.etree import ElementTree

import pikepdf
import pypdfium2
import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject

import engine
from engine.dev.compare_pixels import compare
from engine.dev.verify_fix import same_text
from engine.fix import fix
from engine.mathml import for_tag, to_mathml
from engine.structure import StructEditor

from .pdfmaker import make_pdf
from .test_added import FIRST, LINE, piece, put
from .test_fix import FONTS_556, MIXED_RUN
from .test_fix_tagged import WORD_STYLE, crossings, formulas, run, tagged_pdf
from .test_rules import FONTS, frac

M = "{http://www.w3.org/1998/Math/MathML}"


def attached(path) -> list[list[bytes]]:
    """The MathML files of every Formula tag, in tree order."""
    out = []

    def walk(e):
        for k in e if isinstance(e, pikepdf.Array) else [e]:
            if isinstance(k, pikepdf.Dictionary):
                if k.get("/S") == "/Formula":
                    assert all(f.EF.F.Subtype == "/application/mathml+xml" for f in k.get("/AF", []))
                    out.append([f.EF.F.read_bytes() for f in k.get("/AF", [])])
                if "/K" in k:
                    walk(k.K)
    with pikepdf.open(path) as pdf:
        walk(pdf.Root.StructTreeRoot.K)
    return out


def shape(path) -> str:
    """The page's operators, with the words of every ActualText."""
    out = []
    with pikepdf.open(path) as pdf:
        for operands, op in pikepdf.parse_content_stream(pdf.pages[0]):
            says = operands[1].get("/ActualText") if str(op) == "BDC" else None
            out.append(f"{operands[0]}({says})" if says is not None else str(operands[0]) if str(op) in ("BDC", "BMC") else str(op))
    return " ".join(out)


def make(tmp_path, content, fonts=FONTS, answer=None):
    """answer: what a person said for every piece the engine could not tell."""
    pdf = make_pdf(content, fonts)
    readings = engine.read(pdf, "t")
    out, report = fix(pdf, readings, {r["id"]: answer for r in readings if r["status"] != "ok"} if answer else {})
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    assert compare(str(a), str(b))["same"]
    assert crossings(str(b)) == []
    return report, str(b)


def test_a_fraction_is_one_piece_that_says_the_words_and_carries_the_math(tmp_path):
    report, path = make(tmp_path, frac(100, 600, "3", "8"))
    (f,) = formulas(path)
    assert f["alt"] == "three eighths" and len(f["mcids"]) == 1
    assert "/Formula /Span(three eighths) re f BT Tf Td Tj ET BT Tf Td Tj ET EMC EMC" in shape(path)
    ((made,),) = attached(path)
    top, bottom = ElementTree.fromstring(made).find(f"{M}mfrac")
    assert (top.tag, top.text, bottom.tag, bottom.text) == (f"{M}mn", "3", f"{M}mn", "8")


def test_the_same_on_a_page_that_has_tags(tmp_path):
    _, _, _, path = run(tmp_path, WORD_STYLE, [("P", [0])])
    (f,) = formulas(path)
    assert len(f["mcids"]) == 1 and "/Span(three eighths)" in shape(path)
    assert b"<mfrac>" in attached(path)[0][0]


def test_math_on_one_line_in_one_piece_is_left_as_it_was(tmp_path):
    """Preview reads it already, and a viewer's search still finds 7 + n in it."""
    _, path = make(tmp_path, b"BT /F1 12 Tf 72 700 Td (3 + 4 = 7) Tj ET\n")
    assert len(formulas(path)) == 1 and "/Span" not in shape(path) and b"<mo>+</mo>" in attached(path)[0][0]


def test_a_mixed_number_that_starts_inside_a_text_block_is_one_piece(tmp_path):
    _, path = make(tmp_path, MIXED_RUN, FONTS_556)
    (f,) = formulas(path)
    assert f["alt"] == "twelve and one fourth" and len(f["mcids"]) == 1


def test_no_text_block_is_cut_while_its_letters_are_a_clip(tmp_path):
    """The clip of a block is made of all its letters at ET, so a new ET would change what is drawn after it."""
    _, path = make(tmp_path, MIXED_RUN.replace(b"Tf 72 640", b"Tf 7 Tr 72 640"), FONTS_556)
    assert all(len(f["mcids"]) > 1 and "/ActualText" not in shape(path) for f in formulas(path))


def test_no_text_block_is_cut_after_letters_that_are_a_clip(tmp_path):
    """The same when the letters after them are painted: Apple's own renderer lost the "12" of 12 1/4 then."""
    run_ = MIXED_RUN.replace(b"BT /F1 12 Tf 72 640 Td (Ann ate 12) Tj ET",
                             b"q BT /F1 12 Tf 7 Tr 72 640 Td (Ann) Tj 0 Tr ( ate 12) Tj ET Q")
    _, path = make(tmp_path, run_, FONTS_556)
    (f,) = formulas(path)
    assert f["alt"] == "twelve and one fourth" and len(f["mcids"]) > 1


def test_a_list_of_letters_with_something_else_in_it_is_never_cut(tmp_path):
    """Viewers do not agree how far a name in it moves the next letter: the 12 moved when it was cut."""
    _, path = make(tmp_path, MIXED_RUN.replace(b"(Ann ate 12) Tj", b"[(Ann ate) /x ( 12)] TJ"), FONTS_556,
                   "twelve and one fourth")
    (f,) = formulas(path)
    assert f["alt"] == "twelve and one fourth" and len(f["mcids"]) > 1


POWER = b"BT /F1 12 Tf 72 700 Td (Find ) Tj ET\nBT /F1 12 Tf 110 700 Td (5) Tj ET\nBT /F1 7 Tf 117 705 Td (2) Tj ET\n"


def test_a_piece_with_no_line_in_it_holds_no_words_of_its_own(tmp_path):
    """Preview drops a Formula made of letters alone when the words sit inside its piece as well."""
    _, path = make(tmp_path, POWER)
    (f,) = formulas(path)
    assert f["alt"] == "five squared" and len(f["mcids"]) == 1
    assert "/ActualText" not in shape(path) and "/Span" not in shape(path) and b"<msup>" in attached(path)[0][0]


# top, then other words, then the bottom: one piece round all of it would hold the words too
APART = (b"100 600 8 0.75 re f\nBT /F1 12 Tf 101 602.5 Td (3) Tj ET\n"
         b"BT /F1 12 Tf 72 500 Td (Shade the shape.) Tj ET\nBT /F1 12 Tf 101 590.1 Td (8) Tj ET\n")


def test_other_words_drawn_between_the_parts_keep_the_old_way(tmp_path):
    _, path = make(tmp_path, APART)
    (f,) = formulas(path)
    assert f["alt"] == "three eighths" and len(f["mcids"]) > 1            # the words are never dropped
    assert "/Span" not in shape(path)
    assert b"<mfrac>" in attached(path)[0][0]
    _, _, _, path = run(tmp_path, b"/P <</MCID 0>> BDC\n" + APART + b"EMC\n", [("P", [0])])
    assert all(len(f["mcids"]) > 1 for f in formulas(path)) and "/Span" not in shape(path)


BAR, TOP, BOTTOM = (x + b"\n" for x in frac(100, 600, "3", "8").strip().split(b"\n"))
BETWEEN = (b"/P <</MCID 0>> BDC\n" + TOP + b"EMC\n/Artifact <</O /Layout>> BDC\nq\n" + BAR
           + b"Q\n%sEMC\n/P <</MCID 1>> BDC\n" + BOTTOM + b"EMC\n")


def test_a_line_word_calls_decoration_joins_the_fraction_it_is_drawn_in(tmp_path):
    _, _, _, path = run(tmp_path, BETWEEN % b"", [("P", [0, 1])], line_moves_in=True)
    (f,) = formulas(path)
    assert len(f["mcids"]) == 1 and "/Span(three eighths)" in shape(path) and "/Artifact" not in shape(path)


def test_decoration_that_holds_more_than_the_line_stays_decoration(tmp_path):
    _, _, _, path = run(tmp_path, BETWEEN % b"300 300 40 40 re f\n", [("P", [0, 1])])
    (f,) = formulas(path)
    assert f["alt"] == "three eighths" and len(f["mcids"]) == 2 and "/Artifact" in shape(path)


IN_TAGS = b"/Span <</MCID 0>> BDC\n" + TOP + b"EMC\n%s/Span <</MCID 1>> BDC\n" + BOTTOM + b"EMC\n/Artifact BMC\n" + BAR + b"EMC\n"


def test_the_files_own_tags_in_the_math_stay(tmp_path):
    _, _, _, path = run(tmp_path, IN_TAGS % b"", [("P", [("Span", [0]), ("Span", [1])])])   # run() checks every old tag
    (f,) = formulas(path)
    # the second tag is empty now. Preview hands over nothing for a Formula with an empty tag in it: it stands after it
    assert f["under"] == ["/Span"] and len(f["mcids"]) == 0
    with pikepdf.open(path) as pdf:
        assert [str(k.S) for k in pdf.Root.StructTreeRoot.K[0].K[0].K] == ["/Formula", "/Span"]


def test_an_empty_mark_between_the_parts_is_kept(tmp_path):
    _, _, _, path = run(tmp_path, IN_TAGS % b"/PlacedGraphic BMC\nEMC\n", [("P", [0, 1])])
    (f,) = formulas(path)
    assert len(f["mcids"]) == 1 and "/PlacedGraphic EMC" in shape(path)


def test_a_tag_with_words_of_its_own_is_never_put_in_one_piece(tmp_path):
    _, _, _, path = run(tmp_path, IN_TAGS % b"", [("P", [("Span", [0], {"E": "three"}), ("Span", [1])])])
    assert "/Span(" not in shape(path)


def test_fixing_the_fixed_file_changes_no_words_and_no_marks(tmp_path):
    for n, pdf in enumerate((make_pdf(frac(100, 600, "3", "8"), FONTS), tagged_pdf(WORD_STYLE, [("P", [0])]))):
        once, _ = fix(pdf, engine.read(pdf, "t"))
        readings = engine.read(once, "t")
        assert [r["speech"] for r in readings] == ["three eighths"]
        twice, report = fix(once, readings)
        a, b = tmp_path / f"{n}a.pdf", tmp_path / f"{n}b.pdf"
        a.write_bytes(once)
        b.write_bytes(twice)
        assert report["formulas_written"] == [] and report["formulas_skipped"][0]["tag_why"] == "already_spoken"
        assert shape(a) == shape(b) and attached(a) == attached(b) and formulas(str(a)) == formulas(str(b))


# ------------------------------------------------------------------ what goes into the MathML
OK = {"status": "ok", "speech": "x", "tree": {"t": "id", "v": "x"}}
NASTY = '</mtext></math><script>alert("1")</script><math>&amp; ]]> <!--'


@pytest.mark.parametrize("reading, words", [
    ({**OK, "tree": {"t": "text", "v": NASTY}}, "x"), ({**OK, "tree": {"t": "id", "v": NASTY}}, "x"),
    ({**OK, "tree": {"t": "num", "v": NASTY}}, "x"), (OK, NASTY), ({"added": True}, NASTY)])
def test_text_from_a_file_or_a_person_never_adds_markup(reading, words):
    made = ElementTree.fromstring(for_tag(reading, words))
    assert [e.tag for e in made.iter()] in ([f"{M}math", f"{M}{t}"] for t in ("mtext", "mi", "mn"))
    assert made[0].text == NASTY


def test_math_is_given_only_with_the_engines_own_checked_words():
    assert for_tag(OK, "x") == to_mathml(OK["tree"])
    for reading, words in ((OK, "the letter x"), ({**OK, "status": "abstain"}, "x"), ({**OK, "added": True}, "x"),
                           ({**OK, "tree": {"t": "nobody knows"}}, "x"), ({**OK, "tree": None}, "x")):
        assert for_tag(reading, words) == to_mathml({"t": "text", "v": words})


def test_characters_xml_cannot_hold():
    assert for_tag({**OK, "tree": {"t": "id", "v": "x\x00\ud835"}}, "x") == to_mathml({"t": "text", "v": "x"})
    assert ElementTree.fromstring(for_tag({}, "a\x00b\x1f\ufffe"))[0].text == "a b"
    assert for_tag({}, "\x00") is None


def test_words_a_person_gave_go_in_as_words(tmp_path):
    _, _, path = put(tmp_path, make_pdf(LINE, FONTS), [piece(FIRST)])
    ((made,),) = attached(path)
    assert made.decode() == to_mathml({"t": "text", "v": "seven plus n"})


@pytest.mark.parametrize("array", [True, False])
def test_a_file_the_tag_already_has_is_kept(array):
    writer = PdfWriter()
    mine = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Filespec"), NameObject("/F"): TextStringObject("a")}))
    tag = DictionaryObject({NameObject("/AF"): ArrayObject([mine]) if array else mine})
    StructEditor(writer).attach_mathml(tag, "<math/>")
    assert len(tag["/AF"]) == 2 and list(tag["/AF"])[1] == mine


def test_equal_math_is_stored_once(tmp_path):
    pdf = make_pdf(frac(100, 600, "3", "8") + frac(100, 500, "3", "8"), FONTS)
    out, _ = fix(pdf, engine.read(pdf, "t"))
    assert out.count(b"/EmbeddedFile") == 1 and same_text(pdf, out)["pages_with_text_changes"] == []


def chrome_text(path) -> str:
    return " ".join(pypdfium2.PdfDocument(path)[0].get_textpage().get_text_range().split())


OWN_MARKS = pytest.mark.parametrize("opens", [b"/PlacedPDF <</Kind 1>> BDC\n", b"/PlacedGraphic BMC\n"])     # as InDesign writes


@OWN_MARKS
def test_a_mark_of_the_files_own_never_hides_a_fraction_from_chrome(tmp_path, opens):
    """PDFium gave neither the digits nor the words of such a fraction, or of the second one of two."""
    drawn = [b"/Span <</MCID %d>> BDC\n" % n + opens + frac(100 + 100 * n, 600, *f) + b"EMC\nEMC\n" for n, f in enumerate((("3", "8"), ("5", "7")))]
    _, _, _, path = run(tmp_path, b"".join(drawn), [("P", [0]), ("P", [1])])
    assert [f["alt"] for f in formulas(path)] == ["three eighths", "five sevenths"]
    assert "three eighths" in chrome_text(path) and "five sevenths" in chrome_text(path)


@OWN_MARKS
def test_a_mark_round_a_part_of_the_fraction_leaves_the_digits_as_they_were(tmp_path, opens):
    drawn = b"/Span <</MCID 0>> BDC\n" + BAR + opens + TOP + b"EMC\n" + BOTTOM + b"EMC\n"
    _, _, _, path = run(tmp_path, drawn, [("P", [0])])
    (f,) = formulas(path)
    assert f["alt"] == "three eighths" and len(f["mcids"]) == 1 and "/Span(" not in shape(path)
    assert "3" in chrome_text(path) and "8" in chrome_text(path)
