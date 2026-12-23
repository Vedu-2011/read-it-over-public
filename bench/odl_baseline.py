"""OpenDataLoader PDF baseline on DEV documents only.

Runs the opendataloader-pdf command line tool (default mode, no struct tree, no hybrid AI),
then fills each labeled box with the text of the extracted elements whose centre falls in it.
Same labeled boxes and same scorer as bench/baselines.py.

Usage: python3 -m bench.odl_baseline [--odl PATH_TO_opendataloader-pdf] [docs...]
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import tempfile

from bench.baselines import DEMO_LABELS, reading
from bench.score import frozen_path, read_jsonl, score
from data.fetch import ROOT, source_path, split_for

DEFAULT_ODL = ROOT / ".venv-odl" / "bin" / "opendataloader-pdf"
PAD = 1.0


def leaves(nodes):
    for node in nodes:
        children = node.get("kids", []) + node.get("list items", [])
        if children:
            yield from leaves(children)
        elif node.get("content") and node.get("bounding box"):
            yield node


def extract(odl, pdf_path, out_dir):
    subprocess.run([str(odl), "-q", "-f", "json", "-o", str(out_dir), str(pdf_path)],
                   check=True, capture_output=True, text=True)
    data = json.loads((Path(out_dir) / f"{pdf_path.stem}.json").read_text(encoding="utf-8"))
    pages = defaultdict(list)
    for leaf in leaves(data["kids"]):
        pages[leaf["page number"]].append(leaf)
    return pages


def fill_box(elements, box):
    x0, y0, x1, y1 = box
    hits = []
    for leaf in elements:
        l, b, r, t = leaf["bounding box"]
        cx, cy = (l + r) / 2, (b + t) / 2
        if x0 - PAD <= cx <= x1 + PAD and y0 - PAD <= cy <= y1 + PAD:
            hits.append((-round(cy), l, leaf["content"]))
    return " ".join(text for _, _, text in sorted(hits))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--odl", type=Path, default=DEFAULT_ODL)
    parser.add_argument("docs", nargs="*", default=["ma2024g10", "ny2023g3"])
    args = parser.parse_args()
    all_labels, all_rows, report = [], [], {}
    for doc in args.docs:
        if split_for(doc) != "dev":
            parser.error(f"{doc}: baselines only accept DEV documents")
        label_path = DEMO_LABELS if doc == "ny2023g3" else args.root / "labels" / f"{doc}.jsonl"
        pdf_path = source_path(args.root, doc)
        if any(frozen_path(path) for path in (pdf_path, label_path)):
            parser.error("DEV inputs resolve to a frozen path")
        labels = read_jsonl(label_path, label=True, frozen=False)
        with tempfile.TemporaryDirectory() as out_dir:
            pages = extract(args.odl, pdf_path, out_dir)
        rows = [reading(label, fill_box(pages[label["page"]], label["bbox"])) for label in labels]
        report[doc] = score(labels, rows)
        all_labels.extend(labels)
        all_rows.extend(rows)
    report["all_dev"] = score(all_labels, all_rows)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
