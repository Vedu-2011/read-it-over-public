"""DEV-5 first look: score the engine ONCE on fresh worksheets whose AI labels were locked before the run. Lane fh9, job 040.

    ~/Hackathons/ForgeHacks/.venv/bin/python -m bench.dev5_report      # refuses to run a second time

Inputs: bench/dev5.jsonl (settled AI labels), bench/dev5-pages.json, bench/dev5-labels.sha256 (the lock), and the PDFs in
~/Hackathons/_data/forge/worksheets5 (`python3 -m data.worksheets5 fetch`). Refuses any FROZEN C document or frozen path.
Outputs: docs/evidence/DEV4-FIRST-LOOK.md, docs/evidence/dev5-first-look.json, and every label's outcome (with the engine's
words) in ~/Hackathons/_data/forge/worksheets5/run/rows.json for the causes list.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from bench.score import FROZEN_C_DOCS, SEED, frozen_path, match_readings, read_jsonl
from bench.same_height import with_same_height
from bench.worksheets_report import RATES, add, counts, intervals, outcomes, rate
from data.worksheets5 import WS5, file_rows

RULES = ("same", "old")   # docs/CONTRACTS.md, Dec 23 2026: the same-height rule leads, the old box rule is printed beside it

REPO = Path(__file__).resolve().parents[1]
LABELS = REPO / "bench" / "dev5.jsonl"
PAGES = REPO / "bench" / "dev5-pages.json"
LOCK = REPO / "bench" / "dev5-labels.sha256"
OUT_MD = REPO / "docs" / "evidence" / "DEV4-FIRST-LOOK.md"
OUT_JSON = REPO / "docs" / "evidence" / "dev5-first-look.json"
RUN = WS5 / "run"
MODES = ("rules", "model")
STYLE = "over"          # labels say "3 over 4" or "three fourths"; the scorer's normaliser treats both the same
RESAMPLES = 2000
SHOWN = ("found", "right_wording", "right", "cant_tell", "wrong_ok", "wrong_real")
NAMES = {"found": "found", "right_wording": "right, wording allowed", "right": "right, word for word",
         "cant_tell": "can't tell", "wrong_ok": "wrong but ok", "wrong_real": "wrong but ok, not just wording"}


def program(maker: str) -> str:
    if maker.startswith("Word"):
        return "Word"
    if maker.startswith("Google"):
        return "Google Docs / Slides"
    return "LaTeX" if maker.startswith("LaTeX") else maker or "unknown"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def load_inputs() -> tuple[list[dict], list[dict], dict]:
    labels = read_jsonl(LABELS, label=True, frozen=False)
    pages = json.loads(PAGES.read_text())
    table = file_rows()
    docs = {lb["doc"] for lb in labels} | {p["doc"] for p in pages}
    bad = sorted(d for d in docs if d.lower() in FROZEN_C_DOCS or d not in table or frozen_path(WS5 / f"{d}.pdf"))
    if bad or any(lb.get("split") != "dev5" for lb in labels):
        raise SystemExit(f"refusing: not DEV-5 in data/worksheets5-files.csv ({bad})")
    want = LOCK.read_text().split()[0]
    have = hashlib.sha256(LABELS.read_bytes()).hexdigest()
    if want != have:
        raise SystemExit("refusing: bench/dev5.jsonl changed after the lock")
    for doc in sorted({p["doc"] for p in pages}):
        if hashlib.sha256((WS5 / f"{doc}.pdf").read_bytes()).hexdigest() != table[doc]["sha256"]:
            raise SystemExit(f"refusing: {doc}.pdf differs from data/worksheets5-files.csv")
    return labels, pages, table


def run_engine(pages: list[dict], mode: str) -> list[dict]:
    from engine.reader import read
    by_doc = defaultdict(set)
    for page in pages:
        by_doc[page["doc"]].add(page["page"])
    readings = []
    for doc in sorted(by_doc):
        try:
            readings += read((WS5 / f"{doc}.pdf").read_bytes(), doc=doc, pages=sorted(by_doc[doc]),
                             fraction_style=STYLE, mode=mode)
        except Exception as exc:  # a file that stops the engine counts as all missed, and is named in the report
            print(f"{doc}: engine stopped ({type(exc).__name__}: {exc})", file=sys.stderr)
            readings.append({"doc": doc, "engine_error": f"{type(exc).__name__}: {exc}"})
    return readings


def written(labels: list[dict], pages: list[dict], readings: list[dict]) -> dict:
    """How many labels the fixer writes into the file (a Formula tag with the words): the label's matched reading
    (the scorer's own pairing) is in report["formulas_written"]."""
    from engine.fix import fix
    out = {"labels": 0, "written": 0, "left_because": Counter(), "by_doc": {}}
    for doc in sorted({p["doc"] for p in pages}):
        doc_labels = [lb for lb in labels if lb["doc"] == doc]
        doc_readings = [r for r in readings if r["doc"] == doc]
        left = Counter()
        n = 0
        if doc_labels:
            stopped = None
            try:
                _, report = fix((WS5 / f"{doc}.pdf").read_bytes(), doc_readings)
            except Exception as exc:  # counted, never hidden: every label of this file is "fixer stopped"
                report, stopped = {"formulas_written": [], "formulas_skipped": []}, f"fixer stopped ({type(exc).__name__})"
            done = set(report["formulas_written"])
            skipped = {e["id"]: e.get("tag_why") or e.get("why") or "skipped" for e in report["formulas_skipped"]}
            matched, _ = match_readings(doc_labels, doc_readings)
            for i in range(len(doc_labels)):
                rid = doc_readings[matched[i]]["id"] if i in matched else None
                if rid in done:
                    n += 1
                else:
                    left[stopped or ("not found" if rid is None else skipped.get(rid, "not written"))] += 1
        out["labels"] += len(doc_labels)
        out["written"] += n
        out["left_because"].update(left)
        out["by_doc"][doc] = {"labels": len(doc_labels), "written": n}
    out["left_because"] = dict(out["left_because"].most_common())
    return out


def pdf_of(doc: str) -> bytes:
    return (WS5 / f"{doc}.pdf").read_bytes()


def block(rows: list[dict], extras: list[dict], pages: list[dict], table: dict) -> dict:
    docs = sorted({p["doc"] for p in pages})
    by_doc = {d: counts([r for r in rows if r["label"]["doc"] == d]) for d in docs}
    by_program = defaultdict(list)
    for d in docs:
        by_program[program(table[d]["maker"])].append(d)
    page_info = {(p["doc"], p["page"]): p for p in pages}
    return {"by_doc": by_doc, "total": add(by_doc.values()), "intervals": intervals(by_doc),
            "by_program": {k: {"docs": v, "total": add([by_doc[d] for d in v]),
                               "intervals": intervals({d: by_doc[d] for d in v})} for k, v in sorted(by_program.items())},
            "extras": {"all": len(extras),
                       "on_pages_with_no_math": sum(page_info[(r["doc"], r["page"])]["labels"] == 0 for r in extras),
                       "on_capped_pages": sum(bool(page_info[(r["doc"], r["page"])].get("more")) for r in extras)}}


def score_mode(labels, pages, table, mode) -> dict:
    raw = run_engine(pages, mode)
    errors = {r["doc"]: r["engine_error"] for r in raw if "engine_error" in r}
    full = [r for r in raw if "engine_error" not in r]          # the fixer needs each reading's glyphs and tree
    readings = [{**r, "glyphs": [], "tree": None, "mathml": None} for r in full]
    same_rows, same_extras = outcomes(with_same_height(labels, pdf_of), with_same_height(readings, pdf_of), rule="same")
    old_rows, old_extras = outcomes(labels, readings)
    return {"mode": mode, "readings": len(readings), "engine_errors": errors,
            "same": block(same_rows, same_extras, pages, table), "old": block(old_rows, old_extras, pages, table),
            "rows": {"same": same_rows, "old": old_rows}, "readings_list": readings, "full_list": full}


def pct(value) -> str:
    return "n/a" if value is None else f"{100 * value:.0f}%"


def ci(block: dict) -> str:
    low_high = block["ci95"]
    return f"{pct(block['estimate'])} ({pct(low_high[0])} to {pct(low_high[1])})" if low_high else pct(block["estimate"])


def table_md(title: str, same: dict, old: dict) -> list[str]:
    """The same-height rule leads; the old box rule stands beside it (docs/CONTRACTS.md, Dec 23 2026)."""
    ts, to = same["total"], old["total"]
    lines = [f"| {title} | same-height rule, count of {ts['labels']} | share (95% range) | old box rule, count | share (95% range) |",
             "|---|---:|---|---:|---|"]
    for name in SHOWN:
        lines.append(f"| {NAMES[name]} | {ts[name]} | {ci(same['intervals'][name])} | {to[name]} | {ci(old['intervals'][name])} |")
    miss = lambda t: pct(t["missed"] / t["labels"]) if t["labels"] else "n/a"
    lines.append(f"| missed | {ts['missed']} | {miss(ts)} | {to['missed']} | {miss(to)} |")
    return lines


def render(data: dict, results: list[dict], table: dict) -> str:
    default = next(r for r in results if r["mode"] == data["default_mode"])
    lines = [
        "# DEV-5 first look: a first look on new practice files with AI labels",
        "",
        f"Run once on {data['run_time']} on engine commit `{data['engine_commit']}` (the last commit that changed engine/; "
        f"the branch was at `{data['repo_commit']}`; lane fh9, job 040). "
        "`python -m bench.dev5_report` refuses to run again.",
        "",
        f"- The {data['labels']} expressions are AI labels (two separate fresh Claude sessions from page pictures, a third "
        "settled the differences; data/LABELS.md, DEV-5). They are not human labels.",
        f"- Labels locked first: sha256 `{data['labels_sha256'][:16]}…` committed in `{data['lock_commit']}` at "
        f"{data['lock_time']}. This run started at {data['run_time']}, after the lock. Nobody who labeled saw engine output.",
        f"- {data['pages']} pages from {data['docs']} documents by {data['makers']} makers, none of them in DEV-3, DEV-4 or FROZEN C. "
        "Seed 20261251, written down before the pages were picked (data/worksheets5.py).",
        "- This number is honest only once. After lane fh4 fixes what this page shows, DEV-5 becomes practice like the rest.",
        "",
        f"## Default engine (mode `{data['default_mode']}`)",
        "",
        "Two ways to pair a label with a reading (docs/CONTRACTS.md, decided Dec 23, 2026, before this run): the same-height "
        "rule leads (label and reading boxes rebuilt with one letter height, bench/same_height.py, then the 0.50 cut); the "
        "old box rule (each box as it is, then the 0.50 cut) is printed beside it. What counts as right is the same in both.",
        "",
        *table_md("All DEV-5", default["same"], default["old"]),
        "",
        "95% ranges come from redrawing whole documents 2000 times (seed "
        f"{SEED}), so one hard document moves the range a lot.",
        "",
        f"- Engine readings with no label (same-height rule): {default['same']['extras']['all']} "
        f"({default['same']['extras']['on_pages_with_no_math']} on pages the labelers found no math on, "
        f"{default['same']['extras']['on_capped_pages']} on pages with more than 15 expressions). Old rule: "
        f"{default['old']['extras']['all']}.",
    ]
    if default["engine_errors"]:
        lines.append(f"- Files that stopped the engine (all their labels count as missed): "
                     + ", ".join(f"{d} ({e})" for d, e in default["engine_errors"].items()))
    w = data["written"]
    lines += ["", "## Written into the file", "",
              f"The fixer (engine/fix.py) wrote {w['written']} of {w['labels']} labeled expressions into the PDF as a Formula "
              "tag with the words (labels paired by the old box rule). Left out, by reason: "
              + (", ".join(f"{k} {v}" for k, v in w["left_because"].items()) or "none") + ".", "",
              "## By maker program", ""]
    for name, same_block in default["same"]["by_program"].items():
        old_block = default["old"]["by_program"][name]
        docs = same_block["docs"]
        lines += [f"### {name} ({len(docs)} document{'' if len(docs) == 1 else 's'}: {', '.join(docs)})", "",
                  *table_md(name, same_block, old_block), ""]
    lines += ["## By document (same-height rule)", "", "| document | program | labels | found | right, wording allowed | right | can't tell | "
              "missed | wrong but ok |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for doc, c in default["same"]["by_doc"].items():
        lines.append(f"| {doc} | {program(table[doc]['maker'])} | {c['labels']} | {c['found']} | {c['right_wording']} | "
                     f"{c['right']} | {c['cant_tell']} | {c['missed']} | {c['wrong_ok']} |")
    other = [r for r in results if r["mode"] != data["default_mode"]]
    for r in other:
        lines += ["", f"## Other mode (`{r['mode']}`), same run", "", *table_md(r["mode"], r["same"], r["old"])]
    lines += ["", "Every miss and every wrong but ok is sorted by cause, with a picture, in "
              "~/Hackathons/_data/forge/worksheets5/causes.md (outside git) for lane fh4.", ""]
    return "\n".join(lines)


def main():
    if OUT_JSON.exists():
        raise SystemExit("refusing: the first look already ran (docs/evidence/dev5-first-look.json exists)")
    labels, pages, table = load_inputs()
    lock_commit = git("log", "-1", "--format=%h", "--", str(LOCK.relative_to(REPO)))
    lock_time = git("log", "-1", "--format=%cd", "--date=iso", "--", str(LOCK.relative_to(REPO)))
    if not lock_commit or git("status", "--porcelain", "--", "bench/dev5.jsonl", "bench/dev5-labels.sha256"):
        raise SystemExit("refusing: the label lock is not committed")
    from engine.reader import ENGINE_MODE
    run_time = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    results = [score_mode(labels, pages, table, mode) for mode in MODES]
    default = next(r for r in results if r["mode"] == ENGINE_MODE)
    data = {"labels": len(labels), "pages": len(pages), "docs": len({p["doc"] for p in pages}),
            "makers": len({table[p["doc"]]["publisher"] for p in pages}),
            "fraction_style": STYLE, "seed": SEED, "resamples": RESAMPLES, "default_mode": ENGINE_MODE,
            "engine_commit": git("log", "-1", "--format=%h", "--", "engine"),
            "repo_commit": git("rev-parse", "--short", "HEAD"), "run_time": run_time,
            "labels_sha256": hashlib.sha256(LABELS.read_bytes()).hexdigest(), "lock_commit": lock_commit,
            "lock_time": lock_time, "written": written(labels, pages, default["full_list"]),
            "modes": {r["mode"]: {k: v for k, v in r.items() if k not in ("rows", "readings_list", "full_list")} for r in results}}
    RUN.mkdir(exist_ok=True)
    (RUN / "rows.json").write_text(json.dumps(
        {r["mode"]: {rule: [{"label": row["label"], "reading": row["reading"], "result": row["result"],
                             "wording_only": row["wording_only"]} for row in r["rows"][rule]] for rule in RULES}
         for r in results}, indent=1, default=str))
    (RUN / "readings.json").write_text(json.dumps({r["mode"]: r["readings_list"] for r in results}, default=str))
    OUT_JSON.write_text(json.dumps(data, indent=1, default=str) + "\n")
    OUT_MD.write_text(render(data, results, table))
    print(json.dumps({m: {rule: data["modes"][m][rule]["total"] for rule in RULES} for m in data["modes"]}),
          "written", data["written"]["written"])


if __name__ == "__main__":
    main()
