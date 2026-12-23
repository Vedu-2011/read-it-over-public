"""Evaluate PDF stored-order and pdfminer layout text on gold DEV regions."""

import argparse
from collections import defaultdict
from io import BytesIO
import json
from pathlib import Path

from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTAnno, LTChar, LTTextLine
from pdfminer.pdfinterp import PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pdfminer.pdftypes import resolve1
from pdfminer.utils import decode_text
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream, DecodedStreamObject, IndirectObject

from bench.score import frozen_path, overlap, read_jsonl, score
from data.fetch import ROOT, source_path, split_for
from data.pdf_tags import (
    MarkedGlyphs, MarkedInterpreter, bounds, glyphs_for_tag, native_box, tagged_text,
)

DEMO_LABELS = Path(__file__).with_name("ny2023g3-dev.jsonl")


def strip_alternates(pdf_bytes):
    """Build an in-memory PDF without structure or marked-content alternatives."""
    writer = PdfWriter(clone_from=BytesIO(pdf_bytes))
    visited = set()

    def strip(obj):
        if isinstance(obj, IndirectObject) or id(obj) in visited:
            return False
        if not isinstance(obj, (dict, list)):
            return False
        visited.add(id(obj))
        if isinstance(obj, dict):
            found = "/Alt" in obj or "/ActualText" in obj
            obj.pop("/Alt", None)
            obj.pop("/ActualText", None)
            children = list(obj.values())
        else:
            found = False
            children = obj
        for child in children:
            found = strip(child) or found
        return found

    def stripped_content(stream):
        content = ContentStream(stream, writer)
        changed = False
        for operands, operator in content.operations:
            if operator == b"BDC" and len(operands) == 2:
                # ContentStream creates fresh dictionaries per operator.
                visited.discard(id(operands[1]))
                changed = strip(operands[1]) or changed
        return content.get_data() if changed else None

    for obj in list(writer._objects):
        strip(obj)
        if isinstance(obj, dict) and obj.get("/Subtype") == "/Form":
            replacement = stripped_content(obj)
            if replacement is not None:
                stream = DecodedStreamObject()
                stream.set_data(replacement)
                stream.update({k: v for k, v in obj.items() if k not in {"/Length", "/Filter", "/DecodeParms"}})
                ref = obj.indirect_reference
                writer._replace_object(ref.idnum, stream)
    for page in writer.pages:
        if page.get_contents() is not None:
            replacement = stripped_content(page.get_contents())
            if replacement is not None:
                stream = DecodedStreamObject()
                stream.set_data(replacement)
                page.replace_contents(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()



class AlternateGlyphs(MarkedGlyphs):
    """Collect inline BDC alternatives, including properties without an MCID."""

    def __init__(self, manager):
        super().__init__(manager)
        self.inline_stack = []
        self.alternates = defaultdict(list)

    def begin_page(self, page, ctm):
        super().begin_page(page, ctm)
        self.inline_stack.clear()

    def begin_tag(self, tag, props=None):
        super().begin_tag(tag, props)
        props = resolve1(props)
        raw = resolve1(props.get("ActualText") or props.get("Alt")) if isinstance(props, dict) else None
        alternate = None
        if isinstance(raw, bytes):
            alternate = (decode_text(raw), [])
            self.alternates[self.page_number].append(alternate)
        self.inline_stack.append(alternate)

    def end_tag(self):
        super().end_tag()
        if self.inline_stack:
            self.inline_stack.pop()

    def render_char(self, *args):
        advance = super().render_char(*args)
        for alternate in filter(None, self.inline_stack):
            alternate[1].append(self.glyphs[self.page_number][-1]["bbox"])
        return advance


class AlternateInterpreter(MarkedInterpreter):
    def do_Do(self, name):
        saved = list(self.device.inline_stack)
        try:
            super().do_Do(name)
        finally:
            self.device.inline_stack = saved


def read_glyphs(pdf_bytes):
    manager = PDFResourceManager()
    device = AlternateGlyphs(manager)
    interpreter = AlternateInterpreter(manager, device)
    for page in PDFPage.get_pages(BytesIO(pdf_bytes)):
        interpreter.process_page(page)
    return device


def inside(box, region):
    x = (box[0] + box[2]) / 2
    y = (box[1] + box[3]) / 2
    return region[0] <= x <= region[2] and region[1] <= y <= region[3]


def stored_order(glyphs, region):
    parts = []
    previous = None
    for glyph in glyphs:
        box = glyph["bbox"]
        if not inside(box, region):
            continue
        if previous is not None:
            prev_box = previous["bbox"]
            line_change = abs(box[1] - prev_box[1]) > 0.6 * max(glyph["size"], previous["size"])
            word_gap = box[0] - prev_box[2] > 0.25 * glyph["size"]
            if line_change or word_gap:
                parts.append(" ")
        parts.append(glyph["ch"])
        previous = glyph
    return "".join(parts).strip()


def layout_lines(pdf_bytes, reader):
    def lines(node, matrix):
        if isinstance(node, LTTextLine):
            yield [(native_box(item.bbox, matrix), item.get_text()) if isinstance(item, LTChar)
                   else (None, item.get_text()) for item in node if isinstance(item, (LTChar, LTAnno))]
        elif not isinstance(node, LTChar) and hasattr(node, "__iter__"):
            for child in node:
                yield from lines(child, matrix)

    for page, layout in zip(reader.pages, extract_pages(BytesIO(pdf_bytes),
                                                        laparams=LAParams(all_texts=True)), strict=True):
        x0, y0, x1, y1 = map(float, page.mediabox)
        matrix = {90: (0, -1, 1, 0, -y0, x1), 180: (-1, 0, 0, -1, x1, y1),
                  270: (0, 1, -1, 0, y1, -x0)}.get(page.rotation % 360, (1, 0, 0, 1, -x0, -y0))
        yield list(lines(layout, matrix))


def layout_text(lines, region):
    return " ".join("".join(ch for box, ch in line if box is None or inside(box, region)).strip()
                    for line in lines).strip()


def reading(label, speech):
    speech = " ".join(speech.split())
    return {"doc": label["doc"], "page": label["page"], "id": label["id"], "bbox": label["bbox"],
            "glyphs": [], "tree": None, "speech": speech or None, "mathml": None,
            "status": "ok" if speech else "cant_tell", "why": None if speech else "unknown_symbol",
            "confidence": 1.0 if speech else 0.0}


def predict(pdf_bytes, labels, *, strip_alt):
    if strip_alt:
        pdf_bytes = strip_alternates(pdf_bytes)
    reader = PdfReader(BytesIO(pdf_bytes))
    content = read_glyphs(pdf_bytes)
    alternatives = defaultdict(list)
    if not strip_alt:
        for page, inline in content.alternates.items():
            for speech, boxes in inline:
                box = bounds(boxes)
                if speech and box:
                    alternatives[page].append((box, speech))
        for tag in tagged_text(reader):
            speech = tag.actual or tag.alt
            if speech:
                for page, glyphs in glyphs_for_tag(tag, content).items():
                    box = bounds(glyph["bbox"] for glyph in glyphs if glyph["ch"].strip())
                    if box is not None:
                        alternatives[page].append((box, speech))
    layouts = dict(enumerate(layout_lines(pdf_bytes, reader), 1))
    predictions = {"stored_order": [], "layout_text": []}
    for label in labels:
        page, box = label["page"], label["bbox"]
        overlaps = [(overlap(box, alt_box), text) for alt_box, text in alternatives[page]]
        closest = max(overlaps, default=(0, ""), key=lambda pair: pair[0])
        stored = closest[1] if closest[0] >= 0.5 else stored_order(content.glyphs[page], box)
        predictions["stored_order"].append(reading(label, stored))
        predictions["layout_text"].append(reading(label, layout_text(layouts[page], box)))
    return predictions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("docs", nargs="*", default=["ma2024g10", "ny2023g3"])
    args = parser.parse_args()
    all_labels, all_predictions = [], defaultdict(list)
    report = {}
    for doc in args.docs:
        if split_for(doc) != "dev":
            parser.error(f"{doc}: baselines only accept DEV documents")
        label_path = DEMO_LABELS if doc == "ny2023g3" else args.root / "labels" / f"{doc}.jsonl"
        pdf_path = source_path(args.root, doc)
        if any(frozen_path(path) for path in (pdf_path, label_path)):
            parser.error("DEV inputs resolve to a frozen path")
        labels = read_jsonl(label_path, label=True, frozen=False)
        if not labels or any(label["doc"] != doc or label.get("split") != "dev" for label in labels):
            parser.error(f"{doc}: expected DEV labels matching this document")
        predictions = predict(pdf_path.read_bytes(), labels, strip_alt=doc.startswith("ma"))
        report[doc] = {name: score(labels, rows) for name, rows in predictions.items()}
        all_labels.extend(labels)
        for name, rows in predictions.items():
            all_predictions[name].extend(rows)
    report["all_dev"] = {name: score(all_labels, rows) for name, rows in all_predictions.items()}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
