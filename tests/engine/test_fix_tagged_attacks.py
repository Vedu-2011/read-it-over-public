"""Pages that already have tags: shapes a fresh reviewer built to break the fixer (job 040). Each one must be
skipped with a plain reason, or written with the picture and every tag kept."""
from __future__ import annotations

import io

import pikepdf

import engine
from engine.dev.compare_pixels import compare as compare_pixels
from engine.dev.tag_walk import compare as compare_tags, walk
from engine.fix import fix

from . import test_fix_tagged as tagged
from .pdfmaker import make_pdf
from .test_fix_tagged import WORD_STYLE, FRACTION, formulas, tagged_pdf

EAT = b"/P <</MCID 0>> BDC\nBT /F1 12 Tf 72 600 Td (Eat) Tj ET\n"
CAKE = b"BT /F1 12 Tf 180 600 Td (of the cake.) Tj ET\nEMC\n"


def edit(pdf: bytes, change) -> bytes:
    with pikepdf.open(io.BytesIO(pdf)) as p:
        change(p)
        out = io.BytesIO()
        p.save(out)
        return out.getvalue()


def fixed(tmp_path, pdf: bytes, tags_readable: bool = True):
    out, report = fix(pdf, engine.read(pdf, "t"))
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    assert compare_pixels(str(a), str(b))["same"]
    if tags_readable:
        assert compare_tags(walk(str(a)), walk(str(b))) == []
    return report, str(b)


def why(report) -> list:
    return [e.get("tag_why") for e in report["formulas_skipped"]]


def test_drawn_group_with_words_next_to_the_math_is_not_hidden_behind_its_alt(tmp_path, monkeypatch):
    form = (b"BT /F1 12 Tf 180 600 Td (of the cake.) Tj ET\n", [1, 0, 0, 1, 0, 0])
    monkeypatch.setattr(tagged, "make_pdf", lambda c, f: make_pdf(c, f, forms={"/Fm0": form}))
    pdf = tagged_pdf(EAT + FRACTION + b"/Fm0 Do\nEMC\n", [("P", [0])])
    report, _ = fixed(tmp_path, pdf)
    assert report["formulas_written"] == []
    assert why(report) == ["drawing_next_to_the_math"]


def test_picture_drawn_inside_the_math_is_skipped(tmp_path):
    content = (EAT + FRACTION + b"q 20 0 0 20 300 600 cm BI /W 2 /H 2 /CS /G /BPC 8 ID \x00\xff\x00\xff\nEI Q\n" + CAKE)
    report, _ = fixed(tmp_path, tagged_pdf(content, [("P", [0])]))
    assert why(report) == ["drawing_next_to_the_math"]


def test_one_mcid_used_by_two_pieces_is_skipped(tmp_path):
    content = WORD_STYLE + b"/P <</MCID 0>> BDC BT /F1 12 Tf 72 400 Td (Done.) Tj ET EMC\n"
    report, _ = fixed(tmp_path, tagged_pdf(content, [("P", [0])]))
    assert report["formulas_written"] == []
    assert why(report) == ["tag_number_used_twice"]


def test_mcid_kept_in_the_page_resources_is_not_reused(tmp_path):
    def add_props(p):
        p.pages[0].obj.Resources.Properties = pikepdf.Dictionary(MC1=pikepdf.Dictionary(MCID=1))
    content = WORD_STYLE + b"/Span /MC1 BDC BT /F1 12 Tf 72 500 Td (Done.) Tj ET EMC\n"
    report, path = fixed(tmp_path, edit(tagged_pdf(content, [("P", [0])]), add_props))
    assert report["formulas_written"] == ["p1-e1"]
    assert 1 not in formulas(path)[0]["mcids"]


def test_inner_mark_that_already_speaks_the_math_is_left_alone(tmp_path):
    content = EAT + b"/Span <</ActualText (three eighths)>> BDC\n" + FRACTION + b"EMC\n" + CAKE
    report, _ = fixed(tmp_path, tagged_pdf(content, [("P", [0])]))
    assert why(report) == ["already_spoken"]


def test_inner_mark_with_other_words_around_the_math_is_skipped(tmp_path):
    content = EAT + b"/Span <</Alt (a slice of cake)>> BDC\n" + FRACTION + b"EMC\n" + CAKE
    report, _ = fixed(tmp_path, tagged_pdf(content, [("P", [0])]))
    assert why(report) == ["tag_has_its_own_words"]


