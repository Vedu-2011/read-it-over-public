"""fh4 job 040: engine.fix() writes the math words into pages that already have tags, and keeps every tag they have.

Each test builds a tiny tagged PDF by hand, fixes it, then checks the result with tools that are not the fixer:
engine/dev/tag_walk.py (pikepdf: tag tree text and order, each piece reached once, ParentTree, every old tag kept)
and engine/dev/compare_pixels.py (PDFium at 150 dpi)."""
import io

import pikepdf
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, BooleanObject, DictionaryObject, NameObject, NullObject, NumberObject,
                           TextStringObject)

import engine
from engine.dev.compare_pixels import compare as compare_pixels
from engine.dev.tag_walk import _reached_text, compare as compare_tags, walk
from engine.fix import fix

from .pdfmaker import make_pdf
from .test_rules import FONTS, frac


def tagged_pdf(content: bytes, tree: list, fonts=FONTS) -> bytes:
    """tree: [(role, [kid, ...], {extra})]; a kid is an MCID (int) on the page or another (role, kids[, extra])."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf(content, fonts))))
    page = writer.pages[0]
    root = DictionaryObject({NameObject("/Type"): NameObject("/StructTreeRoot")})
    root_ref = writer._add_object(root)
    doc = DictionaryObject({NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject("/Document"),
                            NameObject("/P"): root_ref})
    doc_ref = writer._add_object(doc)
    parents: dict = {}

    def build(spec, parent_ref):
        role, kids = spec[0], spec[1]
        elem = DictionaryObject({NameObject("/Type"): NameObject("/StructElem"), NameObject("/S"): NameObject("/" + role),
                                 NameObject("/P"): parent_ref, NameObject("/Pg"): page.indirect_reference})
        for k, v in (spec[2] if len(spec) > 2 else {}).items():
            elem[NameObject("/" + k)] = TextStringObject(v)
        ref = writer._add_object(elem)
        out = ArrayObject()
        for kid in kids:
            if isinstance(kid, int):
                out.append(NumberObject(kid))
                parents[kid] = ref
            else:
                out.append(build(kid, ref))
        elem[NameObject("/K")] = out
        return ref

    doc[NameObject("/K")] = ArrayObject([build(spec, doc_ref) for spec in tree])
    root[NameObject("/K")] = ArrayObject([doc_ref])
    arr = ArrayObject([parents.get(m, NullObject()) for m in range(max(parents, default=-1) + 1)])
    root[NameObject("/ParentTree")] = DictionaryObject({NameObject("/Nums"): ArrayObject([NumberObject(0),
                                                                                          writer._add_object(arr)])})
    root[NameObject("/ParentTreeNextKey")] = NumberObject(1)
    page[NameObject("/StructParents")] = NumberObject(0)
    writer._root_object[NameObject("/StructTreeRoot")] = root_ref
    writer._root_object[NameObject("/MarkInfo")] = DictionaryObject({NameObject("/Marked"): BooleanObject(True)})
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def crossings(path: str) -> list[str]:
    """Where a mark opens in a text block and closes out of it, or the other way round (ISO 32000-2, 14.6)."""
    out, pair = [], {"ET": ("BT",), "EMC": ("BDC", "BMC")}
    with pikepdf.open(path) as pdf:
        for n, page in enumerate(pdf.pages, 1):
            open_ = []
            for _, op in pikepdf.parse_content_stream(page, "BT ET BDC BMC EMC"):
                op = str(op)
                if op not in pair:
                    open_.append(op)
                elif not open_ or open_.pop() not in pair[op]:
                    out.append(f"page {n}: {op}")
            out.extend(f"page {n}: {op} never closed" for op in open_)
    return out


def run(tmp_path, content: bytes, tree: list, fonts=FONTS, line_moves_in: bool = False):
    """line_moves_in: the file drew the line of the fraction as decoration; it is in the Formula now, and that is all."""
    pdf = tagged_pdf(content, tree, fonts)
    readings = engine.read(pdf, "t")
    out, report = fix(pdf, readings)
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    if line_moves_in:
        was, now = (_reached_text(walk(str(p))) for p in (a, b))
        assert b"\x00f\x00" not in was and now.count(b"\x00f\x00") == 1 and now.replace(b"\x00f\x00", b"") == was
        assert [p.split(" changed")[0] for p in compare_tags(walk(str(a)), walk(str(b)))] == [
            "text reached through the tags", "page 1: what is drawn outside every tag"]
    else:
        assert compare_tags(walk(str(a)), walk(str(b))) == []
    assert compare_pixels(str(a), str(b))["same"]
    assert crossings(str(b)) == [] or crossings(str(a)) != []
    return out, report, readings, str(b)


def formulas(path: str) -> list[dict]:
    """Every Formula tag: its Alt, the role of its parent, the MCIDs it holds and the roles of tags under it."""
    out = []
    with pikepdf.open(path) as pdf:
        def visit(elem):
            kids = elem.get("/K")
            kids = list(kids) if isinstance(kids, pikepdf.Array) else ([] if kids is None else [kids])
            if elem.get("/S") == "/Formula":
                out.append({"alt": str(elem.get("/Alt")), "parent": str(elem.P.get("/S")),
                            "mcids": [int(k) for k in kids if isinstance(k, int)],
                            "under": [str(k.S) for k in kids if isinstance(k, pikepdf.Dictionary) and "/S" in k]})
            for k in kids:
                if isinstance(k, pikepdf.Dictionary) and "/S" in k:
                    visit(k)
        visit(pdf.Root.StructTreeRoot.K[0] if isinstance(pdf.Root.StructTreeRoot.K, pikepdf.Array)
              else pdf.Root.StructTreeRoot.K)
    return out


def ops_of(path: str) -> list[str]:
    with pikepdf.open(path) as pdf:
        return [str(op) for _, op in pikepdf.parse_content_stream(pdf.pages[0])]


FRACTION = frac(150, 600, "3", "8")
WORD_STYLE = (b"/P <</MCID 0>> BDC\n"
              b"BT /F1 12 Tf 72 600 Td (Eat) Tj ET\n" + FRACTION +
              b"BT /F1 12 Tf 180 600 Td (of the cake.) Tj ET\nEMC\n")


def test_word_style_piece_is_cut_around_the_math(tmp_path):
    out, report, readings, path = run(tmp_path, WORD_STYLE, [("P", [0])])
    assert [r["speech"] for r in readings] == ["three eighths"]
    assert report["formulas_written"] == ["p1-e1"]
    assert report["pages_written_into_tags"] == [{"page": 1, "written": 1, "already_spoken": 0, "left": 0}]
    assert report["pages_already_tagged"] == []
    (f,) = formulas(path)
    assert f["alt"] == "three eighths" and f["parent"] == "/P" and len(f["mcids"]) == 1
    assert ops_of(path).count("BDC") == 4          # words, math and its words (/Span /ActualText) round the same marks, words


def test_clip_runs_around_every_block_are_not_cut_in_half(tmp_path):
    clip = b"q 0 0 612 792 re W* n\n"
    content = (b"/P <</MCID 0>> BDC\n" + clip + b"BT /F1 12 Tf 72 600 Td (Eat) Tj ET Q\n" + clip + FRACTION + b"Q\n"
               + clip + b"BT /F1 12 Tf 180 600 Td (of the cake.) Tj ET Q\nEMC\n")
    out, report, _, path = run(tmp_path, content, [("P", [0])])
    assert report["formulas_written"] == ["p1-e1"]
    ops = ops_of(path)
    for k, op in enumerate(ops):           # every new piece opens and closes outside q ... Q
        if op in ("BDC", "EMC"):
            depth = ops[:k].count("q") - ops[:k].count("Q")
            assert depth == 0


POWER = b"/P <</MCID 0>> BDC BT /F1 12 Tf 72 600 Td (So 5) Tj /F1 7 Tf 24 5 Td (2) Tj /F1 12 Tf 6 -5 Td ( is big.) Tj ET EMC\n"


def test_one_text_block_with_words_and_math_is_cut_inside_it(tmp_path):
    out, report, readings, path = run(tmp_path, POWER, [("P", [0])])
    assert [r["speech"] for r in readings] == ["five squared"]
    assert report["formulas_written"] == ["p1-e1"]
    assert formulas(path)[0]["alt"] == "five squared"
    ops = ops_of(path)
    assert ops.index("BT") < ops.index("BDC")        # the pieces now open inside the block, and close before ET
    assert max(k for k, op in enumerate(ops) if op == "EMC") < ops.index("ET")


def test_piece_opened_inside_a_text_block(tmp_path):
    content = (b"BT /P <</MCID 0>> BDC /F1 12 Tf 72 600 Td (So 5) Tj /F1 7 Tf 24 5 Td (2) Tj /F1 12 Tf 6 -5 Td "
               b"( is big.) Tj EMC ET\n")
    out, report, _, path = run(tmp_path, content, [("P", [0])])
    assert report["formulas_written"] == ["p1-e1"]


def test_spaces_drawn_on_their_own_inside_the_math_join_it(tmp_path):
    content = (b"/P <</MCID 0>> BDC BT /F1 12 Tf 72 600 Td (Is) Tj ( ) Tj (3) Tj ( ) Tj (+) Tj ( ) Tj (4) Tj ( ) Tj "
               b"(=) Tj ( ) Tj (7) Tj ( ) Tj (true?) Tj ET EMC\n")
    out, report, readings, path = run(tmp_path, content, [("P", [0])])
    assert [r["speech"] for r in readings] == ["three plus four equals seven"]
    assert report["formulas_written"] == ["p1-e1"]


def test_math_in_its_own_span_gets_a_formula_inside_that_span(tmp_path):
    content = (b"/P <</MCID 0>> BDC BT /F1 12 Tf 72 600 Td (Eat) Tj ET EMC\n"
               b"/Span <</MCID 1>> BDC\n" + FRACTION + b"EMC\n"
               b"/P <</MCID 2>> BDC BT /F1 12 Tf 180 600 Td (of the cake.) Tj ET EMC\n")
    pdf_tree = [("P", [0, ("Span", [1]), 2])]
    out, report, _, path = run(tmp_path, content, pdf_tree)
    assert report["formulas_written"] == ["p1-e1"]
    (f,) = formulas(path)
    assert f["parent"] == "/Span" and f["mcids"] == [1]          # the Span keeps its place and holds the Formula
    marks = ("BDC", "BMC", "EMC")
    assert [op for op in ops_of(tmp_path / "a.pdf") if op not in marks] == [op for op in ops_of(path) if op not in marks]
    assert ops_of(path).count("BDC") == 4                         # nothing cut: only the words were put round the marks


def test_math_over_several_pieces_in_one_parent(tmp_path):
    content = (b"/Span <</MCID 0>> BDC BT /F1 12 Tf 72 600 Td (Eat) Tj ET EMC\n"
               b"/Span <</MCID 1>> BDC 150.00 600.00 8.00 0.75 re f EMC\n"
               b"/Span <</MCID 2>> BDC BT /F1 12 Tf 154.00 602.50 Td (3) Tj ET EMC\n"
               b"/Span <</MCID 3>> BDC BT /F1 12 Tf 154.00 590.10 Td (8) Tj ET EMC\n"
               b"/Span <</MCID 4>> BDC BT /F1 12 Tf 180 600 Td (of the cake.) Tj ET EMC\n")
    out, report, _, path = run(tmp_path, content, [("P", [("Span", [0]), ("Span", [1]), ("Span", [2]),
                                                          ("Span", [3]), ("Span", [4])])])
    assert report["formulas_written"] == ["p1-e1"]
    (f,) = formulas(path)
    # one piece holds the math now, in the tag that held its first part; the two tags left empty stand after the Formula
    assert f["parent"] == "/P" and f["under"] == ["/Span"]
    with pikepdf.open(path) as pdf:
        kids = pdf.Root.StructTreeRoot.K[0].K[0].K
        assert [str(k.S) for k in kids] == ["/Span", "/Formula", "/Span", "/Span", "/Span"]
        assert [len(k.K) if isinstance(k.K, pikepdf.Array) else 1 for k in kids] == [1, 1, 0, 0, 1]


def test_figure_that_is_only_the_math_goes_inside_the_formula(tmp_path):
    content = (b"/P <</MCID 0>> BDC BT /F1 12 Tf 72 600 Td (Eat) Tj ET EMC\n"
               b"/Figure <</MCID 1>> BDC\n" + FRACTION + b"EMC\n")
    out, report, _, path = run(tmp_path, content, [("P", [0]), ("Figure", [1])])
    assert report["formulas_written"] == ["p1-e1"]
    (f,) = formulas(path)
    assert f["under"] == ["/Figure"]


def test_figure_holding_words_and_math_is_skipped(tmp_path):
    content = (b"/Figure <</MCID 0>> BDC\nBT /F1 12 Tf 72 600 Td (Eat) Tj ET\n" + FRACTION + b"EMC\n")
    out, report, _, _ = run(tmp_path, content, [("Figure", [0])])
    assert report["formulas_written"] == []
    assert report["formulas_skipped"] == [{"id": "p1-e1", "why": "page_already_tagged", "tag_why": "inside_a_figure"}]
    assert report["pages_already_tagged"] == [1]


def test_figure_whose_alt_already_says_the_math_is_left_alone(tmp_path):
    content = b"/Figure <</MCID 0>> BDC\n" + FRACTION + b"EMC\n"
    out, report, _, _ = run(tmp_path, content, [("Figure", [0], {"Alt": "three eighths"})])
    assert report["formulas_written"] == []
    assert report["formulas_skipped"][0]["tag_why"] == "already_spoken"
    assert report["pages_written_into_tags"] == [{"page": 1, "written": 0, "already_spoken": 1, "left": 0}]


def test_math_marked_as_decoration_is_skipped(tmp_path):
    content = (b"/P <</MCID 0>> BDC BT /F1 12 Tf 72 600 Td (Eat) Tj ET EMC\n"
               b"/Artifact BMC\n" + FRACTION + b"EMC\n")
    out, report, _, _ = run(tmp_path, content, [("P", [0])])
    assert report["formulas_written"] == []
    assert report["formulas_skipped"][0]["tag_why"] == "math_marked_as_decoration"


def test_piece_with_its_own_actual_text_is_skipped(tmp_path):
    content = WORD_STYLE.replace(b"<</MCID 0>>", b"<</MCID 0 /ActualText (Eat 3/8 of the cake.)>>")
    out, report, _, _ = run(tmp_path, content, [("P", [0])])
    assert report["formulas_written"] == []
    assert report["formulas_skipped"][0]["tag_why"] == "tag_has_its_own_words"


def test_tag_alt_that_is_not_math_words_is_kept_and_skipped(tmp_path):
    out, report, _, _ = run(tmp_path, WORD_STYLE, [("P", [0], {"Alt": "Eat some of the cake."})])
    assert report["formulas_written"] == []
    assert report["formulas_skipped"][0]["tag_why"] == "tag_has_its_own_words"


def test_pieces_that_do_not_nest_are_skipped(tmp_path):
    content = (b"/P <</MCID 0>> BDC BT /F1 12 Tf 72 600 Td (Eat) Tj ET\n"
               b"/Span <</MCID 1>> BDC\n" + FRACTION + b"EMC\nEMC\n")
    out, report, _, _ = run(tmp_path, content, [("P", [0, ("Span", [1])])])
    assert report["formulas_written"] == []
    assert report["formulas_skipped"][0]["tag_why"] == "tags_not_nested_properly"


def test_named_group_inside_a_piece_is_kept_whole(tmp_path):
    content = (b"/P <</MCID 0>> BDC\nBT /F1 12 Tf 72 600 Td (Eat) Tj ET\n/PlacedPDF /MC0 BDC\n" + FRACTION
               + b"EMC\nBT /F1 12 Tf 180 600 Td (of the cake.) Tj ET\nEMC\n")
    out, report, _, path = run(tmp_path, content, [("P", [0])])
    assert report["formulas_written"] == ["p1-e1"]
    ops = ops_of(path)
    assert ops.count("BDC") == 5                   # words, math and its words (holding the named group), words


def test_fixing_twice_writes_nothing_the_second_time(tmp_path):
    once, _, _, path = run(tmp_path, WORD_STYLE, [("P", [0])])
    twice, report = fix(once, engine.read(once, "t"))
    assert report["formulas_written"] == []
    assert report["pages_written_into_tags"] == [{"page": 1, "written": 0, "already_spoken": 1, "left": 0}]
    (tmp_path / "c.pdf").write_bytes(twice)
    assert compare_tags(walk(path), walk(str(tmp_path / "c.pdf"))) == []
    with pikepdf.open(path) as a, pikepdf.open(tmp_path / "c.pdf") as b:
        assert a.pages[0].Contents.read_bytes() == b.pages[0].Contents.read_bytes()


def test_new_mcids_do_not_reuse_ones_the_page_has(tmp_path):
    content = WORD_STYLE + b"/P <</MCID 1>> BDC BT /F1 12 Tf 72 500 Td (Done.) Tj ET EMC\n"
    out, report, _, path = run(tmp_path, content, [("P", [0]), ("P", [1])])
    with pikepdf.open(path) as pdf:
        mcids = [int(o[1].MCID) for o, op in pikepdf.parse_content_stream(pdf.pages[0])
                 if str(op) == "BDC" and isinstance(o[1], pikepdf.Dictionary) and "/MCID" in o[1]]
        parents = pdf.Root.StructTreeRoot.ParentTree.Nums[1]
        assert len(mcids) == len(set(mcids)) == 4 and max(mcids) == len(parents) - 1


def _one_command(x: str) -> bytes:
    return b"/P <</MCID 0>> BDC BT /F1 12 Tf " + x.encode() + b" 600 Td (Is 3 + 4 = 7 true?) Tj ET EMC\n"


def test_one_text_command_is_cut_when_no_glyph_after_the_cut_sits_on_a_pixel_edge(tmp_path):
    # 72.1 pt is 150.2 px at 150 dpi and every glyph is 6 pt (12.5 px) wide, so no glyph starts on a pixel edge
    out, report, readings, path = run(tmp_path, _one_command("72.1"), [("P", [0])])
    assert [r["speech"] for r in readings] == ["three plus four equals seven"]
    assert report["formulas_written"] == ["p1-e1"]
    assert ops_of(path).count("Tj") == 3


def test_cut_that_could_move_a_glyph_on_a_pixel_edge_is_skipped(tmp_path):
    # at 72 pt every second glyph starts exactly on a pixel edge: a cut could move one of them a pixel over
    out, report, _, _ = run(tmp_path, _one_command("72"), [("P", [0])])
    assert report["formulas_written"] == []
    assert [e.get("tag_why") for e in report["formulas_skipped"]] == ["cut_on_a_pixel_edge"]
    assert report["pages_already_tagged"] == [1]


def test_cut_that_could_move_a_glyph_on_a_third_of_a_pixel_is_skipped(tmp_path):
    # Tc 0.1 at 50.4 pt puts the "e" of "true?" at 308.333 px: PDFium snaps the standard font at thirds of a pixel,
    # and a cut moved that "e" one step over (fresh reviewer, job 040)
    content = b"/P <</MCID 0>> BDC BT /F1 12 Tf 0.1 Tc 50.4 600 Td (Is 3 + 4 = 7 true?) Tj ET EMC\n"
    out, report, _, _ = run(tmp_path, content, [("P", [0])])
    assert report["formulas_written"] == []
    assert [e.get("tag_why") for e in report["formulas_skipped"]] == ["cut_on_a_pixel_edge"]


def test_space_opening_the_next_piece_inside_the_math_joins_it(tmp_path):
    # "3" in a piece of its own, " + 4 = 7 true?" in the next: the space before "+" sits between two parts of the math
    content = (b"/Span <</MCID 0>> BDC BT /F1 12 Tf 72.1 600 Td (Is ) Tj ET EMC\n"
               b"/Span <</MCID 1>> BDC BT /F1 12 Tf 90.1 600 Td (3) Tj ET EMC\n"
               b"/Span <</MCID 2>> BDC BT /F1 12 Tf 96.1 600 Td ( + 4 = 7 true?) Tj ET EMC\n")
    out, report, readings, path = run(tmp_path, content, [("P", [0, 1, 2])])
    assert [r["speech"] for r in readings] == ["three plus four equals seven"]
    assert report["formulas_written"] == ["p1-e1"]
    (f,) = formulas(path)
    assert f["parent"] == "/P"
    assert report["pages_written_into_tags"] == [{"page": 1, "written": 1, "already_spoken": 0, "left": 0}]
