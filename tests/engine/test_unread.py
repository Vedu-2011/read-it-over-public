"""The check beside the engine that says where a page has math with no letters in it (web/public/py/unread.py).
drawn.pdf is made up: web/tests/fixtures/make_drawn.py."""
import dataclasses
import io
import sys
import tracemalloc
import zlib
from pathlib import Path

import numpy as np
import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, BooleanObject, DecodedStreamObject, DictionaryObject, EncodedStreamObject, FloatObject, NameObject, NumberObject, TextStringObject

import engine
from engine.added import look
from engine.glyphs import read_page

WEB = Path(__file__).resolve().parents[2] / "web"
sys.path.insert(0, str(WEB / "public" / "py"))
import unread  # noqa: E402
from unread import unread_spots  # noqa: E402

DRAWN = (WEB / "tests" / "fixtures" / "drawn.pdf").read_bytes()


def spots(data: bytes, n: int) -> list[dict]:
    reader = PdfReader(io.BytesIO(data))
    page = reader.pages[n - 1]
    return unread_spots(read_page(reader, page, n), page, engine.read(data, pages=[n]))


def test_drawn_math_is_found_top_to_bottom():
    found = spots(DRAWN, 1)
    assert [s["kind"] for s in found] == ["drawn"] * 4
    assert [s["bbox"][3] for s in found] == sorted((s["bbox"][3] for s in found), reverse=True)


def test_a_typed_fraction_is_never_a_spot():
    read = engine.read(DRAWN, pages=[1])
    assert read, "the page has one typed fraction the reader reads"
    for r in read:
        x, y = (r["bbox"][0] + r["bbox"][2]) / 2, (r["bbox"][1] + r["bbox"][3]) / 2
        assert not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in (s["bbox"] for s in spots(DRAWN, 1)))


def test_a_small_picture_of_writing_is_found_and_a_colored_logo_is_not():
    assert [s["kind"] for s in spots(DRAWN, 2)] == ["picture"]


def test_bullets_rules_and_answer_lines_are_quiet():
    assert spots(DRAWN, 3) == []


def test_a_turned_page():
    assert len(spots(DRAWN, 4)) == 1


@pytest.mark.parametrize("name", ["cover", "mixed", "crowded"])
def test_pages_without_drawn_math_are_quiet(name):
    data = (WEB / "tests" / "fixtures" / f"{name}.pdf").read_bytes()
    assert [n for n in range(1, len(PdfReader(io.BytesIO(data)).pages) + 1) if spots(data, n)] == []


@pytest.mark.parametrize("n", [1, 2, 4])
def test_words_can_be_wrapped_around_every_spot(n):
    """What the site does next: a box a little bigger than the spot, and the engine can put words there."""
    reader = PdfReader(io.BytesIO(DRAWN))
    page = reader.pages[n - 1]
    for s in spots(DRAWN, n):
        x0, y0, x1, y1 = s["bbox"]
        under = look(read_page(reader, page, n), page, reader, [x0 - 3, y0 - 3, x1 + 3, y1 + 3], [], {}, [], "teacher")
        assert under["why"] is None, s


def tagged(words: str | None) -> bytes:
    """Page 1 again, with one tag of its own over its first drawn number."""
    x0, y0, x1, y1 = spots(DRAWN, 1)[0]["bbox"]
    w = PdfWriter(clone_from=io.BytesIO(DRAWN))
    page = w.pages[0]
    page[NameObject("/StructParents")] = NumberObject(0)
    root = DictionaryObject({NameObject("/Type"): NameObject("/StructTreeRoot")})
    root_ref = w._add_object(root)
    tag = DictionaryObject({
        NameObject("/S"): NameObject("/Figure"), NameObject("/P"): root_ref,
        NameObject("/A"): DictionaryObject({NameObject("/O"): NameObject("/Layout"),
                                            NameObject("/BBox"): ArrayObject([FloatObject(v) for v in (x0, y0, x1, y1)])}),
    })
    if words is not None:
        tag[NameObject("/Alt")] = TextStringObject(words)
    ref = w._add_object(tag)
    root[NameObject("/K")] = ArrayObject([ref])
    root[NameObject("/ParentTree")] = DictionaryObject({NameObject("/Nums"): ArrayObject([NumberObject(0), ArrayObject([ref])])})
    w._root_object[NameObject("/StructTreeRoot")] = root_ref
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


