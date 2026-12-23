"""Seeded page sampler for the labeled sets. Run it BEFORE looking at any page.

Rule (committed before any labels exist):
  dev2     : New York 2023 grades 4-8 (not frozen), 6 pages per grade, from page 3 to the last page
             (pages 1-2 are cover and directions). random.Random(20261222).
  frozen_b : documents in the frozen_b split of data/SOURCES.csv plus the extra sources, about 40
             pages, spread evenly over documents (round-robin by document, grades mixed), from page 3
             to the last page, random.Random(20261223). The list is written outside git; only this rule
             and the seed are committed. Labeling stops at 200 expressions, in sample order.
Page numbers are 1-based. Only the page count of a PDF is read, never its text.
"""
import json
import random
import sys
from pathlib import Path

import pymupdf

DATA = Path.home() / "Hackathons" / "_data" / "forge"


def pages_of(doc_path: Path) -> int:
    with pymupdf.open(doc_path) as pdf:
        return len(pdf)


def sample_dev2() -> list[dict]:
    rng = random.Random(20261222)
    out = []
    for grade in range(4, 9):
        doc = f"ny2023g{grade}"
        count = pages_of(DATA / f"{doc}.pdf")
        for page in sorted(rng.sample(range(3, count + 1), 6)):
            out.append({"doc": doc, "page": page})
    return out


def sample_frozen_b(docs: list[str], total: int = 40) -> list[dict]:
    rng = random.Random(20261223)
    counts = {d: pages_of(DATA / "frozen" / f"{d}.pdf") for d in docs}
    pools = {d: rng.sample(range(3, c + 1), min(c - 2, total)) for d, c in counts.items()}
    order = sorted(docs)
    rng.shuffle(order)
    out = []
    while len(out) < total and any(pools.values()):
        for d in order:
            if pools[d] and len(out) < total:
                out.append({"doc": d, "page": pools[d].pop()})
    return out


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "dev2":
        rows = sample_dev2()
    else:
        rows = sample_frozen_b(sys.argv[2:])
    print(json.dumps(rows))
