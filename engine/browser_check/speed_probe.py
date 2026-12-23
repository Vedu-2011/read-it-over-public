"""One file through the whole engine, timed. The same code runs on the desktop and in the browser (Pyodide), so the
two can be compared: same readings and same fixed PDF, bit for bit (the short hashes), and how long each took.
Desktop: .venv/bin/python -m engine.browser_check.speed_probe out.json file.pdf ..."""
import hashlib
import json
import sys
import time


def probe(data: bytes, mode: str = "rules") -> dict:
    from engine.fix import fix
    from engine.reader import read
    from pypdf import PdfReader
    import io
    pages = len(PdfReader(io.BytesIO(data)).pages)
    t = time.perf_counter()
    readings = read(data, "file.pdf", mode=mode)
    t_read = time.perf_counter() - t
    t = time.perf_counter()
    fixed, report = fix(data, readings)
    t_fix = time.perf_counter() - t
    return {"pages": pages, "readings": len(readings), "ok": sum(r["status"] == "ok" for r in readings),
            "formulas_written": len(report["formulas_written"]),
            "seconds_read": round(t_read, 2), "seconds_fix": round(t_fix, 2),
            "read_per_page": round(t_read / pages, 3), "read_and_fix_per_page": round((t_read + t_fix) / pages, 3),
            "sha_read": hashlib.sha256(json.dumps(readings, sort_keys=True).encode()).hexdigest()[:16],
            "sha_fixed": hashlib.sha256(fixed).hexdigest()[:16]}


if __name__ == "__main__":
    out = {}
    for path in sys.argv[2:]:
        out[path.split("/")[-1]] = probe(open(path, "rb").read())
        print(path.split("/")[-1], out[path.split("/")[-1]], flush=True)
    with open(sys.argv[1], "w") as f:
        json.dump(out, f, indent=1)
