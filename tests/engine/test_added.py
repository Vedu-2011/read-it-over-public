"""fh6 job 050: math a teacher points at, because the app missed it, goes into the PDF as a Formula tag."""
import io

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, DictionaryObject, FloatObject, NameObject, NumberObject, StreamObject)

import engine
from engine import added
from engine.added import look
from engine.dev.compare_pixels import compare as compare_pixels
from engine.dev.reading_order import reading_order
from engine.dev.tag_walk import compare as compare_tags, walk
from engine.dev.verify_fix import same_text
from engine.fix import fix
from engine.glyphs import read_pages

from .pdfmaker import make_pdf
from .test_fix_tagged import WORD_STYLE, formulas, tagged_pdf
from .test_rules import FONTS, frac

LINE = b"BT /F1 12 Tf 72.1 700 Td (The side is 7 + n and the top is 9 + k today.) Tj ET\n"
FIRST = [72 + 12 * 6 - 1, 695, 72 + 17 * 6 + 1, 712]              # "7 + n"
SECOND = [72 + 33 * 6 - 1, 695, 72 + 38 * 6 + 1, 712]             # "9 + k"


def piece(box, words="seven plus n", id="p1-a1", page=1):
    return {"id": id, "page": page, "box": list(box), "words": words}


def seen(pdf, box, readings=(), page=1, **more):
    reader = PdfReader(io.BytesIO(pdf))
    return look(read_pages(pdf)[page - 1], reader.pages[page - 1], reader, box, readings, **more)


def put(tmp_path, pdf, added, readings=(), answers=None):
    """fix() with added pieces, and everything that must hold for every one of them."""
    out, report = fix(pdf, list(readings), answers, added)
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(pdf)
    b.write_bytes(out)
    assert compare_pixels(str(a), str(b))["same"]
    assert same_text(pdf, out)["pages_with_text_changes"] == []
    ids = [p["id"] for p in added]
    assert sorted(report["added_written"] + [s["id"] for s in report["added_skipped"]]) == sorted(ids)   # none is lost
    _, plain = fix(pdf, list(readings), answers)                    # the app's own counts never change
    for key in ("formulas_written", "formulas_skipped", "pages_not_fixed", "pages_already_tagged"):
        assert report[key] == plain[key], key
    if readings:
        assert report["pages_written_into_tags"] == plain["pages_written_into_tags"]
    return out, report, str(b)


def spoken(out, page=1):
    return " ".join(reading_order(out, page)["reading_order"])


def test_without_added_pieces_nothing_changes():
    for pdf in (make_pdf(LINE + frac(100, 600, "3", "8"), FONTS), tagged_pdf(WORD_STYLE, [("P", [0])])):
        readings = engine.read(pdf, "t")
        assert fix(pdf, readings) == fix(pdf, readings, None, None) == fix(pdf, readings, None, [])


def test_missed_math_is_written_in_reading_order(tmp_path):
    pdf = make_pdf(LINE, FONTS)
    out, report, path = put(tmp_path, pdf, [piece(FIRST)])
    assert report["added_written"] == ["p1-a1"] and report["added_skipped"] == []
    assert [f["alt"] for f in formulas(path)] == ["seven plus n"]
    said = spoken(out)
    assert said.index("The side is") < said.index("seven plus n") < said.index("and the top is")


def test_two_pieces_on_one_line(tmp_path):
    out, report, path = put(tmp_path, make_pdf(LINE, FONTS),
                            [piece(SECOND, "nine plus k", "p1-a2"), piece(FIRST)])
    assert sorted(report["added_written"]) == ["p1-a1", "p1-a2"]
    said = spoken(out)
    assert said.index("seven plus n") < said.index("and the top is") < said.index("nine plus k") < said.index("today")


def test_two_pieces_on_one_line_of_a_tagged_page(tmp_path):
    pdf = tagged_pdf(b"/P <</MCID 0>> BDC\n" + LINE + b"EMC\n", [("P", [0])])
    out, report, path = put(tmp_path, pdf, [piece(FIRST), piece(SECOND, "nine plus k", "p1-a2")])
    assert sorted(report["added_written"]) == ["p1-a1", "p1-a2"]
    assert [f["alt"] for f in formulas(path)] == ["seven plus n", "nine plus k"]
    assert compare_tags(walk(str(tmp_path / "a.pdf")), walk(path)) == []