@pytest.mark.parametrize("words, left", [("two and one fourth", 3), ("\\tfrac{9}{4}", 4), ("", 4), (None, 4)])
def test_a_drawing_the_file_has_words_for_is_not_a_spot(words, left):
    assert len(spots(tagged(words), 1)) == left


def test_a_broken_tag_tree_hides_nothing():
    w = PdfWriter(clone_from=io.BytesIO(DRAWN))
    w.pages[0][NameObject("/StructParents")] = NumberObject(7)
    w._root_object[NameObject("/StructTreeRoot")] = DictionaryObject({NameObject("/ParentTree"): NumberObject(3)})
    out = io.BytesIO()
    w.write(out)
    assert len(spots(out.getvalue(), 1)) == 4


def test_a_drawn_fraction_inside_a_bigger_drawing_is_found_and_only_the_web_copy_can_take_it():
    data = (WEB / "tests" / "fixtures" / "drawn-stuck.pdf").read_bytes()
    found = spots(data, 1)
    assert [s["kind"] for s in found] == ["drawn"]
    x0, y0, x1, y1 = found[0]["bbox"]
    reader = PdfReader(io.BytesIO(data))
    page = reader.pages[0]
    assert look(read_page(reader, page, 1), page, reader, [x0 - 3, y0 - 3, x1 + 3, y1 + 3])["why"]


def moved(n: int, dx: float, dy: float) -> bytes:
    """A page of drawn.pdf with everything on it moved."""
    w = PdfWriter(clone_from=io.BytesIO(DRAWN))
    w.pages[n - 1].add_transformation((1, 0, 0, 1, dx, dy))
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def test_a_turned_page_has_its_top_and_bottom_at_the_sides():
    x0, y0, x1, y1 = spots(DRAWN, 4)[0]["bbox"]
    _, _, right, top = PdfReader(io.BytesIO(DRAWN)).pages[3].mediabox
    assert len(spots(moved(4, 0, 30 - y0), 4)) == 1, "near its left or right side: a margin, not a page number"
    assert len(spots(moved(4, 0, float(top) - 30 - y1), 4)) == 1
    assert spots(moved(4, 20 - x0, 0), 4) == [], "at its top or bottom: a page number or a logo"
    assert spots(moved(4, float(right) - 20 - x1, 0), 4) == []


def test_a_small_picture_that_unpacks_to_far_more_than_it_says_is_never_unpacked():
    reader = PdfReader(io.BytesIO(DRAWN))
    page = reader.pages[1]
    read = read_page(reader, page, 2)
    pictures = [x.get_object() for x in page["/Resources"]["/XObject"].values()]
    for x in pictures:
        x._data = zlib.compress(bytes(20_000_000))
    assert unread_spots(read, page) == []
    assert all(x.decoded_self is None for x in pictures), "pypdf keeps what it unpacks"


GLYPHS = ["11100100101", "00101100101", "01100100111", "00100100001", "11101110001"]      # 3 1 4, in blocks


def logo() -> EncodedStreamObject:
    y, x = np.mgrid[:400, :400]
    px = np.full((400, 400, 3), 255)
    px[(x - 200) ** 2 + (y - 200) ** 2 < 190 ** 2] = (30, 90, 200)
    px[abs(x - y) < 40] = (240, 170, 20)
    rows = np.hstack([np.full((400, 1), 1), np.diff(px, axis=1, prepend=0).reshape(400, -1)]).astype(np.uint8)
    name, out = NameObject, EncodedStreamObject()
    out._data = zlib.compress(rows.tobytes())
    out.update({name("/Type"): name("/XObject"), name("/Subtype"): name("/Image"), name("/Width"): NumberObject(400), name("/Height"): NumberObject(400),
                name("/BitsPerComponent"): NumberObject(8), name("/ColorSpace"): name("/DeviceRGB"), name("/Filter"): name("/FlateDecode"),
                name("/DecodeParms"): DictionaryObject({name("/Predictor"): NumberObject(15), name("/Colors"): NumberObject(3),
                                                        name("/Columns"): NumberObject(400)})})
    return out


