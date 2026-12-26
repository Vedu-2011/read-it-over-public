"""fh6 job 050: added pieces on 30 real practice pages, tagged and untagged. The app's readings are hidden and given
back as boxes a teacher drew, so the right place in the reading order is known: the one the app itself picks."""
import io
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from pypdf import PdfReader

import engine
from engine.dev.reading_order import reading_order
from engine.dev.verify_fix import formulas_on_page
from engine.fix import fix
from engine.glyphs import read_pages

DATA = Path.home() / "Hackathons/_data/forge"
MOST = 4                # pieces on one page
# New York's pages have no tags. Massachusetts' have tags that already say most of the math. The worksheets have tags that do not.
PAGES = {"ny2023g3": (8, 9), "ny2023g4": (10, 15), "ny2023g5": (9, 10), "ny2023g6": (7, 9), "ny2023g7": (8, 9),
         "ny2023g8": (8, 9), "ma2021g5": (12, 16), "ma2021g7": (7, 9), "ma2023g4": (8, 9),
         "worksheets/dev3/amsi-percent": (4, 5), "worksheets/dev3/amsi-fractions": (4, 5, 6),
         "worksheets/dev3/amsi-lineq": (4, 5, 6), "worksheets/dev3/sis-mm5": (2, 3),
         "worksheets/dev3/sm35-4p50": (2,), "worksheets/dev3/sm35-5p23": (2,)}


def same_page(a: bytes, b: bytes, n: int) -> bool:
    """compare_pixels and same_text for one page: only the pages in the list were written on. A letter's place may differ
    in the last bits: a text block cut at a formula writes its place again in single precision, as viewers do, and this
    reader counts in double (engine/marking.py, _text_cuts; at most 0.00006 points on 49 of 51 practice files, 0.00056 on the two
    big books). The pixels of the pages tested here may not."""
    one, two = (pdfium.PdfDocument(x)[n - 1].render(scale=150 / 72).to_numpy() for x in (a, b))
    p, q = read_pages(a, pages=[n])[0], read_pages(b, pages=[n])[0]
    return one.shape == two.shape and bool((one == two).all()) and p.text() == q.text() \
        and all(abs(x - y) < 1e-4 for g, h in zip(p.glyphs, q.glyphs) for x, y in zip(g.bbox, h.bbox))


def order(pdf: bytes, n: int) -> list[str]:
    got = reading_order(pdf, n)
    return got.get("reading_order") or got["reading_order_untagged_content_stream"]


def test_the_list_is_thirty_pages():
    assert sum(map(len, PAGES.values())) == 30


@pytest.mark.skipif(not (DATA / "ny2023g3.pdf").exists(), reason="needs the practice PDFs")
@pytest.mark.parametrize("name", PAGES)
def test_practice_pages(tmp_path, name):
    pages = PAGES[name]
    pdf = (DATA / f"{name}.pdf").read_bytes()
    reader = PdfReader(io.BytesIO(pdf))
    assert all(("/StructParents" in reader.pages[n - 1]) != name.startswith("ny") for n in pages)
    readings = engine.read(pdf, "t", pages=list(pages))
    added, hidden = [], set()
    for n in pages:
        spoken = [r for r in readings if r["status"] == "ok" and r["page"] == n][:MOST]
        assert len(spoken) >= 2
        hidden |= {r["id"] for r in spoken}
        added += [{"id": f"p{n}-a{k}", "page": n, "box": r["bbox"], "words": r["speech"]} for k, r in enumerate(spoken, 1)]
    own, own_report = fix(pdf, readings)
    out, report = fix(pdf, [r for r in readings if r["id"] not in hidden], None, added)
    assert len(report["added_written"]) + len(report["added_skipped"]) == len(added)
    assert len(report["added_written"]) == len(hidden & set(own_report["formulas_written"])), report["added_skipped"]
    if name.startswith("ma"):       # its tags have words for most of its math, and those are never written over
        assert {s["why"] for s in report["added_skipped"]} == {"already_spoken"}
    else:
        assert report["added_written"]
    (tmp_path / "b.pdf").write_bytes(out)
    for n in pages:
        assert same_page(pdf, out, n)
        assert order(out, n) == order(own, n)
        said = [f["alt"] for f in formulas_on_page(str(tmp_path / "b.pdf"), n)]
        for piece in added:
            assert piece["page"] != n or piece["words"] in said or piece["id"] not in report["added_written"]