def test_a_tagged_page_keeps_the_apps_own_piece(tmp_path):
    pdf = tagged_pdf(WORD_STYLE, [("P", [0])])
    readings = engine.read(pdf, "t")
    out, report, path = put(tmp_path, pdf, [piece([71, 595, 95, 612], "eat")], readings)
    assert report["formulas_written"] == ["p1-e1"] and report["added_written"] == ["p1-a1"]
    assert [f["alt"] for f in formulas(path)] == ["eat", "three eighths"]


def test_marks_another_formula_holds_are_never_taken_twice(tmp_path):
    pdf = make_pdf(LINE + frac(100, 600, "3", "8"), FONTS)
    readings = engine.read(pdf, "t")
    mine = next(r for r in readings if r["speech"] == "three eighths")
    b = mine["bbox"]
    box = [b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2]
    got = seen(pdf, box, readings)
    assert got["why"] == "already_read"
    assert got["taken"] == [{"id": mine["id"], "words": "three eighths"}]
    _, report, path = put(tmp_path, pdf, [piece(box, "wrong")], readings)
    assert report["added_skipped"] == [{"id": "p1-a1", "why": "already_read"}]
    assert "wrong" not in [f["alt"] for f in formulas(path)]


def test_two_added_pieces_never_share_a_mark(tmp_path):
    pdf = make_pdf(LINE, FONTS)
    first = piece(FIRST)
    assert seen(pdf, FIRST, added=[first])["taken"] == [{"id": "p1-a1", "words": "seven plus n"}]
    _, report, _ = put(tmp_path, pdf, [first, piece(FIRST, "again", "p1-a2")])
    assert report["added_written"] == ["p1-a1"]
    assert report["added_skipped"] == [{"id": "p1-a2", "why": "already_read"}]


def test_a_piece_the_app_could_not_read_gives_its_marks_up(tmp_path):
    pdf = make_pdf(frac(100, 600, "3", "8"), FONTS)
    unsure = [{**r, "status": "cant_tell"} for r in engine.read(pdf, "t")]
    b = unsure[0]["bbox"]
    got = seen(pdf, b, unsure)
    assert got["replaces"] == ["p1-e1"] and got["taken"] == [] and got["guess"] == "three eighths"
    _, report, path = put(tmp_path, pdf, [piece(b, "three out of eight")], unsure)
    assert report["added_written"] == ["p1-a1"]
    assert [f["alt"] for f in formulas(path)] == ["three out of eight"]
    assert seen(pdf, b, unsure, answers={"p1-e1": "yes"})["why"] == "already_read"     # once answered it is taken


def test_the_guess_is_the_apps_own_words_or_nothing():
    pdf = make_pdf(LINE + frac(100, 600, "3", "8"), FONTS)
    assert seen(pdf, FIRST)["guess"] == "seven plus n"
    assert seen(pdf, [95, 585, 115, 615])["guess"] == "three eighths"
    assert seen(pdf, [70, 695, 140, 712])["guess"] is None                             # plain words
    assert seen(pdf, FIRST)["text"] == "7+n"


def test_an_empty_spot_says_so(tmp_path):
    pdf = make_pdf(LINE, FONTS)
    assert seen(pdf, [300, 100, 400, 200])["why"] == "nothing_here"
    _, report, _ = put(tmp_path, pdf, [piece([300, 100, 400, 200]), piece(FIRST, "  ", "p1-a2"),
                                       piece(FIRST, "x", "p9-a1", 9)])
    assert {s["id"]: s["why"] for s in report["added_skipped"]} == {
        "p1-a1": "nothing_here", "p1-a2": "no words", "p9-a1": "nothing_here"}


TRIANGLE = b"q 1 0 0 RG 2 w 200 400 m 300 400 l 250 480 l h S Q\n"


