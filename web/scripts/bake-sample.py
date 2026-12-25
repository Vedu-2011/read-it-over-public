"""Makes the New York page's result ahead of time with the engine this site ships, so /fix shows the words in under 2 seconds
and the fixed PDF can be saved at once: the readings in both fraction styles, the fixed PDF, and its report.
The steps are the browser's own (web/public/py/session.py, as web/public/engine-worker.js calls it).
Run from web/public:  python ../scripts/bake-sample.py   (the /fix page checks the readings again with the live engine;
tests/engine/test_ready_sample.py and web/tests/e2e/ready-sample.spec.ts compare the ready PDF with a fresh one)."""
import json
import sys

SRC = "samples/ny2023-grade3-page9.pdf"
NAME = "New York 2023 Grade 3 math test, page 8.pdf"  # SAMPLE_NAME in web/components/player/useEngineDoc.ts
JSON_OUT = "samples/baked/ny2023-grade3-page9.json"
PDF_OUT = "samples/baked/ny2023-grade3-page9-fixed.pdf"


def make():
    """The readings in both styles, then the fixed PDF with nothing answered, nothing added and the first style."""
    sys.path[:0] = [".", "py"]
    import session

    with open(SRC, "rb") as f:
        data = f.read()
    s = session.open_pdf(data, NAME)
    assert s.count == 1
    readings = {style: s.read(1, style)["readings"] for style in ("teacher", "over")}
    # through JSON, as the browser hands them over
    fixed, report = s.fix(json.loads(json.dumps(readings["teacher"], ensure_ascii=False)), {}, [], [])
    with open("engine/manifest.json") as f:
        sha = json.load(f)["sha"]
    return json.dumps({"engine": sha, "readings": readings, "report": report}, ensure_ascii=False), fixed


if __name__ == "__main__":
    text, fixed = make()
    with open(JSON_OUT, "w", encoding="utf-8") as f:
        f.write(text)
    with open(PDF_OUT, "wb") as f:
        f.write(fixed)
    print(f"baked {JSON_OUT} and {PDF_OUT} ({len(fixed):,} bytes)")
