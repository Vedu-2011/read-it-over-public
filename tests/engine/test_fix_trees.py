"""engine.fix() on PDFs whose structure is odd but legal (found by a review on Dec 22, 2026).

Each test builds a small PDF with one fraction, gives it an unusual tree or content layout, fixes it,
and checks that the fix does not crash and writes a valid tree.
"""
import io

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, BooleanObject, ContentStream, DictionaryObject, NameObject, NumberObject

import engine
from engine.dev.compare_pixels import compare
from engine.dev.verify_fix import formulas_on_page, same_text
from engine.fix import fix

from .pdfmaker import _stream, make_pdf, simple_font
from .test_rules import FONTS, frac

WORDS = b"BT /F1 12 Tf 72 700 Td (Shade this part.) Tj ET\n"
FRACTION = frac(100, 600, "3", "8")


def _name(value):
    return NameObject(value)


def _num(value):
    return NumberObject(value)


def _base() -> bytes:
    return make_pdf(WORDS + FRACTION, FONTS)


def _with(mutate) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(_base())))
    mutate(writer)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _fix(pdf: bytes):
    out, report = fix(pdf, engine.read(pdf, "test"), {})
    return out, report, PdfReader(io.BytesIO(out))


def _root(writer, **entries):
    tree = DictionaryObject({_name("/Type"): _name("/StructTreeRoot")})
    for key, value in entries.items():
        tree[_name("/" + key)] = value
    return tree


def _marked_content(page):
    """(mcids in order, deepest BDC nesting) for one page."""
    ops = ContentStream(page.get_contents(), page.pdf).operations
    depth = deepest = 0
    mcids = []
    for operands, op in ops:
        if op in (b"BDC", b"BMC"):
            depth += 1
            deepest = max(deepest, depth)
            if op == b"BDC" and isinstance(operands[1], dict) and "/MCID" in operands[1]:
                mcids.append(int(operands[1]["/MCID"]))
        elif op == b"EMC":
            depth -= 1
    return mcids, deepest


def test_two_pages_sharing_one_stream_get_their_own_marks(tmp_path):
    writer = PdfWriter()
    font = simple_font(writer, width=500)
    resources = DictionaryObject({_name("/Font"): DictionaryObject({_name("/F1"): font})})
    shared = _stream(writer, WORDS + FRACTION)
    for _ in range(2):
        page = writer.add_blank_page(612, 792)
        page[_name("/Resources")] = resources
        page[_name("/Contents")] = shared
    buf = io.BytesIO()
    writer.write(buf)
    pdf = buf.getvalue()

    out, report, reader = _fix(pdf)

    assert report["formulas_written"] == ["p1-e1", "p2-e1"]
    for page in reader.pages:
        mcids, deepest = _marked_content(page)
        assert mcids == sorted(set(mcids)) and deepest == 2   # no repeated MCIDs; only the words' own Span is inside
    assert reader.pages[0].raw_get("/Contents") != reader.pages[1].raw_get("/Contents")
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    assert compare(str(a), str(b))["same"]
    assert same_text(pdf, out)["pages_with_text_changes"] == []


def test_tree_without_parent_tree_does_not_crash(tmp_path):
    def no_parent_tree(w):
        w._root_object[_name("/StructTreeRoot")] = w._add_object(_root(w))

    def empty_parent_tree(w):
        w._root_object[_name("/StructTreeRoot")] = w._add_object(_root(w, ParentTree=w._add_object(DictionaryObject())))

    for mutate in (no_parent_tree, empty_parent_tree):
        out, report, reader = _fix(_with(mutate))
        assert report["formulas_written"] == ["p1-e1"]
        tree = reader.trailer["/Root"]["/StructTreeRoot"]
        nums = tree["/ParentTree"]["/Nums"]
        assert reader.pages[0]["/StructParents"] in list(nums[::2])
        b = tmp_path / "b.pdf"
        b.write_bytes(out)
        assert formulas_on_page(str(b), 1)[0]["alt"] == "three eighths"


def test_parent_tree_with_kids_and_a_gap_stays_sorted():
    def kids_with_gap(w):
        leaves = [w._add_object(DictionaryObject({
            _name("/Limits"): ArrayObject([_num(k), _num(k)]),
            _name("/Nums"): ArrayObject([_num(k), ArrayObject()]),
        })) for k in (0, 2)]
        parent_tree = w._add_object(DictionaryObject({_name("/Kids"): ArrayObject(leaves)}))
        w._root_object[_name("/StructTreeRoot")] = w._add_object(_root(w, ParentTree=parent_tree))

    _, _, reader = _fix(_with(kids_with_gap))

    tree = reader.trailer["/Root"]["/StructTreeRoot"]
    limits = [list(kid.get_object()["/Limits"]) for kid in tree["/ParentTree"]["/Kids"]]
    assert limits == sorted(limits) and limits[-1] == [3, 3]
    assert reader.pages[0]["/StructParents"] == 3
    assert tree["/ParentTreeNextKey"] == 4


def test_indirect_kids_array_keeps_the_old_children():
    def indirect_k(w):
        root = w._add_object(_root(w, ParentTree=w._add_object(DictionaryObject({_name("/Nums"): ArrayObject()})),
                                   ParentTreeNextKey=_num(0)))
        old = w._add_object(DictionaryObject({_name("/Type"): _name("/StructElem"), _name("/S"): _name("/P"),
                                              _name("/P"): root, _name("/K"): ArrayObject()}))
        root.get_object()[_name("/K")] = w._add_object(ArrayObject([old]))
        w._root_object[_name("/StructTreeRoot")] = root

    _, report, reader = _fix(_with(indirect_k))

    assert report["formulas_written"] == ["p1-e1"]
    kids = reader.trailer["/Root"]["/StructTreeRoot"]["/K"].get_object()
    roles = [kid.get_object()["/S"] for kid in kids]
    assert all(isinstance(kid.get_object(), DictionaryObject) for kid in kids)
    assert roles[0] == "/P" and len(roles) == 2          # the old P is still there, then the new page's element


def test_marked_false_becomes_true():
    def marked_false(w):
        w._root_object[_name("/MarkInfo")] = DictionaryObject({_name("/Marked"): BooleanObject(False)})

    _, report, reader = _fix(_with(marked_false))

    assert report["formulas_written"] == ["p1-e1"]
    assert reader.trailer["/Root"]["/MarkInfo"]["/Marked"] == True  # noqa: E712 (pypdf BooleanObject)


def test_direct_tree_root_is_updated_in_place(tmp_path):
    def direct_root(w):
        w._root_object[_name("/StructTreeRoot")] = _root(
            w, ParentTree=DictionaryObject({_name("/Nums"): ArrayObject()}), ParentTreeNextKey=_num(0))

    out, report, reader = _fix(_with(direct_root))

    assert report["formulas_written"] == ["p1-e1"]
    tree = reader.trailer["/Root"]["/StructTreeRoot"]
    assert tree["/ParentTreeNextKey"] == 1 and "/K" in tree
    b = tmp_path / "b.pdf"
    b.write_bytes(out)
    assert formulas_on_page(str(b), 1)[0]["alt"] == "three eighths"