def test_math_drawn_as_shapes_is_wrapped(tmp_path):
    pdf = make_pdf(LINE + TRIANGLE, FONTS)
    got = seen(pdf, [190, 390, 310, 490])
    assert (got["kind"], got["why"], got["guess"]) == ("drawing", None, None)
    _, report, path = put(tmp_path, pdf, [piece([190, 390, 310, 490], "a triangle")])
    assert report["added_written"] == ["p1-a1"]
    assert [f["alt"] for f in formulas(path)] == ["a triangle"]


def test_a_page_with_no_text_at_all(tmp_path):
    _, report, path = put(tmp_path, make_pdf(TRIANGLE, FONTS), [piece([190, 390, 310, 490], "a triangle")])
    assert report["added_written"] == ["p1-a1"]
    assert [f["alt"] for f in formulas(path)] == ["a triangle"]


def test_half_a_drawing_is_refused_with_a_reason(tmp_path):
    pdf = make_pdf(LINE + TRIANGLE, FONTS)
    assert seen(pdf, [190, 390, 250, 440])["why"] == "part_of_a_drawing"
    _, report, path = put(tmp_path, pdf, [piece([190, 390, 250, 440], "half")])
    assert report["added_skipped"] == [{"id": "p1-a1", "why": "part_of_a_drawing"}] and formulas(path) == []


def with_picture(pdf: bytes, place: bytes) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    page = writer.pages[0]
    img = StreamObject()
    img.set_data(bytes([200, 30, 30, 30, 30, 200, 20, 90, 20, 0, 0, 0]))
    for k, v in {"/Type": NameObject("/XObject"), "/Subtype": NameObject("/Image"), "/Width": NumberObject(2),
                 "/Height": NumberObject(2), "/BitsPerComponent": NumberObject(8),
                 "/ColorSpace": NameObject("/DeviceRGB")}.items():
        img[NameObject(k)] = v
    page["/Resources"].get_object()[NameObject("/XObject")] = DictionaryObject(
        {NameObject("/Im1"): writer._add_object(img)})
    s = StreamObject()
    s.set_data(page.get_contents().get_data() + b"\n" + place)
    page[NameObject("/Contents")] = writer._add_object(s)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


PICTURE = b"q 100 0 0 40 200 400 cm /Im1 Do Q\n"


def test_a_picture_is_wrapped_whole_or_not_at_all(tmp_path):
    pdf = with_picture(make_pdf(LINE, FONTS), PICTURE)
    whole, part = [198, 398, 302, 442], [198, 398, 250, 442]
    assert seen(pdf, whole)["kind"] == "drawing" and seen(pdf, whole)["why"] is None
    assert seen(pdf, part)["why"] == "part_of_a_picture"
    _, report, path = put(tmp_path, pdf, [piece(whole, "x squared"), piece(part, "x", "p1-a2")])
    assert report["added_written"] == ["p1-a1"]
    assert report["added_skipped"][0]["id"] == "p1-a2"
    assert [f["alt"] for f in formulas(path)] == ["x squared"]


@pytest.mark.parametrize("tree, why", [
    ([("P", [0]), ("Figure", [1])], None),
    ([("P", [0]), ("Figure", [1], {"Alt": "a photo"})], "tag_has_its_own_words"),
    ([("P", [0, 1])], "part_of_a_drawing"),
    ([("P", [0]), ("TD", [1])], "tag_kind_not_known"),
])
def test_a_picture_on_a_tagged_page_uses_its_own_tag(tmp_path, tree, why):
    pdf = with_picture(tagged_pdf(b"/P <</MCID 0>> BDC\n" + LINE + b"EMC\n", tree),
                       b"/Figure <</MCID 1>> BDC\n" + PICTURE + b"EMC\n")
    box = [198, 398, 302, 442]
    assert seen(pdf, box)["why"] == why
    _, report, path = put(tmp_path, pdf, [piece(box, "x squared")])
    assert report["added_written"] == ([] if why else ["p1-a1"])
    assert [f["alt"] for f in formulas(path)] == ([] if why else ["x squared"])
    assert [s["why"] for s in report["added_skipped"]] == ([why] if why else [])