def test_tag_list_numbers_that_are_not_numbers_skip_the_page(tmp_path):
    base = tagged_pdf(WORD_STYLE, [("P", [0])])

    def name_key(p):
        p.pages[0].obj.StructParents = pikepdf.Name("/x")

    def nums_key(p):
        p.Root.StructTreeRoot.ParentTree.Nums[0] = pikepdf.Name("/a")

    def mcr_mcid(p):
        elem = p.Root.StructTreeRoot.K[0].K[0]
        elem.K = pikepdf.Array([pikepdf.Dictionary(Type=pikepdf.Name.MCR, MCID=pikepdf.Name("/x"), Pg=p.pages[0].obj), 0])

    for change in (name_key, nums_key, mcr_mcid):
        report, _ = fixed(tmp_path, edit(base, change), tags_readable=False)
        assert report["formulas_written"] == []
        assert why(report) == ["tags_do_not_match"]


def test_mcid_listed_by_two_tags_is_skipped(tmp_path):
    def second_tag(p):
        doc = p.Root.StructTreeRoot.K[0]
        other = p.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.StructElem, S=pikepdf.Name.Sect, P=doc,
                                                   Pg=p.pages[0].obj, K=pikepdf.Array([0])))
        doc.K.append(other)
    report, _ = fixed(tmp_path, edit(tagged_pdf(WORD_STYLE, [("P", [0])]), second_tag), tags_readable=False)
    assert why(report) == ["tags_do_not_match"]


def _split_at(marker: bytes, offset: int):
    def change(p):
        data = p.pages[0].Contents.read_bytes()
        k = data.index(marker) + offset
        p.pages[0].obj.Contents = pikepdf.Array([p.make_stream(data[:k]), p.make_stream(data[k:])])
    return change


def test_string_split_across_two_streams_skips_the_page(tmp_path):
    report, _ = fixed(tmp_path, edit(tagged_pdf(WORD_STYLE, [("P", [0])]), _split_at(b"(of the", 4)))
    assert why(report) == ["command_split_across_streams"]


def test_streams_split_between_words_are_still_written(tmp_path):
    report, _ = fixed(tmp_path, edit(tagged_pdf(WORD_STYLE, [("P", [0])]), _split_at(b"180 600", 4)))
    assert report["formulas_written"] == ["p1-e1"]


def test_mcid_listed_in_the_tree_but_never_drawn_is_not_reused(tmp_path):
    def stale_span(p):
        para = p.Root.StructTreeRoot.K[0].K[0]
        span = p.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.StructElem, S=pikepdf.Name.Span, P=para,
                                                  Pg=p.pages[0].obj, K=1))
        para.K = pikepdf.Array([0, span])
    report, path = fixed(tmp_path, edit(tagged_pdf(WORD_STYLE, [("P", [0])]), stale_span), tags_readable=False)
    assert report["formulas_written"] == ["p1-e1"]
    assert 1 not in formulas(path)[0]["mcids"]


def test_mark_around_the_whole_piece_that_speaks_is_respected(tmp_path):
    spoken = b"/Span <</ActualText (three eighths)>> BDC\n" + WORD_STYLE + b"EMC\n"
    report, _ = fixed(tmp_path, tagged_pdf(spoken, [("P", [0])]))
    assert why(report) == ["already_spoken"]
    other = b"/Span <</Alt (a slice of cake)>> BDC\n" + WORD_STYLE + b"EMC\n"
    report, _ = fixed(tmp_path, tagged_pdf(other, [("P", [0])]))
    assert why(report) == ["tag_has_its_own_words"]


def test_math_marked_as_decoration_inside_a_tagged_piece_is_left_alone(tmp_path):
    content = EAT + b"/Artifact BMC\n" + FRACTION + b"EMC\n" + CAKE
    report, _ = fixed(tmp_path, tagged_pdf(content, [("P", [0])]))
    assert report["formulas_written"] == []
    assert why(report) == ["math_marked_as_decoration"]


def test_reference_to_marked_content_with_no_type_skips_the_page(tmp_path):
    def untyped(p):
        p.Root.StructTreeRoot.K[0].K[0].K = pikepdf.Array([pikepdf.Dictionary(MCID=0, Pg=p.pages[0].obj)])
    report, _ = fixed(tmp_path, edit(tagged_pdf(WORD_STYLE, [("P", [0])]), untyped), tags_readable=False)
    assert why(report) == ["tags_do_not_match"]


