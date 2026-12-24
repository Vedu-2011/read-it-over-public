"""Dev only (fh4 job 050): for the sure readings a change lost, the reasons the reader now gives.

    .venv/bin/python -m engine.dev.why_lost /tmp/before.json /tmp/after.json

Practice files only, through engine/dev/sure_snapshot.py's list; frozen paths are refused.
"""
from __future__ import annotations

import json
import sys
import warnings
from collections import Counter, defaultdict
from pathlib import Path

from ..reader import read
from .tagged_survey import _safe, practice_jobs


def main() -> None:
    old, new = (json.loads(Path(p).read_text()) for p in sys.argv[1:3])
    gone = Counter(old) - Counter(new)
    by_page = defaultdict(set)
    for s in gone:
        head, speech = s.split(": ", 1)
        doc, page = head.rsplit(" p", 1)
        by_page[(doc, int(page))].add(speech)
    paths = {Path(p).stem: p for _, p, _ in practice_jobs()}
    why = Counter()
    for (doc, page), speeches in sorted(by_page.items()):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            rows = read(Path(_safe(Path(paths[doc]))).read_bytes(), doc=doc, pages=[page])
        for r in rows:
            if r["speech"] in speeches and r["status"] != "ok":
                reasons = "; ".join(r.get("problems") or [])
                why[reasons.split(":")[0] + ": " + reasons.split(":", 1)[-1][:70]] += 1
                print(f"{doc} p{page}: {r['speech'][:70]} | {reasons[:200]}")
    print()
    for k, n in why.most_common():
        print(n, k)


if __name__ == "__main__":
    main()
