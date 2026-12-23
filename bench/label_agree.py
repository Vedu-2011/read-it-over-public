"""Compare two AI label passes on the same pages and count how often they agree.

Usage: python3 -m bench.label_agree <pass1.jsonl> <pass2.jsonl> [--out disagreements.jsonl]

Two labels are the same expression when they are on the same page and their boxes
overlap with IoU >= 0.5 (the scorer's rule). For each matched pair it checks the kind
and the speech: "exact" means equal after bench.normalize, "loose" also ignores
grouping words (parenthesis, quantity, commas) that change how speech sounds but
not which math it names. Only counts are printed, never label text, so it is safe
to run on frozen labels. --out writes the disagreements for a settling pass.
"""

import argparse
import json
import re
from pathlib import Path

from bench.normalize import normalize_speech
from bench.score import match_readings

_GROUPING = re.compile(
    r"\b(?:open|close|parenthesis|parentheses|paren|in|quantity|bracket|brackets|of|and|so|on|dot|dots)\b"
)


def loose(speech: str) -> str:
    return " ".join(_GROUPING.sub(" ", normalize_speech(speech)).split())


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def by_page(rows):
    pages = {}
    for row in rows:
        pages.setdefault((row["doc"], row["page"]), []).append(row)
    return pages


def compare(first: list[dict], second: list[dict]):
    """Return (counts, disagreements). Pages come from both passes."""
    a_pages, b_pages = by_page(first), by_page(second)
    counts = {"pass1": len(first), "pass2": len(second), "matched": 0, "kind_same": 0,
              "speech_exact": 0, "speech_loose": 0, "only_pass1": 0, "only_pass2": 0,
              "full_agree": 0}
    disagreements = []
    for page in sorted(set(a_pages) | set(b_pages)):
        a, b = a_pages.get(page, []), b_pages.get(page, [])
        pairs, _ = match_readings(a, b)
        used_a, used_b = set(pairs), set(pairs.values())
        for i, j in sorted(pairs.items()):
            counts["matched"] += 1
            same_kind = a[i]["kind"] == b[j]["kind"]
            exact = normalize_speech(a[i]["speech"]) == normalize_speech(b[j]["speech"])
            close = exact or loose(a[i]["speech"]) == loose(b[j]["speech"])
            counts["kind_same"] += same_kind
            counts["speech_exact"] += exact
            counts["speech_loose"] += close
            if same_kind and close:
                counts["full_agree"] += 1
            else:
                disagreements.append({"type": "differ", "doc": page[0], "page": page[1],
                                      "pass1": a[i], "pass2": b[j]})
        for i in sorted(set(range(len(a))) - used_a):
            counts["only_pass1"] += 1
            disagreements.append({"type": "only_pass1", "doc": page[0], "page": page[1], "pass1": a[i]})
        for j in sorted(set(range(len(b))) - used_b):
            counts["only_pass2"] += 1
            disagreements.append({"type": "only_pass2", "doc": page[0], "page": page[1], "pass2": b[j]})
    return counts, disagreements


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    counts, disagreements = compare(read(args.first), read(args.second))
    print(json.dumps(counts))
    if args.out:
        args.out.write_text("".join(json.dumps(d) + "\n" for d in disagreements))
        print(f"{len(disagreements)} disagreements written")


if __name__ == "__main__":
    main()
