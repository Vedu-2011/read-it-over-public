"""Which practice files the outside-reader check uses, and the guard that keeps frozen files out.

Only practice files: New York 2023 grades 3 to 8, Massachusetts 2021 to 2024 (grades 3 to 8 and 10), and the 17
DEV-3 worksheets (the `dev3` side of data/worksheets-files.csv). Every path is checked before it is opened.
"""
from __future__ import annotations

import csv
from pathlib import Path

DATA = Path.home() / "Hackathons" / "_data" / "forge"
REPO = Path(__file__).resolve().parents[1]
GRADES = (3, 4, 5, 6, 7, 8)


def dev3_docs() -> list[str]:
    with open(REPO / "data" / "worksheets-files.csv", newline="") as f:
        return sorted(row["doc"] for row in csv.DictReader(f) if row["split"] == "dev3")


def practice_files() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for g in GRADES:
        out[f"ny2023g{g}"] = DATA / f"ny2023g{g}.pdf"
    for year in (2021, 2022, 2023, 2024):
        for g in (*GRADES, 10):
            out[f"ma{year}g{g}"] = DATA / f"ma{year}g{g}.pdf"
    for doc in dev3_docs():
        out[doc] = DATA / "worksheets" / "dev3" / f"{doc}.pdf"
    for name, path in out.items():
        safe(path)
    return out


def safe(path: Path) -> Path:
    """Refuse anything under a frozen folder, and any worksheet that is not on the dev3 side."""
    resolved = path.resolve()
    parts = {p.lower() for p in resolved.parts}
    if "frozen" in parts or any("frozen" in p.lower() for p in resolved.parts):
        raise SystemExit(f"refusing a frozen path: {resolved}")
    dev3 = (DATA / "worksheets" / "dev3").resolve()
    if "worksheets" in resolved.parts and (resolved.parent != dev3 or resolved.stem not in dev3_docs()):
        raise SystemExit(f"refusing a worksheet that is not DEV-3 practice: {resolved}")
    return resolved