def test_a_drawn_group_is_wrapped_whole(tmp_path):
    form = {"/X1": (frac(100, 600, "3", "8"), [1, 0, 0, 1, 0, 0])}
    pdf = make_pdf(LINE + b"/X1 Do\n", FONTS, form)
    box = [95, 585, 115, 615]
    assert seen(pdf, box)["why"] is None
    _, report, path = put(tmp_path, pdf, [piece(box, "three eighths")])
    assert report["added_written"] == ["p1-a1"]
    assert [f["alt"] for f in formulas(path)] == ["three eighths"]
    twice = make_pdf(LINE + b"/X1 Do\nq 1 0 0 1 200 0 cm /X1 Do Q\n", FONTS, form)
    assert seen(twice, box)["why"] in ("inside_form_xobject", "part_of_a_picture")
    put(tmp_path, twice, [piece(box, "three eighths")])


@pytest.mark.parametrize("turn", [90, 180, 270])
def test_a_rotated_page(tmp_path, turn):
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf(LINE, FONTS))))
    writer.pages[0].rotate(turn)
    buf = io.BytesIO()
    writer.write(buf)
    out, report, path = put(tmp_path, buf.getvalue(), [piece(FIRST)])
    assert report["added_written"] == ["p1-a1"] and formulas(path)[0]["alt"] == "seven plus n"


def test_a_box_drawn_backwards_is_the_same_box():
    pdf = make_pdf(LINE, FONTS)
    x0, y0, x1, y1 = FIRST
    assert seen(pdf, [x1, y1, x0, y0]) == seen(pdf, FIRST)


def test_the_cached_page_is_not_changed_by_a_fix():
    """The website keeps the pages it has read; a second fix must start from the same page."""
    pdf = make_pdf(LINE + TRIANGLE, FONTS)
    added = [piece([190, 390, 310, 490], "a triangle"), piece(FIRST, id="p1-a2")]
    assert fix(pdf, [], None, added) == fix(pdf, [], None, added)


def test_words_with_odd_characters_round_trip(tmp_path):
    words = 'theta (θ) is "about" 3 \\ 4'
    _, _, path = put(tmp_path, make_pdf(LINE, FONTS), [piece(FIRST, words)])
    assert formulas(path)[0]["alt"] == words


@pytest.mark.parametrize("kind, parts, words", [
    ("fraction", ["3", "4"], "three fourths"),
    ("fraction", ["x", "4"], "x over four"),
    ("fraction", ["x + 1", "2"], "begin fraction x plus one over two end fraction"),
    ("power", ["5", "2"], "five squared"),
    ("power", ["2", "12"], "two to the power of twelve"),
    ("root", ["9"], "square root of nine"),
    ("mixed", ["2", "3", "4"], "two and three fourths"),
    ("fraction", ["3", ""], ""),
    ("fraction", ["3", "\u03c0"], ""),
    ("mixed", ["x", "1", "2"], ""),
    ("fraction", ["3"], ""),
])
def test_shortcuts_use_the_words_the_app_uses(kind, parts, words):
    got = added.phrase(kind, parts)
    assert got.startswith(words) if words else got == ""


def test_the_shortcut_for_a_fraction_follows_the_over_setting():
    assert added.phrase("fraction", ["3", "4"], "over") == "three over four"


def test_a_box_with_plain_words_in_it_lists_its_parts():
    pdf = make_pdf(b"BT /F1 12 Tf 72 700 Td (The sides are 5n and 3k long.) Tj ET\n", FONTS)
    whole = seen(pdf, [60, 690, 400, 715])
    assert [p["text"] for p in whole["parts"]] == ["The", "sides", "are", "5n", "and", "3k", "long."]
    five_n = whole["parts"][3]["bbox"]
    alone = seen(pdf, five_n)
    assert (alone["text"], alone["parts"], alone["why"]) == ("5n", [], None)     # nothing but math: no list


@pytest.mark.parametrize("line", ["7 + n = 12", "sin x + cos y", "4ab - 2xy", "log 100"])
def test_math_alone_has_no_list_of_parts(line):
    pdf = make_pdf(f"BT /F1 12 Tf 72 700 Td ({line}) Tj ET\n".encode(), FONTS)
    assert seen(pdf, [60, 690, 400, 715])["parts"] == []


