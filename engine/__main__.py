"""Command line: python -m engine fix in.pdf -o out.pdf --report r.json   |   python -m engine read in.pdf"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .fix import fix
from .reader import read


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m engine", description="Find the math in a PDF and tag it.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fix", help="write a tagged copy of the PDF")
    f.add_argument("pdf")
    f.add_argument("-o", "--out", help="output PDF (default: <name>.fixed.pdf)")
    f.add_argument("--report", help="write the JSON report here")
    f.add_argument("--answers", help="JSON file {reading id: words} confirmed by a person")
    r = sub.add_parser("read", help="print one JSON reading per line")
    r.add_argument("pdf")
    for cmd in (f, r):
        cmd.add_argument("--fraction-style", choices=["teacher", "over"], default="teacher",
                         help='"teacher" says 3/4 as "three fourths" (default); "over" says "three over four"')
        cmd.add_argument("--finder", choices=["rules", "trained", "both"], default="both",
                         help='how to find the math: position rules, the trained finder, or both (default)')
        cmd.add_argument("--mode", choices=["rules", "model"], default="rules",
                         help='"rules" builds trees by hand-written rules (default); "model" uses the trained model')
    args = ap.parse_args(argv)

    src = Path(args.pdf)
    try:
        data = src.read_bytes()
    except OSError as err:
        print(f"Could not open {src}: {err.strerror}", file=sys.stderr)
        return 2
    try:
        readings = read(data, doc=src.name, fraction_style=args.fraction_style, mode=args.mode,
                        finder=args.finder)
    except Exception as err:   # a broken or unusual PDF: say so plainly instead of a stack trace
        print(f"Could not read the PDF {src.name}: {err}", file=sys.stderr)
        return 2
    if args.cmd == "read":
        for reading in readings:
            print(json.dumps(reading, ensure_ascii=False))
        return 0
    answers = json.loads(Path(args.answers).read_text()) if args.answers else {}
    fixed, report = fix(data, readings, answers)
    out = Path(args.out) if args.out else src.with_suffix(".fixed.pdf")
    out.write_bytes(fixed)
    report = {"input": src.name, "output": out.name, "readings": len(readings),
              "ok": sum(1 for x in readings if x["status"] == "ok"), **report}
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=2))
    print(f"{len(report['formulas_written'])} formulas tagged, {len(report['formulas_skipped'])} skipped -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
