"""DEV-3 at a glance while tuning: what happened to every labelled expression, in a few seconds.

    .venv/bin/python -m engine.dev.dev3 [--set dev4] [--mode model] [--show missed|cant_tell|wrong|right] [--doc sm35-5p23]
                                        [--save a.json] [--against a.json]

Same labels, matching and wording rules as bench/worksheets_report.py (which writes the evidence). DEV-3 is practice
data; load_inputs refuses every document that is not DEV-3. `--set dev4` does the same on DEV-4 (practice since its one
first look, docs/evidence/DEV4-FIRST-LOOK.md; bench/dev4_report.py checks its label lock and PDFs). `--set dev5` the same on DEV-5 (practice since its first look,
docs/evidence/DEV5-FIRST-LOOK.md; fh4 job 080). Two processes, so
the Mac stays usable.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bench.worksheets_report import DEV3, STYLE, counts, load_inputs, outcomes

from ..reader import read


def _folder(which: str) -> Path:
    if which == "dev4":
        from data.worksheets4 import WS4
        return WS4
    if which == "dev5":
        from data.worksheets5 import WS5
        return WS5
    return DEV3


def _inputs(which: str) -> tuple[list[dict], list[dict]]:
    if which == "dev4":
        from bench.dev4_report import load_inputs as dev4_inputs
        labels, pages, _ = dev4_inputs()
        return labels, pages
    if which == "dev5":
        from bench.dev5_report import load_inputs as dev5_inputs
        labels, pages, _ = dev5_inputs()
        return labels, pages
    return load_inputs()


def _read(job: tuple[str, list[int], str, str]) -> list[dict]:
    doc, pages, mode, which = job
    return read((_folder(which) / f"{doc}.pdf").read_bytes(), doc=doc, pages=pages, fraction_style=STYLE, mode=mode)


def run(mode: str = "rules", only: str | None = None, which: str = "dev3", rule: str = "old") -> tuple[list[dict], list[dict]]:
    """rule "old": the boxes as they are; "same": both boxes rebuilt with one letter-height rule (bench/same_height.py)."""
    labels, pages = _inputs(which)
    by_doc = defaultdict(set)
    for p in pages:
        if only in (None, p["doc"]):
            by_doc[p["doc"]].add(p["page"])
    jobs = [(doc, sorted(ps), mode, which) for doc, ps in sorted(by_doc.items())]
    with ProcessPoolExecutor(2) as pool:
        readings = [r for part in pool.map(_read, jobs) for r in part]
    labels = [lb for lb in labels if lb["doc"] in by_doc]
    if rule == "same":
        from bench.same_height import with_same_height
        pdf_of = lambda doc: (_folder(which) / f"{doc}.pdf").read_bytes()  # noqa: E731
        return outcomes(with_same_height(labels, pdf_of), with_same_height(readings, pdf_of), rule="same")
    return outcomes(labels, readings)


def _kind(row: dict) -> str:
    return "right" if row["wording_only"] else "wrong" if row["result"] == "wrong_ok" else row["result"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", dest="which", choices=("dev3", "dev4", "dev5"), default="dev3")
    ap.add_argument("--mode", default="rules")
    ap.add_argument("--doc")
    ap.add_argument("--show", nargs="*", default=["wrong"])
    ap.add_argument("--extras", action="store_true", help="list the ok readings that match no label")
    ap.add_argument("--save")
    ap.add_argument("--against")
    ap.add_argument("--rule", choices=("old", "same"), default="old",
                    help="old: label and reading boxes as they are; same: both rebuilt with one letter-height rule")
    a = ap.parse_args()
    rows, extras = run(a.mode, a.doc, a.which, a.rule)
    now = {f"{r['label']['doc']} {r['label']['id']}": [_kind(r), (r["reading"] or {}).get("speech")] for r in rows}
    ok = sorted(f"{r['doc']} p{r['page']}: {r['speech']}" for r in extras if r["status"] == "ok")
    for r in rows:
        if _kind(r) in a.show:
            got = r["reading"] or {}
            print(f"{_kind(r):9} {r['label']['doc']} {r['label']['id']} | {r['label']['speech']} | "
                  f"{got.get('speech')} | {'; '.join(got.get('problems') or [])[:230]}")
    if a.extras:
        print("\n".join("extra ok  " + line for line in ok))
    if a.save:
        Path(a.save).write_text(json.dumps({"labels": now, "extras_ok": ok}, indent=1) + "\n")
    if a.against:
        old = json.loads(Path(a.against).read_text())
        for k, v in now.items():
            if old["labels"].get(k, v) != v:
                print("CHANGED", k, old["labels"][k], "->", v)
        for line, n in (Counter(ok) - Counter(old["extras_ok"])).items():
            print("NEW EXTRA ok", n, line)
        for line, n in (Counter(old["extras_ok"]) - Counter(ok)).items():
            print("GONE EXTRA ok", n, line)
    print(a.mode, f"{a.rule} box rule", counts(rows), "extras:", len(extras), "of which ok:", len(ok))


if __name__ == "__main__":
    main()