def test_a_standard_font_with_no_width_list_is_measured_like_a_viewer_prints_it(tmp_path):
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica"), NameObject("/Encoding"): NameObject("/WinAnsiEncoding")})
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    s = StreamObject()
    s.set_data(b"BT /F1 15 Tf 60 490 Td (2.  The sides are 5n and 3k long.) Tj ET\n")
    page[NameObject("/Contents")] = writer._add_object(s)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    buf = io.BytesIO()
    writer.write(buf)
    pdf = buf.getvalue()
    # where Helvetica 15 really prints "5n": 7.73 em after the start (its published widths), 1.112 em wide
    left = 60 + 15 * (556 + 278 + 278 * 2 + 611 + 556 * 2 + 278 + 500 + 222 + 556 * 2 + 500 + 278 + 556 + 333 + 556 + 278) / 1000
    box = [left - 1, 485, left + 15 * 1.112 + 1, 506]
    under = seen(pdf, box)
    assert under["text"] == "5n" and under["bbox"][0] == pytest.approx(left, abs=0.01)
    reader = PdfReader(io.BytesIO(pdf))
    look(read_pages(pdf)[0], reader.pages[0], reader, box)
    assert "/Widths" not in reader.pages[0]["/Resources"]["/Font"]["/F1"]           # the file is left as it was
    out, _, path = put(tmp_path, pdf, [piece(box, "five n")])
    assert " ".join(spoken(out).split()) == "2. The sides are [math] five n and 3k long."
    assert "/Widths" not in PdfReader(io.BytesIO(out)).pages[0]["/Resources"]["/Font"]["/F1"]


# ------------------------------------------------------------------ a piece keeps its own marks and no others

def kept(pdf, box, words, id, added=(), readings=(), **more):
    """A piece as the site makes it: looked at first, then kept with the marks it took."""
    got = seen(pdf, box, readings, added=list(added), **more)
    return {**piece(box, words, id), "holds": got["holds"]}, got


def test_a_piece_never_grows_when_the_one_beside_it_is_removed(tmp_path):
    pdf = make_pdf(LINE, FONTS)
    wide = [FIRST[0] - 3 * 6, FIRST[1], FIRST[2], FIRST[3]]              # "is 7 + n"
    a, _ = kept(pdf, FIRST, "seven plus n", "p1-a1")
    b, got = kept(pdf, wide, "is", "p1-a2", added=[a])
    assert got["text"] == "is" and [t["id"] for t in got["taken"]] == ["p1-a1"]
    for added in ([a, b], [b, a], [b]):                                  # any order, and with the first one gone
        out, report, path = put(tmp_path, pdf, added)
        assert sorted(report["added_written"]) == sorted(p["id"] for p in added)
        (mcid,), = tag_of(out, "is")
        assert "".join(g.ch for g in read_pages(out)[0].glyphs if g.mcid == mcid).strip() == "is"
    assert seen(pdf, FIRST, added=[b])["text"] == "7+n"                  # changing the first one still finds its marks


def test_a_piece_whose_marks_got_other_words_is_left_out_with_a_reason(tmp_path):
    pdf = make_pdf(LINE, FONTS)
    a, _ = kept(pdf, FIRST, "seven plus n", "p1-a1")
    b, _ = kept(pdf, FIRST, "7 more than n", "p1-a2")
    _, report, _ = put(tmp_path, pdf, [a, b])
    assert report["added_written"] == ["p1-a1"]
    assert report["added_skipped"] == [{"id": "p1-a2", "why": "already_read"}]


