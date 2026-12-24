"""Score Reading JSONL against expression labels with a document bootstrap."""

import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys
from uuid import uuid4

from bench.normalize import normalize_speech

SEED = 20261222
KINDS = ("fraction", "mixed number", "exponent", "root", "equation")
RUNS = Path(__file__).with_name("RUNS.md")
FROZEN_NAME = re.compile(r"(?<![a-z0-9])(?:ma2025|ny202[45])g(?:[3-8]|10)(?![a-z0-9])", re.I)


def _frozen_c_docs() -> frozenset:
    """FROZEN C document names (data/worksheets-files.csv, split == frozen_c). Their names carry no marker."""
    table = Path(__file__).resolve().parent.parent / "data" / "worksheets-files.csv"
    if not table.exists():
        return frozenset()
    import csv
    with table.open(newline="", encoding="utf-8") as stream:
        return frozenset(r["doc"].lower() for r in csv.DictReader(stream) if r.get("split") == "frozen_c")


FROZEN_C_DOCS = _frozen_c_docs()


def frozen_marker(value: str) -> bool:
    return bool(re.search(r"(?<![a-z])frozen(?![a-z])", value, re.I) or FROZEN_NAME.search(value)
                or value.strip().lower() in FROZEN_C_DOCS)


def frozen_path(path: Path) -> bool:
    return any(frozen_marker(str(candidate)) for candidate in (path, path.resolve()))


def key(row):
    return row["doc"], row["page"], row["id"]


def validate(row, *, label):
    if not isinstance(row, dict):
        raise ValueError("expected a JSON object")
    if (not isinstance(row.get("doc"), str) or not row["doc"].strip()
            or type(row.get("page")) is not int or row["page"] < 1
            or not isinstance(row.get("id"), str) or not row["id"].strip()):
        raise ValueError("expected a document ID, positive 1-based page, and expression ID")
    box = row.get("bbox")
    if box is not None and (
            not isinstance(box, (tuple, list)) or len(box) != 4
            or any(type(v) not in {int, float} or not math.isfinite(v) for v in box)
            or box[0] >= box[2] or box[1] >= box[3]):
        raise ValueError("expected a positive-area PDF bounding box")
    if label:
        if row.get("kind") not in (*KINDS, "other"):
            raise ValueError("unknown label kind")
        if not isinstance(row.get("speech"), str) or not normalize_speech(row["speech"]):
            raise ValueError("label speech is empty")
        return
    if row.get("status") not in {"ok", "cant_tell"}:
        raise ValueError("expected Reading status ok or cant_tell")
    if row["status"] == "ok" and (not isinstance(row.get("speech"), str) or not row["speech"].strip()):
        raise ValueError("an ok reading must have speech")
    confidence = row.get("confidence")
    if type(confidence) not in {int, float} or not 0 <= confidence <= 1:
        raise ValueError("confidence must be a number between 0 and 1")


def read_jsonl(path: Path, *, label: bool, frozen: bool):
    seen = set()
    rows = []
    with path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                has_frozen_marker = isinstance(row, dict) and any(
                    frozen_marker(str(row.get(field, ""))) for field in ("doc", "split")
                )
                if has_frozen_marker and not frozen:
                    raise ValueError("frozen input requires --frozen")
                validate(row, label=label)
                if label and frozen and not has_frozen_marker:
                    raise ValueError("frozen labels require a frozen document ID or split")
                if key(row) in seen:
                    raise ValueError("duplicate document/page/expression ID")
                seen.add(key(row))
            except (ValueError, TypeError) as exc:
                if frozen:
                    raise ValueError(f"{path.name}:{line_no}: invalid frozen row") from None
                raise ValueError(f"{path.name}:{line_no}: {exc}") from None
            rows.append(row)
    return rows


def overlap(a, b) -> float:
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - intersection
    return intersection / union if union else 0.0


def _own_box(row):
    return row.get("bbox")


def _any_pair(label, prediction):
    return True


def match_readings(labels, predictions, box_of=_own_box, may_pair=_any_pair):
    """Pair shared IDs first when consistent with geometry, then by strongest IoU.

    box_of and may_pair give the second way to match (bench/same_height.py): both boxes rebuilt with one letter-height
    rule, never a label with a neighbour's math. The defaults are the old rule."""
    indexed = {key(row): i for i, row in enumerate(predictions)}
    pages = defaultdict(list)
    for i, row in enumerate(predictions):
        if row.get("bbox"):
            pages[key(row)[:2]].append(i)
    matched, used, candidates = {}, set(), []
    for i, label in enumerate(labels):
        j = indexed.get(key(label))
        box = box_of(label)
        if j is not None:
            prediction_box = box_of(predictions[j])
            if not box or not prediction_box or (overlap(box, prediction_box) >= 0.5 and may_pair(label, predictions[j])):
                matched[i] = j
                used.add(j)
                continue
        if box:
            for j in pages[key(label)[:2]]:
                iou = overlap(box, box_of(predictions[j]))
                if iou >= 0.5 and may_pair(label, predictions[j]):
                    candidates.append((-iou, i, j))
    for _, i, j in sorted(candidates):
        if i not in matched and j not in used:
            matched[i] = j
            used.add(j)
    return matched, len(predictions) - len(used)


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def totals(by_doc, docs):
    return tuple(map(sum, zip(*(by_doc[doc] for doc in docs), strict=True)))


def metric_values(counts):
    eligible, answered, exact, wrong_confident = counts
    return ratio(exact, answered), ratio(answered, eligible), wrong_confident


