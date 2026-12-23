"""Compare the glyph reader with pdfminer.six on 6 real pages (3 per file). Skipped if the PDFs are absent.

pdfminer is a test-only reference. We compare glyph order, text and horizontal position.
Vertical boxes are NOT compared: pdfminer makes every box one font-size tall, we use the font's ascent/descent.
"""
from pathlib import Path

import pytest

DATA = Path.home() / "Hackathons/_data/forge"
CASES = [("ny2023g3.pdf", 3), ("ny2023g3.pdf", 9), ("ny2023g3.pdf", 15),
         ("ma2022g3.pdf", 2), ("ma2022g3.pdf", 10), ("ma2022g3.pdf", 20)]


def pdfminer_chars(path: Path, page_number: int):
    from pdfminer.converter import PDFPageAggregator
    from pdfminer.layout import LTChar
    from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
    from pdfminer.pdfpage import PDFPage

    manager = PDFResourceManager()
    device = PDFPageAggregator(manager, laparams=None)
    interpreter = PDFPageInterpreter(manager, device)
    with path.open("rb") as fh:
        for number, page in enumerate(PDFPage.get_pages(fh), start=1):
            if number == page_number:
                interpreter.process_page(page)
                break
    out = []

    def walk(item):
        if isinstance(item, LTChar):
            out.append(item)
        elif hasattr(item, "__iter__"):
            for child in item:
                walk(child)

    walk(device.get_result())
    return out


@pytest.mark.parametrize("name,page_number", CASES)
def test_matches_pdfminer(name, page_number):
    path = DATA / name
    if not path.exists():
        pytest.skip(f"{path} not present")
    from engine.glyphs import read_pages

    ours = read_pages(path.read_bytes(), [page_number])[0].glyphs
    theirs = pdfminer_chars(path, page_number)
    assert len(ours) == len(theirs), f"glyph count {len(ours)} vs pdfminer {len(theirs)}"
    text_diff = pos_diff = 0
    for g, c in zip(ours, theirs):
        their_text = c.get_text()
        if g.ch is not None and not their_text.startswith("(cid:") and g.ch != their_text:
            text_diff += 1
        # compare the advance box (origin .. origin + advance); our bbox is the ink box for Type3 fonts
        if abs(g.origin[0] - c.x0) > 0.5 or abs(g.origin[0] + g.advance - c.x1) > 0.5:
            pos_diff += 1
    assert text_diff == 0, f"{text_diff} glyphs read differently"
    assert pos_diff == 0, f"{pos_diff} glyphs more than 0.5 pt apart horizontally"