@pytest.mark.parametrize("place", [TRIANGLE, PICTURE])
@pytest.mark.parametrize("tagged", [False, True])
def test_one_drawing_never_gets_two_sets_of_words(tmp_path, place, tagged):
    if tagged:
        pdf = with_picture(tagged_pdf(b"/P <</MCID 0>> BDC\n" + LINE + b"EMC\n", [("P", [0]), ("Figure", [1])]),
                           b"/Figure <</MCID 1>> BDC\n" + place + b"EMC\n")
    else:
        pdf = with_picture(make_pdf(LINE, FONTS), place)
    box = [190, 390, 310, 490]
    a, got = kept(pdf, box, "one", "p1-a1")
    assert got["why"] is None
    again = seen(pdf, box, added=[a])
    assert again["why"] == "already_read" and again["taken"] == [{"id": "p1-a1", "words": "one"}]
    _, report, path = put(tmp_path, pdf, [a, piece(box, "two", "p1-a2")])
    assert report["added_skipped"] == [{"id": "p1-a2", "why": "already_read"}]
    assert [f["alt"] for f in formulas(path)] == ["one"]


def tag_of(out, words):
    """The marks a tag with these words holds."""
    found = []

    def go(tag):
        tag = tag.get_object()
        if not hasattr(tag, "get"):
            return
        kids = tag.get("/K")
        kids = kids.get_object() if kids is not None else []
        kids = kids if isinstance(kids, list) else [kids]
        if tag.get("/Alt") == words:
            found.append([int(k) for k in kids])
        for kid in kids:
            go(kid)

    go(PdfReader(io.BytesIO(out)).trailer["/Root"]["/StructTreeRoot"])
    return found


@pytest.mark.parametrize("low", [False, True])
def test_words_go_to_the_right_picture_after_text_was_cut_on_the_same_page(tmp_path, low):
    def figure(mcid, y):
        return b"/Figure <</MCID %d>> BDC\nq 100 0 0 40 200 %d cm /Im1 Do Q\nEMC\n" % (mcid, y)
    pdf = with_picture(tagged_pdf(b"/P <</MCID 0>> BDC\n" + LINE + b"EMC\n", [("P", [0]), ("Figure", [1]), ("Figure", [2])]),
                       figure(1, 400) + figure(2, 300))
    y = 300 if low else 400
    out, report, _ = put(tmp_path, pdf, [piece(FIRST), piece([198, y - 2, 302, y + 42], "this picture", "p1-a2")])
    assert sorted(report["added_written"]) == ["p1-a1", "p1-a2"]
    assert tag_of(out, "this picture") == [[2 if low else 1]]


def test_a_piece_the_app_could_not_read_stays_until_all_its_marks_have_words():
    pdf = make_pdf(LINE, FONTS)
    page = read_pages(pdf)[0]
    marks = [g for g in page.glyphs if FIRST[0] < g.bbox[0] < FIRST[2] and g.ch.strip()]
    unsure = {"id": "p1-e1", "page": 1, "status": "cant_tell", "speech": None, "why": "low_confidence", "bbox": FIRST,
              "tree": {"t": "row", "c": []}, "glyphs": [g.to_contract() for g in marks]}
    one = [FIRST[0], FIRST[1], FIRST[0] + 7, FIRST[3]]
    a, got = kept(pdf, one, "seven", "p1-a1", readings=[unsure])
    assert got["text"] == "7" and got["replaces"] == []
    rest = seen(pdf, [one[2], *FIRST[1:]], [unsure], added=[a])
    assert rest["text"] == "+n" and rest["replaces"] == ["p1-e1"]


# ------------------------------------------------------------------ where a drawing is read

def order(out, words):
    """The page's tags in reading order: the text of each piece of text, and `words` for the added one."""
    page = PdfReader(io.BytesIO(out)).pages[0]
    said, texts = [], {}
    for g in read_pages(out)[0].glyphs:
        texts[g.mcid] = texts.get(g.mcid, "") + (g.ch or "")

    def go(tag):
        kid = tag.get_object()
        if isinstance(kid, int):
            said.append(texts.get(int(kid), "").strip())
        elif kid.get("/Alt"):
            said.append(str(kid["/Alt"]))
        else:
            kids = kid["/K"].get_object()
            for k in kids if isinstance(kids, list) else [kids]:
                go(k)

    assert "/StructParents" in page
    go(PdfReader(io.BytesIO(out)).trailer["/Root"]["/StructTreeRoot"])
    return [s for s in said if s]


def text(x, y, words):
    return b"BT /F1 12 Tf %d %d Td (%s) Tj ET\n" % (x, y, words)