def percentile(values, p):
    position = (len(values) - 1) * p
    low, high = math.floor(position), math.ceil(position)
    return values[low] + (values[high] - values[low]) * (position - low)


def score(labels, predictions, *, confidence_threshold=0.9, resamples=2000):
    if not labels:
        raise ValueError("no eligible expression labels")
    if not 0 <= confidence_threshold <= 1 or resamples < 1:
        raise ValueError("confidence threshold must be in [0,1] and resamples must be positive")
    matched, extras = match_readings(labels, predictions)
    docs = sorted({label["doc"] for label in labels})
    strata = ("overall", *KINDS)
    groups = {name: {doc: [0, 0, 0, 0] for doc in docs} for name in strata}
    for i, label in enumerate(labels):
        predicted = predictions[matched[i]] if i in matched else None
        answered = predicted is not None and predicted["status"] == "ok"
        exact = answered and normalize_speech(predicted["speech"]) == normalize_speech(label["speech"])
        wrong_confident = answered and not exact and predicted["confidence"] >= confidence_threshold
        applicable = ["overall"] + ([label["kind"]] if label["kind"] in KINDS else [])
        for name in applicable:
            counts = groups[name][label["doc"]]
            for j, value in enumerate((1, answered, exact, wrong_confident)):
                counts[j] += value

    rng = random.Random(SEED)
    sampled = [rng.choices(docs, k=len(docs)) for _ in range(resamples)]
    result = {}
    for name, group in groups.items():
        counts = totals(group, docs)
        record = dict(zip(("eligible", "answered", "exact", "wrong_confident_count"), counts, strict=True))
        record["documents"] = sum(bool(count[0]) for count in group.values())
        metrics = metric_values(counts)
        draws = [metric_values(totals(group, selection)) for selection in sampled] if counts[0] else []
        for index, metric in enumerate(("accuracy_on_answered", "coverage", "wrong_confident")):
            values = sorted(draw[index] for draw in draws if draw[index] is not None)
            record[metric] = {
                "estimate": metrics[index],
                "ci95": [percentile(values, .025), percentile(values, .975)] if values else None,
                "defined_resamples": len(values),
            }
        result[name] = record
    return {"seed": SEED, "resamples": resamples, "confidence_threshold": confidence_threshold,
            "unmatched_predictions": extras, "strata": result}


def log_run(run_id, event, mode):
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent.parent, text=True
    ).strip()
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    needs_break = RUNS.exists() and not any(
        line.startswith("- ") for line in RUNS.read_text(encoding="utf-8").splitlines()
    )
    with RUNS.open("a", encoding="utf-8") as stream:
        if needs_break:
            stream.write("\n")
        stream.write(f"- {stamp} · `{commit}` · `{run_id}` · {mode} · {event}\n")


def frozen_counts(root):
    from data.fetch import MANIFEST, rows_from, source_path
    from data.labels_ma import extract_document
    import logging

    logging.getLogger("pdfminer").setLevel(logging.CRITICAL + 1)
    logging.getLogger("pypdf").setLevel(logging.CRITICAL + 1)
    counts = {}
    for row in rows_from(MANIFEST):
        if row["split"] == "frozen_a":
            doc = row["doc"]
            path = source_path(root, doc)
            if not path.is_file():
                raise ValueError("a Frozen A PDF is missing")
            pdf_bytes = path.read_bytes()
            if hashlib.sha256(pdf_bytes).hexdigest() != row["sha256"]:
                raise ValueError("Frozen A PDF does not match the source manifest")
            counts[doc], _, _ = extract_document(doc, pdf_bytes, counts_only=True)
    if not counts:
        raise ValueError("no Frozen A sources in the manifest")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", nargs="?", type=Path)
    parser.add_argument("labels", nargs="?", type=Path)
    parser.add_argument("--frozen", action="store_true")
    parser.add_argument("--ma-counts-only", action="store_true", help="Only count Frozen A tags")
    parser.add_argument("--root", type=Path, default=Path.home() / "Hackathons/_data/forge")
    parser.add_argument("--confidence-threshold", type=float, default=0.9)
    parser.add_argument("--resamples", type=int, default=2000)
    args = parser.parse_args()
    mode = "Frozen A label counts" if args.ma_counts_only else "Reading scoring"
    if args.frozen:
        run_id = uuid4().hex
        log_run(run_id, "started", mode)
    succeeded = False
    try:
        if args.ma_counts_only:
            if not args.frozen or args.predictions or args.labels:
                raise ValueError("use --frozen --ma-counts-only without JSONL arguments")
            result = frozen_counts(args.root)
        else:
            if not args.predictions or not args.labels:
                raise ValueError("provide predictions and labels JSONL")
            if not args.frozen and any(frozen_path(p) for p in (args.predictions, args.labels)):
                raise ValueError("frozen input requires --frozen")
            labels = read_jsonl(args.labels, label=True, frozen=args.frozen)
            predictions = read_jsonl(args.predictions, label=False, frozen=args.frozen)
            result = score(labels, predictions, confidence_threshold=args.confidence_threshold,
                           resamples=args.resamples)
        print(json.dumps(result, indent=2, allow_nan=False))
        succeeded = True
    except Exception as exc:
        detail = "Frozen run failed. Check input paths and JSONL schema." if args.frozen else str(exc)
        parser.exit(2, f"score: {detail}\n")
    finally:
        if args.frozen:
            log_run(run_id, "completed" if succeeded else "failed", mode)


if __name__ == "__main__":
    main()
