"""Dev only (fh4 job 050): every sure reading on the practice files, saved, and what changed since a saved run.

    .venv/bin/python -m engine.dev.sure_snapshot --save /tmp/before.json
    .venv/bin/python -m engine.dev.sure_snapshot --against /tmp/before.json [--save /tmp/after.json]

Practice files only: every page of the DEV-3 worksheets and of the Massachusetts 2021-2024 and New York 2023 state
tests (the list in engine/dev/tagged_survey.py). Any path with "frozen" in it is refused before it is opened.
A reading is "doc p<page>: <speech>"; the same speech twice on one page counts twice.
"""
from __future__ import annotations

import argparse
import json
import warnings
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ..reader import read
from .tagged_survey import _safe, practice_jobs

WORKERS = 4


def _sure(job: tuple[str, str]) -> list[str]:
    doc, path = job
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rows = read(Path(_safe(Path(path))).read_bytes(), doc=doc)
    return [f"{doc} p{r['page']}: {r['speech']}" for r in rows if r["status"] == "ok"]


def snapshot() -> list[str]:
    jobs = [(Path(path).stem, path) for _, path, _ in practice_jobs()]
    with ProcessPoolExecutor(WORKERS) as pool:
        return sorted(s for part in pool.map(_sure, jobs) for s in part)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save")
    ap.add_argument("--against")
    a = ap.parse_args()
    now = snapshot()
    print(f"sure readings: {len(now)}")
    if a.save:
        Path(a.save).write_text(json.dumps(now, indent=0))
    if a.against:
        old = json.loads(Path(a.against).read_text())
        gone, new = Counter(old) - Counter(now), Counter(now) - Counter(old)
        print(f"before: {len(old)}  gone: {sum(gone.values())}  new: {sum(new.values())}")
        for s in sorted(gone.elements()):
            print("  - " + s)
        for s in sorted(new.elements()):
            print("  + " + s)


if __name__ == "__main__":
    main()