TOP, LOW = text(72, 700, b"First line"), text(72, 300, b"Last line")


@pytest.mark.parametrize("content, expected", [
    (TOP + LOW + TRIANGLE, ["First line", "a triangle", "Last line"]),                # drawn last, as most files do
    (TRIANGLE + TOP + LOW, ["First line", "a triangle", "Last line"]),                # drawn first
    (TOP + text(72, 430, b"Name it:") + LOW + TRIANGLE, ["First line", "Name it:", "a triangle", "Last line"]),   # beside it
    (LOW + TRIANGLE, ["Last line", "a triangle"]),                                    # no text above: after the first line
])
def test_a_drawing_is_read_where_it_stands_on_the_page(tmp_path, content, expected):
    out, report, _ = put(tmp_path, make_pdf(content, FONTS), [piece([190, 390, 310, 490], "a triangle")])
    assert report["added_written"] == ["p1-a1"]
    assert order(out, "a triangle") == expected


def test_a_box_that_touches_the_next_word_leaves_its_letters_alone(tmp_path):
    pdf = make_pdf(LINE, FONTS)
    a_bit_wide = [SECOND[0], SECOND[1], 72 + 40 * 6 + 1, SECOND[3]]                  # "9 + k t" of "9 + k today"
    got = seen(pdf, a_bit_wide)
    assert got["text"] == "9+k" and got["parts"] == []
    out, _, _ = put(tmp_path, pdf, [piece(a_bit_wide, "nine plus k")])
    said = spoken(out)
    assert said.index("nine plus k") < said.index("today")


@pytest.mark.parametrize("first, last, text", [
    (39, 44, "today"),                  # a whole word was asked for
    (39, 42, "tod"),                    # more than half of it
    (39, 40, "t"),                      # there is nothing else in the box
])
def test_letters_of_a_word_stay_when_they_are_what_was_boxed(first, last, text):
    assert seen(make_pdf(LINE, FONTS), [72 + first * 6 - 1, 695, 72 + last * 6 + 1, 712])["text"] == text


def test_two_letters_side_by_side_are_math_not_a_word():
    pdf = make_pdf(b"BT /F1 12 Tf 72 700 Td (Find 2xy now) Tj ET", FONTS)
    assert seen(pdf, [72 + 30 - 1, 695, 72 + 42 + 1, 712])["text"] == "2x"


def with_gap(gap: int, *words: bytes) -> bytes:
    """Words set apart by moving, with no space letters in the file."""
    return make_pdf(b"BT /F1 12 Tf 72 700 Td [" + (b" -%d " % gap).join(b"(%s)" % w for w in words) + b"] TJ ET\n", FONTS)


@pytest.mark.parametrize("gap", [170, 220, 240, 333])
def test_a_variable_right_after_a_word_is_never_left_out(gap):
    pdf, x = with_gap(gap, b"Find", b"x+2=5"), 72 + 4 * 6 + gap * .012
    assert seen(pdf, [x - 1, 695, x + 31, 712])["text"] == "x+2=5"
    pdf, x = with_gap(gap, b"y=2sin", b"x+1"), 72 + 6 * 6 + gap * .012
    assert seen(pdf, [x - 1, 695, x + 19, 712])["text"] == "x+1"


@pytest.mark.parametrize("line, first, last, text", [
    (b"V = lwh + 3", 6, 11, "h+3"),                  # variables side by side
    (b"V = abc + 3", 6, 11, "c+3"),                  # and when they look like a word
    (b"Find 3abc now", 5, 7, "3a"),
])
def test_letters_that_go_with_the_math_are_never_left_out(line, first, last, text):
    got = seen(make_pdf(b"BT /F1 12 Tf 72 700 Td (" + line + b") Tj ET", FONTS), [72 + first * 6 - 1, 695, 72 + last * 6 + 1, 712])
    assert got["text"] == text and got["left"] == []


def test_letters_under_each_other_are_not_a_word():
    pdf = make_pdf(b"BT /F1 12 Tf 72 700 Td (3a) Tj 6 -13 Td (r) Tj 0 -13 Td (e) Tj ET", FONTS)
    assert seen(pdf, [71, 698, 85, 712])["text"] == "3a"