def with_pictures(many: int, by: int, packed: int | None, more: dict | None = None, logos: tuple = ()) -> bytes:
    """A page with `many` pictures of the same marks, `by` pixels a block. packed: the PNG row kind, None for plain rows.
    logos: where on the page a big round logo in blue and orange is drawn, before the others."""
    small = np.array([[int(c) for c in row] for row in ["0" * 11] * 2 + GLYPHS + ["0" * 11] * 2])
    small = np.pad(small, ((0, 0), (3, 3)))
    px = (255 * (1 - np.kron(small, np.ones((by, by), int)))).astype(np.uint8)
    h, w = px.shape
    if packed is None:
        rows = px.tobytes()
    else:                                                # white paper and flat strokes: from the left is right for 1 and 4
        left = np.diff(px.astype(int), axis=1, prepend=0) if packed == 1 else np.diff(px.astype(int), axis=0, prepend=0) if packed == 2 else np.zeros_like(px, dtype=int)
        rows = np.hstack([np.full((h, 1), packed), left]).astype(np.uint8).tobytes()
    out = PdfWriter()
    page = out.add_blank_page(612, 792)
    name = NameObject
    font = DictionaryObject({name("/Type"): name("/Font"), name("/Subtype"): name("/Type1"), name("/BaseFont"): name("/Helvetica")})
    objects, body = DictionaryObject(), "BT /F1 14 Tf 72 720 Td (Solve each one) Tj ET\n"
    for k, (left, low) in enumerate(logos):
        objects[name(f"/L{k}")] = out._add_object(logo())
        body += f"q 40 0 0 40 {left} {low} cm /L{k} Do Q\n"
    for k in range(many):
        x = EncodedStreamObject()
        x._data = zlib.compress(rows)
        x.update({name("/Type"): name("/XObject"), name("/Subtype"): name("/Image"), name("/Width"): NumberObject(w), name("/Height"): NumberObject(h),
                  name("/BitsPerComponent"): NumberObject(8), name("/ColorSpace"): name("/DeviceGray"), name("/Filter"): name("/FlateDecode")})
        if packed is not None:
            x[name("/DecodeParms")] = DictionaryObject({name("/Predictor"): NumberObject(15), name("/Columns"): NumberObject(w)})
        for key, value in (more or {}).items():
            x[name(key)] = value
        objects[name(f"/I{k}")] = out._add_object(x)
        body += f"q 90 0 0 30 {72 + k % 4 * 120} {640 - k // 4 * 45} cm /I{k} Do Q\n"
    draw = DecodedStreamObject()
    draw.set_data(body.encode())
    page[name("/Contents")] = out._add_object(draw)
    page[name("/Resources")] = DictionaryObject({name("/Font"): DictionaryObject({name("/F1"): font}), name("/XObject"): objects})
    held = io.BytesIO()
    out.write(held)
    return held.getvalue()


@pytest.mark.parametrize("packed", [None, 1])
def test_a_picture_is_found_however_its_rows_are_packed(packed):
    assert [s["kind"] for s in spots(with_pictures(2, 6, packed), 1)] == ["picture"] * 2


def test_a_picture_that_says_it_is_not_a_mask_is_read_as_a_picture():
    assert len(spots(with_pictures(1, 6, None, {"/ImageMask": BooleanObject(False)}), 1)) == 1


def test_a_page_of_slowly_packed_pictures_counts_them_all_and_opens_only_some(monkeypatch):
    """pypdf puts these back byte by byte: 24 big ones took 9 seconds in a browser. The rest get a rough look."""
    opened = []
    look_at = unread._is_writing
    monkeypatch.setattr(unread, "_is_writing", lambda grey: opened.append(1) or look_at(grey))
    data = with_pictures(24, 24, 1)
    assert len(spots(data, 1)) == 24
    assert 1 < len(opened) < 24
    opened.clear()
    assert len(spots(with_pictures(24, 6, 1), 1)) == len(opened) == 24, "small ones are all opened"


@pytest.mark.parametrize("logos", [[(500, 660)], [(500, 745)], [(72 + 60 * k, 200) for k in range(6)]], ids=["one", "in the top edge", "six"])
@pytest.mark.parametrize("many", [0, 3, 16])
def test_a_logo_is_not_counted_and_hides_no_math(logos, many):
    assert len(spots(with_pictures(many, 24, 1, logos=logos), 1)) == many


@pytest.mark.parametrize("packed", [None, 1, 2])
def test_the_rough_look_tells_math_from_a_logo(packed, monkeypatch):
    monkeypatch.setattr(unread, "PIC_WORK", 0)           # nothing is opened
    assert len(spots(with_pictures(4, 6, packed, logos=[(72 + 60 * k, 200) for k in range(3)]), 1)) == 4


@pytest.mark.parametrize("writing", [True, False])
def test_a_picture_i_had_no_time_for_goes_by_the_ones_of_its_shape(writing, monkeypatch):
    """A sheet of upright fractions: the rough look can miss the bar. Or a sheet of number lines: it can take the ticks for letters."""
    monkeypatch.setattr(unread, "_seems_writing", lambda xo: not writing)
    monkeypatch.setattr(unread, "_is_writing", lambda grey: writing)
    assert len(spots(with_pictures(24, 24, 1, logos=[]), 1)) == 24 * writing


