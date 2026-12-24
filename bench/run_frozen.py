"""The final test, in one command, once per engine commit.

    .venv/bin/python -m bench.run_frozen --rehearse                          practice files only, repeat as often as you like
    .venv/bin/python -m bench.run_frozen --frozen --check --sets C           opens the files, runs no engine, uses nothing up
    .venv/bin/python -m bench.run_frozen --frozen --sets C --engine rules --engine-commit SHA            the real run

Sets: A, B, C or several ("--sets A B C"). For each set it prints labels, found, right with wording allowed (this leads),
right word for word, can't tell, missed and wrong but said ok, each with a 95% range that redraws whole documents
(docs/CONTRACTS.md, "How the final test is reported"). Each line is printed for two box rules: label and reading boxes
rebuilt with the same letter height (this leads, decided Dec 23, 2026), and beside it the old rule (each box as drawn). It refuses when the engine files are not the ones of SHA.
Everything that can go wrong for a silly reason (files, sha256, labels) is checked BEFORE the engine starts, and that
check does not use up the run. The readings are saved before they are scored: if scoring stops, the same command scores
the saved readings again and the engine never sees the files twice. An engine run that stopped halfway counts as a run.
Every frozen run is written to bench/RUNS.md; the log holds set, engine and commit, never frozen speech or page content.

Older form, for readings another program made (baselines):
    python3 -m bench.run_frozen --engine NAME --engine-commit SHA PREDICTIONS.jsonl LABELS.jsonl [--frozen]
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
from uuid import uuid4

from bench import frozen_sets as sets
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


def log_lines(tag):
    """What the log says about this engine and commit: (set or "", event)."""
    if not scorer.RUNS.exists():
        return []
    found = re.findall(rf"^- .* · Frozen engine {re.escape(tag)}(?: set (\w+))? · (.+?)\s*$",
                       scorer.RUNS.read_text(encoding="utf-8"), re.M)
    return [(name, event) for name, event in found]


def already_run(tag, name=None):
    """name: one set. A run of the older form (no set named) blocks every set, and the other way round."""
    return any(event == "started" and (name is None or was in ("", name)) for was, event in log_lines(tag))


def format_report(tag, result, summary):
    head = f"Engine {tag} · seed {result['seed']} · {result['resamples']} document resamples"
    sure = result["strata"]["overall"]["wrong_confident"]
    return "\n".join([head, *sets.table(summary), "",
                      f"Confident mistakes, word for word ({result['confidence_threshold']} or higher): {sure['estimate']}"])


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
        run_id = uuid4().hex
        scorer.log_run(run_id, "started", f"Frozen engine {tag}")
    ok = False
    try:
        labels = scorer.read_jsonl(args.labels, label=True, frozen=args.frozen)
        predictions = scorer.read_jsonl(args.predictions, label=False, frozen=args.frozen)
        result = scorer.score(labels, predictions, confidence_threshold=args.confidence_threshold,
                              resamples=args.resamples)
        ok = True
        return format_report(tag, result, sets.summary(labels, predictions))
    finally:
        if run_id:
            scorer.log_run(run_id, "completed" if ok else "failed", f"Frozen engine {tag}")


# ------------------------------------------------------------------ whole sets

def saved_readings(tag, name, folder):
    """Readings of a run that stopped after the engine was done: their file, when it is still the one in the log."""
    events = [event for was, event in log_lines(tag) if was == name]
    path = folder / f"set-{name}-readings.jsonl"
    if "completed" in events or not path.is_file():
        return None
    return path if f"readings saved {hashlib.sha256(path.read_bytes()).hexdigest()}" in events else None


def run_set(group, inputs, tag, mode, folder, evidence):
    """One set: run the engine once, save the readings, score them. Returns the printed lines."""
    what = f"Frozen engine {tag} set {group.name}"
    saved = saved_readings(tag, group.name, folder)
    if already_run(tag, group.name) and not saved:
        raise RepeatRun(f"set {group.name} already ran with {tag}. Change the engine commit to run again.")
    run_id = uuid4().hex
    notes = list(inputs.notes)
    if saved:
        notes.append("scored again from the saved readings; the engine did not run a second time")
        readings = [json.loads(line) for line in saved.read_text(encoding="utf-8").splitlines()]
    else:
        scorer.log_run(run_id, "started", what)
        readings, stopped = sets.run_engine(group, inputs.labels, mode)
        notes += stopped
        folder.mkdir(parents=True, exist_ok=True)
        data = "".join(json.dumps(r) + "\n" for r in readings).encode()
        (folder / f"set-{group.name}-readings.jsonl").write_bytes(data)
        scorer.log_run(run_id, f"readings saved {hashlib.sha256(data).hexdigest()}", what)
    scans = sets.on_scans(group, inputs.labels)
    if scans:
        notes.append(f"{scans} label(s) are on pages that are only a picture, with no text in the file; they count as missed")
    rules = sets.both_rules(group, inputs.labels, readings)
    result = rules["same"]                                   # leads (docs/CONTRACTS.md, Dec 23, 2026)
    evidence.mkdir(parents=True, exist_ok=True)
    when = datetime.now().astimezone().isoformat(timespec="seconds")
    (evidence / f"set-{group.name}.json").write_text(json.dumps(
        {"set": group.name, "title": group.title, "engine": tag, "when": when, "seed": scorer.SEED, "resamples": 2000,
         "notes": notes, "box_rule": "same letter height (leads)", **result, "old_box_rule": rules["old"]},
        indent=1) + "\n", encoding="utf-8")
    scorer.log_run(run_id, "completed", what)
    return [f"SET {group.name}: {group.title}", *sets.table(result, rules["old"]), *(f"Note: {n}" for n in notes), ""]


def checked(group, run_id):
    """Open labels and PDFs of one set. Logged, but not a run: no engine has seen anything yet."""
    inputs = sets.load(group)
    scorer.log_run(run_id, f"inputs checked, {len(inputs.labels)} labels", f"Frozen set {group.name}")
    return inputs


def run_sets(groups, tag, mode, folder, evidence):
    """The inputs of every set are checked before the first engine run. Each set is printed as soon as it is done, so a
    stop in the next one takes nothing away."""
    inputs = [checked(group, uuid4().hex) for group in groups]
    print(f"Engine {tag} · code at {sets.git('rev-parse', '--short', 'HEAD')} · seed {scorer.SEED} · 2000 redraws\n")
    for group, found in zip(groups, inputs):
        print("\n".join(run_set(group, found, tag, mode, folder, evidence)), flush=True)


def rehearse(names):
    """The real command's own code on practice files in a temporary folder, with its own log. Nothing is kept."""
    log = scorer.RUNS
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        scorer.RUNS = root / "RUNS.md"
        try:
            commit = sets.git("log", "-1", "--format=%H", "HEAD", "--", *sets.PRODUCT)
            dirty = sets.git("status", "--porcelain", "--", *sets.PRODUCT)
            groups = sets.rehearsal(root)
            print("REHEARSAL on practice files. Not a test result.")
            if dirty:
                print("The engine files have changes that are not committed.")
            run_sets([groups[n] for n in names], engine_tag("rules", commit), "rules", root / "runs", root / "evidence")
            lines = len([x for x in scorer.RUNS.read_text(encoding="utf-8").splitlines() if x.startswith("- ")])
        finally:
            scorer.RUNS = log
    print(f"{lines} lines went to a log that is thrown away.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("predictions", type=Path, nargs="?")
    parser.add_argument("labels", type=Path, nargs="?")
    parser.add_argument("--engine", help='"rules" (what the app ships) or "model" for whole sets; any name for the older form')
    parser.add_argument("--engine-commit")
    parser.add_argument("--frozen", action="store_true")
    parser.add_argument("--sets", nargs="+", choices=("A", "B", "C"))
    parser.add_argument("--check", action="store_true", help="only open and check the inputs of the sets")
    parser.add_argument("--rehearse", action="store_true", help="practice files only")
    parser.add_argument("--labels-b", type=Path, help="label file of set B, when it is not labels/frozen_b/final.jsonl")
    parser.add_argument("--confidence-threshold", type=float, default=0.9)
    parser.add_argument("--resamples", type=int, default=2000)
    args = parser.parse_args(argv)
    try:
        if args.rehearse:
            rehearse(args.sets or ("A", "B", "C"))
        elif args.sets:
            whole_sets(args)
        elif args.predictions and args.labels and args.engine and args.engine_commit:
            print(run(args))
        else:
            raise ValueError("say --rehearse, or --frozen --sets ..., or give two files with --engine and --engine-commit")
    except RepeatRun as exc:
        parser.exit(3, f"run_frozen: {exc}\n")
    except Exception as exc:
        # whole sets: every message is written in frozen_sets.py or here and names no content
        safe = not args.frozen or args.sets and isinstance(exc, ValueError)
        detail = str(exc) if safe else "frozen run failed. Check input paths and JSONL schema."
        parser.exit(2, f"run_frozen: {detail}\n")


def whole_sets(args):
    if not args.frozen:
        raise ValueError("the real sets need --frozen. To try the command, use --rehearse")
    names = list(dict.fromkeys(args.sets))
    groups = sets.real_sets(labels_b=args.labels_b)
    if args.check:
        inputs = {n: checked(groups[n], uuid4().hex) for n in names}
        for n, i in inputs.items():
            print(f"SET {n}: {len(i.labels)} labels in {len({lb['doc'] for lb in i.labels})} documents, every PDF is the "
                  f"recorded file. {'; '.join(i.notes)}".rstrip())
        return
    if args.engine not in ("rules", "model") or not args.engine_commit:
        raise ValueError("whole sets need --engine rules (or model) and --engine-commit SHA")
    if not COMMIT.fullmatch(args.engine_commit):
        raise ValueError("engine commit must be a lowercase git hash of 7 to 40 characters")
    tag = engine_tag(args.engine, sets.engine_commit(args.engine_commit))
    short = tag.replace("@", "-")[:len(args.engine) + 11]
    run_sets([groups[n] for n in names], tag, args.engine, sets.ROOT / "frozen" / "runs" / short,
             sets.REPO / "docs" / "evidence" / "frozen" / short)


if __name__ == "__main__":
    main(sys.argv[1:])
