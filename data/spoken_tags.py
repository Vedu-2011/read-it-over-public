"""Which labelled expressions already carry spoken words in the PDF's own tags?

Usage: python3 -m data.spoken_tags <labels.jsonl> <pdf folder> [--out rows.jsonl]

Reads only the PDF structure tree (Alt and ActualText, via data/pdf_tags.py) and glyph
positions. It never runs the engine, the finder or any model, so it is allowed on
frozen sets. Prints counts only. For each label it decides:
- none:    no Alt or ActualText touches the label's glyphs or box
- partial: a tag touches the label but covers under 80% of its glyphs
- covered: one tag covers at least 80% of the label's glyphs (or, for a tag with no
           glyphs such as a Figure, at least 80% of the label box), but its text has
           no spoken math words: it is the printed characters again
- spoken:  covered, and the tag text has spoken math words (over, plus, equals, ...)
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path

from pdfminer.pdfinterp import PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pypdf import PdfReader

from data.pdf_tags import MarkedGlyphs, MarkedInterpreter, bounds, glyphs_for_tag, tagged_text

COVER = 0.8
MARGIN = 1.0
SPOKEN = re.compile(
    r"\b(over|plus|minus|times|equals?|divided|squared|cubed|power|root|percent|fraction|"
    r"sub|less than|greater than|negative|half|halves|thirds?|fourths?|fifths?|sixths?|"
    r"sevenths?|eighths?|ninths?|tenths?)\b", re.I)


def centre_in(box, glyph_box, margin=MARGIN):
    cx, cy = (glyph_box[0] + glyph_box[2]) / 2, (glyph_box[1] + glyph_box[3]) / 2
    return box[0] - margin <= cx <= box[2] + margin and box[1] - margin <= cy <= box[3] + margin


def area_share(box, other):
    """Share of box covered by other."""
    width = max(0, min(box[2], other[2]) - max(box[0], other[0]))
    height = max(0, min(box[3], other[3]) - max(box[1], other[1]))
    area = (box[2] - box[0]) * (box[3] - box[1])
    return width * height / area if area else 0.0


def classify(label_glyphs: set, box, tags_on_page) -> tuple[str, str | None]:
    best, best_text, touched = 0.0, None, False
    for text, glyph_ids, drawn in tags_on_page:
        if label_glyphs and glyph_ids:
            share = len(label_glyphs & glyph_ids) / len(label_glyphs)
        elif drawn:
            share = area_share(box, drawn)
        else:
            share = 0.0
        touched = touched or share > 0
        if share > best:
            best, best_text = share, text
    if best >= COVER:
        return ("spoken" if SPOKEN.search(best_text or "") else "covered"), best_text
    return ("partial" if touched else "none"), None


def page_tags(reader, content):
    """Per page: (text, glyph id set, drawing bounds) for every tag with Alt or ActualText."""
    per_page = defaultdict(list)
    for tag in tagged_text(reader):
        text = tag.alt or tag.actual
        if not text:
            continue
        glyphs = glyphs_for_tag(tag, content)
        drawn_by_page = defaultdict(list)
        for mark in tag.marks:
            drawn_by_page[mark[0]].extend(content.drawings.get(mark, ()))
        for page in set(glyphs) | set(drawn_by_page) | ({tag.page} if tag.page else set()):
            ids = {g["i"] for g in glyphs.get(page, ())}
            per_page[page].append((text, ids, bounds(drawn_by_page.get(page, ()))))
    return per_page


def marked_pages(pdf_bytes: bytes, pages: set[int]) -> MarkedGlyphs:
    """Like data.pdf_tags.marked_glyphs, but reads only the given 1-based pages."""
    manager = PDFResourceManager()
    device = MarkedGlyphs(manager)
    interpreter = MarkedInterpreter(manager, device)
    for number, page in enumerate(PDFPage.get_pages(BytesIO(pdf_bytes)), 1):
        if number in pages:
            device.page_number = number - 1  # begin_page adds one
            interpreter.process_page(page)
    return device


def check(labels: list[dict], folder: Path) -> list[dict]:
    rows = []
    by_doc = defaultdict(list)
    for label in labels:
        by_doc[label["doc"]].append(label)
    for doc, doc_labels in sorted(by_doc.items()):
        data = (folder / f"{doc}.pdf").read_bytes()
        reader = PdfReader(folder / f"{doc}.pdf")
        content = marked_pages(data, {label["page"] for label in doc_labels})
        tags = page_tags(reader, content)
        tagged = "/StructTreeRoot" in reader.root_object
        for label in doc_labels:
            page = label["page"]
            ids = {g["i"] for g in content.glyphs.get(page, ())
                   if g["ch"].strip() and centre_in(label["bbox"], g["bbox"])}
            status, text = classify(ids, label["bbox"], tags.get(page, ()))
            rows.append({"doc": doc, "page": page, "id": label["id"], "tagged_pdf": tagged,
                         "status": status, "tag_text": text})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("labels", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    labels = [json.loads(line) for line in args.labels.read_text().splitlines() if line.strip()]
    rows = check(labels, args.folder)
    print(json.dumps({"labels": len(rows),
                      "in_tagged_pdfs": sum(r["tagged_pdf"] for r in rows),
                      **Counter(r["status"] for r in rows)}))
    if args.out:
        args.out.write_text("".join(json.dumps(r) + "\n" for r in rows))


if __name__ == "__main__":
    main()