def test_look_names_the_word_whose_letters_it_left_out():
    assert seen(make_pdf(LINE, FONTS), [SECOND[0], SECOND[1], 72 + 40 * 6 + 1, SECOND[3]])["left"] == ["today"]
    assert seen(make_pdf(LINE, FONTS), SECOND)["left"] == []


SIDES = b"q 2 w 200 400 m 300 400 l S 300 400 m 250 480 l S 250 480 m 200 400 l S Q\n"


def test_the_whole_never_takes_something_else_along():
    one_side = seen(make_pdf(LINE + SIDES, FONTS), [262, 420, 310, 470])
    assert one_side["why"] == "part_of_a_drawing" and one_side["whole"] is None
    on_top = with_picture(make_pdf(LINE, FONTS), PICTURE + b"q 30 0 0 20 260 410 cm /Im1 Do Q\n")
    assert seen(on_top, [198, 398, 240, 442])["whole"] is None
    group = {"/Fm0": (b"q 2 w 200 400 m 300 400 l 250 480 l h S Q", [1, 0, 0, 1, 0, 0])}      # its frame is the whole page
    other = TRIANGLE.replace(b"200", b"400").replace(b"300", b"500").replace(b"250", b"450")
    pdf = make_pdf(LINE + other + b"q /Fm0 Do Q\n", FONTS, group)
    whole = seen(pdf, [190, 390, 250, 440])["whole"]
    assert whole and whole[2] < 310 and len(seen(pdf, whole)["holds"]["groups"]) == 1 and seen(pdf, whole)["holds"]["lines"] == []


@pytest.mark.parametrize("content, box", [
    (LINE + b"/Artifact BMC\n" + TRIANGLE + b"EMC\n", [190, 390, 310, 490]),
    (LINE + b"/Artifact BMC\n" + TRIANGLE + b"EMC\n", [190, 390, 250, 440]),
    (b"/Artifact BMC\n" + LINE + b"EMC\n", SECOND),
])
def test_what_the_file_calls_decoration_is_said_before_saving_not_after(tmp_path, content, box):
    pdf = make_pdf(content, FONTS)
    got = seen(pdf, box)
    assert got["why"] and got["whole"] is None
    _, report, _ = put(tmp_path, pdf, [piece(box, "x squared")])
    assert report["added_written"] == [] and [s["why"] for s in report["added_skipped"]] == [got["why"]]


def test_a_part_of_a_picture_or_drawing_offers_the_whole_of_it(tmp_path):
    picture, drawing = with_picture(make_pdf(LINE, FONTS), PICTURE), make_pdf(LINE + TRIANGLE, FONTS)
    for pdf, part in ((picture, [198, 398, 250, 442]), (drawing, [190, 390, 250, 440])):
        whole = seen(pdf, part)["whole"]
        assert whole and seen(pdf, whole)["why"] is None and seen(pdf, whole)["whole"] is None
        _, report, path = put(tmp_path, pdf, [piece(whole, "x squared")])
        assert report["added_written"] == ["p1-a1"] and [f["alt"] for f in formulas(path)] == ["x squared"]


def test_the_whole_is_not_offered_when_it_cannot_have_words():
    pdf, part = with_picture(make_pdf(LINE, FONTS), PICTURE), [198, 398, 250, 442]
    assert seen(pdf, part, added=[piece([198, 398, 302, 442], "x squared", "p1-a9")])["whole"] is None    # it has words
    own = with_picture(tagged_pdf(b"/P <</MCID 0>> BDC\n" + LINE + b"EMC\n", [("P", [0]), ("Figure", [1], {"Alt": "a photo"})]),
                       b"/Figure <</MCID 1>> BDC\n" + PICTURE + b"EMC\n")
    got = seen(own, part)
    assert got["why"] and got["whole"] is None                                      # the file has its own words for it
    beside = with_picture(make_pdf(LINE, FONTS), PICTURE + b"q 100 0 0 40 320 400 cm /Im1 Do Q\n")
    assert seen(beside, [250, 398, 350, 442])["whole"] is None                      # parts of two pictures: which one?
