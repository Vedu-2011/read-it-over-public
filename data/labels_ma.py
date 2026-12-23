"""Extract Massachusetts publisher Alt labels for training and development."""

import argparse
from collections import Counter, defaultdict
from io import BytesIO
import json
import logging
from pathlib import Path
import re

from pypdf import PdfReader

from bench.normalize import normalize_speech
from data.fetch import MANIFEST, ROOT, rows_from, source_path, split_for
from data.pdf_tags import bounds, glyphs_for_tag, marked_glyphs, tagged_text

_NUMBER_WORDS = set("""zero one two three four five six seven eight nine ten eleven twelve thirteen
fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty
ninety hundred thousand million billion trillion quadrillion quintillion""".split())
_OPERATOR = re.compile(
    r"\b(over|plus|minus|times|divided by|equals?|equal to|less than|greater than|"
    r"power of|root of|percent|point|squared|cubed|raised|absolute value)\b"
)
_MATH_WORDS = _NUMBER_WORDS | set("""
    plus minus negative positive divided multiplied times over under equals equal not does
    is to of the by greater less than or and power raised square squared cubed cube root
    open opening close closing left right parenthesis parentheses bracket brackets brace
    braces absolute value point percent degrees pi theta alpha beta delta blank question
    mark sub subscript exponent second third fourth fifth sixth seventh eighth ninth
    tenth half halves quarter quarters thirds fourths fifths sixths sevenths eighths
    ninths tenths dot start begin end fraction repeating infinity
""".split())
_DIGIT = r"\d+(?:\.\d+)?"
_SHORT_MIXED = re.compile(rf"^(?:minus |negative )?{_DIGIT}\s+(?:and\s+)?{_DIGIT}\s*(?:over|/)\s*{_DIGIT}$")


def classify(speech: str, role: str) -> tuple[str | None, str | None]:
    """Return (kind, drop reason). One tag must describe one expression."""
    source = speech.casefold().strip(" \n\r\t\0")
    if not source:
        return None, "empty"
    if re.search(r"\bcomma\b|[;:]", source) or "," in re.sub(r"(?<=\d),(?=\d{3}\b)", "", source):
        return None, "list_or_description"
    normalized = normalize_speech(source)
    tokens = normalized.split()
    if not tokens or any(len(token) > 1 and token not in _MATH_WORDS for token in tokens):
        return None, "picture_or_prose"
    if not (_OPERATOR.search(normalized) and len(tokens) > 1):
        if role == "/Formula" and (source.isalnum() or set(tokens) <= _NUMBER_WORDS):
            return "other", None
        return None, "no_math_operator"
    if re.search(r"\bequals?\b|\bequal to\b", normalized):
        return "equation", None
    if re.search(r"\broot of\b", normalized):
        return "root", None
    if re.search(r"\bpower of\b|\bexponent\b", normalized):
        return "exponent", None
    unsigned = tokens[1:] if tokens[0] in {"negative", "minus"} else tokens
    spoken_mixed = (
        len(unsigned) == 4 and unsigned[2] == "over"
        and {unsigned[i] for i in (0, 1, 3)} <= _NUMBER_WORDS
    ) or (
        len(unsigned) == 5 and unsigned[1] == "and" and unsigned[3] == "over"
        and {unsigned[i] for i in (0, 2, 4)} <= _NUMBER_WORDS
    )
    if _SHORT_MIXED.fullmatch(source) or spoken_mixed:
        return "mixed number", None
    if "over" in tokens:
        return "fraction", None
    return "other", None


def extract_document(doc: str, pdf_bytes: bytes, *, counts_only: bool = False):
    reader = PdfReader(BytesIO(pdf_bytes))
    tags = tagged_text(reader)
    descriptions = [tag for tag in tags if tag.alt is not None]
    content = marked_glyphs(pdf_bytes) if descriptions else None
    summary = Counter(alt=len(descriptions), kept=0, dropped=0)
    labels, examples = [], []
    on_page = defaultdict(int)
    for tag in descriptions:
        kind, reason = classify(tag.alt, tag.role)
        glyphs_by_page = glyphs_for_tag(tag, content) if kind else {}
        tag_page = next(iter(glyphs_by_page)) if len(glyphs_by_page) == 1 else tag.page
        visible = [glyph for glyph in glyphs_by_page.get(tag_page, []) if glyph["ch"].strip()]
        if kind:
            if len(glyphs_by_page) > 1:
                reason = "multiple_pages"
            elif not visible:
                reason = "no_glyphs"
            elif any(glyph["ch"].startswith("(cid:") for glyph in visible):
                reason = "unmapped_glyph"
        if reason:
            summary["dropped"] += 1
            summary[reason] += 1
        else:
            summary["kept"] += 1
            on_page[tag_page] += 1
            if not counts_only:
                boxes = [glyph["bbox"] for glyph in visible]
                boxes.extend(box for mark in tag.marks if mark[0] == tag_page
                             for box in content.drawings.get(mark, ()))
                labels.append({
                    "doc": doc, "split": split_for(doc), "page": tag_page,
                    "id": f"p{tag_page}-ma{on_page[tag_page]}",
                    "bbox": bounds(boxes), "glyphs": visible, "speech": tag.alt, "kind": kind,
                })
        if not counts_only:
            examples.append({"doc": doc, "page": tag_page, "role": tag.role, "speech": tag.alt,
                             "decision": reason or "kept", "kind": kind})
    return dict(summary), labels, examples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("docs", nargs="*")
    args = parser.parse_args()
    for doc in args.docs:
        if not doc.startswith("ma") or split_for(doc) not in {"train", "dev"}:
            parser.error(f"{doc}: select Massachusetts TRAIN or DEV documents only")
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    output = args.root / "labels"
    output.mkdir(parents=True, exist_ok=True)
    requested = set(args.docs)
    rows = [row for row in rows_from(args.manifest) if row["doc"].startswith("ma")
            and row["split"] in {"train", "dev"} and (not requested or row["doc"] in requested)]
    if requested - {row["doc"] for row in rows}:
        parser.error("Requested document is absent from the source manifest")
    for row in rows:
        doc = row["doc"]
        path = source_path(args.root, doc)
        if not path.is_file():
            print(f"{doc} unavailable")
            continue
        if "frozen" in {part.lower() for part in path.resolve().parts}:
            parser.error("Frozen files must be handled through bench.score")
        counts, labels, examples = extract_document(doc, path.read_bytes())
        with (output / f"{doc}.jsonl").open("w", encoding="utf-8") as stream:
            for label in labels:
                stream.write(json.dumps(label, ensure_ascii=False) + "\n")
        (output / f"{doc}.audit.json").write_text(
            json.dumps({"counts": counts, "examples": examples}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(doc, json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
