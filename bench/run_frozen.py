"""One command to score an engine on frozen documents, once per engine commit.

    python3 -m bench.run_frozen --engine NAME --engine-commit SHA PREDICTIONS.jsonl LABELS.jsonl --frozen
    python3 -m bench.run_frozen --engine NAME --engine-commit SHA PREDICTIONS.jsonl LABELS.jsonl      (DEV rehearsal)

Frozen mode refuses a second run of the same engine at the same commit. A start line that never
got a finish line (a crash) still counts as a run, so nobody can retry until the numbers look good.
Every frozen run is written to bench/RUNS.md; the log holds the engine name and commit, never frozen
speech or page content. DEV mode (no --frozen) accepts only DEV files, never logs and may repeat.
Prints accuracy on answered, coverage and confident mistakes with 95% intervals that resample
whole documents.
"""
import argparse
import json
from pathlib import Path
import re
import sys

from bench import score as scorer

COMMIT = re.compile(r"[0-9a-f]{7,40}")
ENGINE = re.compile(r"[A-Za-z0-9._-]{1,40}")


class RepeatRun(ValueError):
    pass


def engine_tag(engine, commit):
    if not ENGINE.fullmatch(engine):
        raise ValueError("engine name: letters, digits, dot, dash, underscore only (max 40)")
    if not COMMIT.fullmatch(commit):
        raise ValueError("engine commit must be a lowercase git hash of 7 to 40 characters")
    return f"{engine}@{commit}"


def already_run(tag):
    if not scorer.RUNS.exists():
        return False
    needle = f"Frozen engine {tag} · started"
    return any(line.startswith("- ") and line.rstrip().endswith(needle)
               for line in scorer.RUNS.read_text(encoding="utf-8").splitlines())


def percent(value):
    return "—" if value is None else f"{100 * value:.1f}%"


def count(value):
    return "—" if value is None else f"{value:.0f}"


def interval(entry, formatter):
    if entry["ci95"] is None:
        return f"{formatter(entry['estimate'])} [—]"
    low, high = entry["ci95"]
    return f"{formatter(entry['estimate'])} [{formatter(low)}, {formatter(high)}]"


def format_report(tag, result):
    lines = [f"Engine {tag} · seed {result['seed']} · {result['resamples']} document resamples · "
             f"confident means {result['confidence_threshold']} or higher",
             f"Predictions with no matching label: {result['unmatched_predictions']}", "",
             f"{'Group':<16}{'Labeled':>8}{'Answered':>9}{'Exact':>6}  "
             f"{'Accuracy on answered':<26}{'Coverage':<26}Confident mistakes"]
    for name, row in result["strata"].items():
        if not row["eligible"]:
            continue
        lines.append(
            f"{name:<16}{row['eligible']:>8}{row['answered']:>9}{row['exact']:>6}  "
            f"{interval(row['accuracy_on_answered'], percent):<26}"
            f"{interval(row['coverage'], percent):<26}{interval(row['wrong_confident'], count)}")
    return "\n".join(lines)


def run(args):
    tag = engine_tag(args.engine, args.engine_commit)
    if not (args.predictions.is_file() and args.labels.is_file()):
        raise ValueError("predictions and labels files must exist")
    if not args.frozen and any(scorer.frozen_path(p) for p in (args.predictions, args.labels)):
        raise ValueError("frozen input requires --frozen")
    if args.frozen and already_run(tag):
        raise RepeatRun(f"{tag} already ran on frozen data. Change the engine commit to run again.")
    run_id = None
    if args.frozen:
        from uuid import uuid4
        run_id = uuid4().hex
        scorer.log_run(run_id, "started", f"Frozen engine {tag}")
    ok = False
    try:
        labels = scorer.read_jsonl(args.labels, label=True, frozen=args.frozen)
        predictions = scorer.read_jsonl(args.predictions, label=False, frozen=args.frozen)
        result = scorer.score(labels, predictions, confidence_threshold=args.confidence_threshold,
                              resamples=args.resamples)
        ok = True
        return format_report(tag, result)
    finally:
        if run_id:
            scorer.log_run(run_id, "completed" if ok else "failed", f"Frozen engine {tag}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--engine-commit", required=True)
    parser.add_argument("--frozen", action="store_true")
    parser.add_argument("--confidence-threshold", type=float, default=0.9)
    parser.add_argument("--resamples", type=int, default=2000)
    args = parser.parse_args(argv)
    try:
        print(run(args))
    except RepeatRun as exc:
        parser.exit(3, f"run_frozen: {exc}\n")
    except Exception as exc:
        detail = "frozen run failed. Check input paths and JSONL schema." if args.frozen else str(exc)
        parser.exit(2, f"run_frozen: {detail}\n")


if __name__ == "__main__":
    main(sys.argv[1:])