SPLIT_CELLS = (b"/TD <</MCID 0>> BDC BT /F1 12 Tf 154.00 602.50 Td (3) Tj ET EMC\n"
               b"/TD <</MCID 1>> BDC 150.00 600.00 8.00 0.75 re f BT /F1 12 Tf 154.00 590.10 Td (8) Tj ET EMC\n")


def test_math_across_two_table_cells_never_moves_the_cells(tmp_path):
    pdf = tagged_pdf(SPLIT_CELLS, [("Table", [("TR", [("TD", [0]), ("TD", [1])])])])
    report, _ = fixed(tmp_path, pdf)
    assert report["formulas_written"] == []
    assert why(report) == ["would_change_a_table_or_list"]


def test_formula_is_never_put_straight_into_a_table_row(tmp_path):
    pdf = tagged_pdf(EAT + FRACTION + CAKE, [("Table", [("TR", [0])])])
    report, _ = fixed(tmp_path, pdf)
    assert why(report) == ["would_change_a_table_or_list"]


def test_math_inside_one_table_cell_is_still_written(tmp_path):
    pdf = tagged_pdf(EAT + FRACTION + CAKE, [("Table", [("TR", [("TD", [0])])])])
    report, path = fixed(tmp_path, pdf)
    assert report["formulas_written"] == ["p1-e1"]
    assert formulas(path)[0]["parent"] == "/TD"


def _stale_span(mcid: int, with_page: bool = True):
    def change(p):
        para = p.Root.StructTreeRoot.K[0].K[0]
        extra = {"Pg": p.pages[0].obj} if with_page else {}
        span = p.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.StructElem, S=pikepdf.Name.Span, P=para, K=mcid,
                                                  **extra))
        para.K = pikepdf.Array([0, span])
    return change


def test_huge_mcid_listed_in_the_tree_skips_the_page_instead_of_growing_the_list(tmp_path):
    pdf = edit(tagged_pdf(WORD_STYLE, [("P", [0])]), _stale_span(3_000_000))
    report, path = fixed(tmp_path, pdf, tags_readable=False)
    assert why(report) == ["tags_do_not_match"]
    assert (tmp_path / "b.pdf").stat().st_size < 50_000


def test_tag_with_no_page_of_its_own_takes_the_page_above_it(tmp_path):
    pdf = edit(tagged_pdf(WORD_STYLE, [("P", [0])]), _stale_span(1, with_page=False))
    report, path = fixed(tmp_path, pdf, tags_readable=False)
    assert report["formulas_written"] == ["p1-e1"]
    assert 1 not in formulas(path)[0]["mcids"]


def test_mcid_used_inside_a_drawn_group_is_not_reused(tmp_path, monkeypatch):
    form = (b"/P <</MCID 1>> BDC BT /F1 12 Tf 72 100 Td (Footer words.) Tj ET EMC\n", [1, 0, 0, 1, 0, 0])
    monkeypatch.setattr(tagged, "make_pdf", lambda c, f: make_pdf(c, f, forms={"/Fm0": form}))
    report, path = fixed(tmp_path, tagged_pdf(WORD_STYLE + b"/Fm0 Do\n", [("P", [0])]))
    assert report["formulas_written"] == ["p1-e1"]
    assert 1 not in formulas(path)[0]["mcids"]


def test_cells_in_their_own_namespace_are_never_moved(tmp_path):
    def namespaced(p):
        ns = p.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Namespace, NS=pikepdf.String("urn:example")))
        row = p.Root.StructTreeRoot.K[0].K[0].K[0]
        for cell in row.K:
            cell.NS = ns
    pdf = edit(tagged_pdf(SPLIT_CELLS, [("Table", [("TR", [("TD", [0]), ("TD", [1])])])]), namespaced)
    report, _ = fixed(tmp_path, pdf, tags_readable=False)
    assert report["formulas_written"] == []
    assert why(report) == ["tag_kind_not_known"]


def test_formula_is_never_put_straight_into_a_contents_entry(tmp_path):
    report, _ = fixed(tmp_path, tagged_pdf(EAT + FRACTION + CAKE, [("TOC", [("TOCI", [0])])]))
    assert why(report) == ["would_change_a_table_or_list"]