def test_a_see_through_picture_that_was_begun_is_finished(monkeypatch):
    """Its own mask is a second picture. The first one used up the work, the mask was refused, and the page said nothing."""
    monkeypatch.setattr(unread, "PIC_WORK", 1)
    reader = PdfReader(io.BytesIO(with_pictures(4, 6, 1)))
    for x in reader.pages[0]["/Resources"]["/XObject"].values():
        mask = EncodedStreamObject()
        mask.update({k: v for k, v in x.get_object().items()})
        mask._data = zlib.compress(b"\xff" * (x.get_object()["/Width"] * x.get_object()["/Height"]))
        del mask["/DecodeParms"]
        x.get_object()[NameObject("/SMask")] = mask
    assert len(unread_spots(read_page(reader, reader.pages[0], 1), reader.pages[0])) == 4


def test_one_odd_picture_is_not_opened():
    """Long and thin, or with far more rows than it says: it would take a second and a lot of memory by itself."""
    for h, w in ((10, 30000), (8000, 5)):
        x = EncodedStreamObject()
        x._data = zlib.compress(np.ones((h, w + 1), np.uint8).tobytes())
        x[NameObject("/Filter")] = NameObject("/FlateDecode")
        x[NameObject("/DecodeParms")] = DictionaryObject({NameObject("/Predictor"): NumberObject(15), NameObject("/Columns"): NumberObject(w)})
        assert unread._unpacked(x, ["/FlateDecode"], [unread.PIC_WORK]) is None


def test_black_and_white_kept_in_three_colors_unpacks_the_same_as_pypdf_does_it():
    some = np.random.default_rng(3)
    grey = np.repeat(some.integers(0, 256, (9, 14, 1)), 3, axis=2).reshape(9, -1)
    x = EncodedStreamObject()
    x._data = zlib.compress(np.hstack([some.integers(0, 5, (9, 1)), grey]).astype(np.uint8).tobytes())
    x[NameObject("/Filter")] = NameObject("/FlateDecode")
    x[NameObject("/DecodeParms")] = DictionaryObject({NameObject("/Predictor"): NumberObject(15), NameObject("/Colors"): NumberObject(3),
                                                      NameObject("/Columns"): NumberObject(14)})
    assert unread._unpacked(x, ["/FlateDecode"], [unread.PIC_WORK]).tobytes() == x.get_data()


@pytest.mark.parametrize("kinds", [[0], [2], [0, 2], [1], [3], [4], [0, 1, 2, 3, 4]])
def test_a_picture_is_unpacked_the_same_as_pypdf_does_it(kinds):
    some = np.random.default_rng(7)
    for _ in range(12):
        (h, w), colors = some.integers(1, 30, 2), int(some.choice([1, 3, 4]))
        rows = np.hstack([some.choice(kinds, (h, 1)), some.integers(0, 256, (h, w * colors))]).astype(np.uint8)
        x = EncodedStreamObject()
        x._data = zlib.compress(rows.tobytes())
        x[NameObject("/Filter")] = NameObject("/FlateDecode")
        x[NameObject("/DecodeParms")] = DictionaryObject({NameObject("/Predictor"): NumberObject(15), NameObject("/Colors"): NumberObject(colors),
                                                          NameObject("/Columns"): NumberObject(int(w))})
        assert unread._unpacked(x, ["/FlateDecode"], [unread.PIC_WORK]).tobytes() == x.get_data()


def test_thousands_of_signs_take_little_time_and_memory():
    reader = PdfReader(io.BytesIO(DRAWN))
    page = reader.pages[0]
    read = read_page(reader, page, 1)
    sign = max((ln for ln in read.lines + read.drawn if ln.kind == "shape"), key=lambda ln: len(ln.points))
    x0, y0, x1, y1 = sign.bbox
    many = []
    for k in range(9000):
        dx, dy = 40 + (k % 100) * 5.3 - x0, 60 + (k // 100) * 7.3 - y0
        many.append(dataclasses.replace(sign, bbox=(x0 + dx, y0 + dy, x1 + dx, y1 + dy)))
    read.lines[:], read.drawn[:] = [], many
    tracemalloc.start()
    found = unread_spots(read, page)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert found
    assert peak < 60_000_000
