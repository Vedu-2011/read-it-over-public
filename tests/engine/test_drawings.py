"""Job 040 step 5: the fix report warns about drawings (graphs, shapes, number lines, tables of values) that nothing
reads aloud, and stays quiet for page rules, frames, boxes around words, tables of words, answer grids and logos."""
import engine
from engine.drawings import unread_drawings
from engine.fix import fix
from engine.glyphs import read_pages

from .pdfmaker import make_pdf
from .test_finder import FONTS


def text(x, y, s, size=10):
    return b"BT /F1 %d Tf %d %d Td (%s) Tj ET\n" % (size, x, y, s.encode())


def page(content: bytes):
    pdf = make_pdf(text(72, 740, "Look at the drawing below.") + content, FONTS)
    return pdf, read_pages(pdf)[0]


def kinds(content: bytes):
    pdf, pc = page(content)
    return [d["kind"] for d in unread_drawings(pc, engine.read(pdf, "t"))]


def grid():
    """A 6 by 6 coordinate grid with numbers along both axes."""
    out = b"0.5 w\n"
    for k in range(7):
        out += b"%d 400 m %d 580 l S\n" % (100 + 30 * k, 100 + 30 * k)
        out += b"100 %d m 280 %d l S\n" % (400 + 30 * k, 400 + 30 * k)
    for k in range(1, 7):
        out += text(98 + 30 * k, 388, str(k), 8) + text(88, 397 + 30 * k, str(k), 8)
    return out


def test_a_coordinate_grid_gets_a_warning():
    assert kinds(grid()) in (["table"], ["diagram"])


def test_a_triangle_with_side_labels_is_a_diagram():
    tri = b"1 w 100 400 m 300 400 l 200 560 l h S\n" + text(190, 385, "12 cm") + text(260, 480, "10 cm")
    assert kinds(tri) == ["diagram"]


def test_a_number_line_is_a_diagram():
    line = b"1 w 100 500 m 400 500 l S\n"
    for k in range(7):
        line += b"%d 495 m %d 505 l S\n" % (100 + 50 * k, 100 + 50 * k) + text(97 + 50 * k, 482, str(k), 9)
    assert kinds(line) == ["diagram"]


def test_a_table_of_values_is_a_table():
    t = b"0.5 w 100 400 200 120 re S\n100 460 m 300 460 l S\n200 400 m 200 520 l S\n"
    t += text(140, 490, "x") + text(240, 490, "y")
    t += text(140, 430, "2") + text(240, 430, "7")
    assert kinds(t) == ["table"]


def test_a_box_around_words_is_quiet():
    assert kinds(b"0.5 w 90 400 300 60 re S\n" + text(100, 430, "Show your work in the space below.")) == []


def test_a_table_of_plain_words_is_quiet():
    t = b"0.5 w 100 400 300 120 re S\n100 460 m 400 460 l S\n250 400 m 250 520 l S\n"
    t += text(110, 490, "Reporting Category") + text(260, 490, "Item Description")
    t += text(110, 430, "Geometry") + text(260, 430, "Classify shapes in a hierarchy")
    assert kinds(t) == []


def test_a_frame_around_the_whole_question_is_quiet():
    assert kinds(b"0.5 w 40 100 530 620 re S\n") == []


def test_a_page_rule_is_quiet():
    assert kinds(b"1 w 36 720 m 576 720 l S\n") == []


def test_a_logo_with_no_text_is_quiet():
    logo = b"0 g 100 400 m 160 400 l 130 460 l h f\n170 400 m 230 400 l 200 460 l h f\n"
    logo += b"240 400 m 300 400 l 270 460 l h f\n"
    assert kinds(logo) == []


def test_an_answer_bubble_grid_is_quiet():
    g = b"0.5 w 100 300 120 240 re S\n130 300 m 130 540 l S\n160 300 m 160 540 l S\n190 300 m 190 540 l S\n"
    for col in range(4):
        for d in range(10):
            g += text(110 + 30 * col, 310 + 22 * d, str(d), 8)
    assert kinds(g) == []


def test_a_fraction_bar_the_engine_reads_is_not_a_drawing():
    frac = text(100, 520, "3") + b"0.6 w 96 515 m 108 515 l S\n" + text(100, 505, "4")
    assert kinds(frac) == []


def test_the_fix_report_lists_the_page_and_the_drawing():
    pdf, _ = page(grid())
    _, report = fix(pdf, engine.read(pdf, "t"))
    [entry] = report["pages_with_unread_drawings"]
    assert entry["page"] == 1
    [d] = entry["drawings"]
    assert d["kind"] in ("table", "diagram") and d["marks"] >= 10
    x0, y0, x1, y1 = d["bbox"]
    assert x0 <= 100 and y0 <= 400 and x1 >= 280 and y1 >= 580


def test_a_page_with_only_words_has_an_empty_list():
    pdf, _ = page(b"")
    _, report = fix(pdf, engine.read(pdf, "t"))
    assert report["pages_with_unread_drawings"] == []
