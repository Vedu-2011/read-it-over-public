"""Run one engine on one practice file: write the fixed copy, the readings and the fix report.

    python outside_readers/fix_one.py <engine root> <in.pdf> <out folder> <name>

The engine root is the folder that holds engine/ (this repo, or an exported copy of another branch's engine).
Same defaults as `python -m engine fix` (teacher wording, finder both, rules mode).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    root, src, out, name = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    sys.path.insert(0, root)
    from engine.fix import fix
    from engine.reader import read

    data = src.read_bytes()
    readings = read(data, doc=src.name)
    fixed, report = fix(data, readings)
    with open(out / f"{name}.readings.jsonl", "w") as f:
        for r in readings:
            slim = {k: r.get(k) for k in ("id", "page", "bbox", "speech", "status", "why")}
            slim["glyph_text"] = "".join(g.get("ch") or "" for g in r.get("glyphs", []))
            f.write(json.dumps(slim, ensure_ascii=False) + "\n")
    (out / f"{name}.report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    (out / f"{name}.fixed.pdf").write_bytes(fixed)   # last, so a kept fixed file always has its own readings
    print(f"{name}: {len(readings)} readings, {len(report['formulas_written'])} written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
