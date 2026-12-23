"""Bakes the New York page result with the engine this site ships, so /fix shows it in under 2 seconds.
Run from web/public:  python ../scripts/bake-sample.py   (the /fix page checks it again with the live engine)."""
import json, sys
sys.path.insert(0, ".")
import engine
from engine.fix import fix

src = "samples/ny2023-grade3-page9.pdf"
name = "New York 2023 Grade 3 math test, page 9.pdf"
b = open(src, "rb").read()
out = {st: engine.read(b, doc=name, fraction_style=st) for st in ("teacher", "over")}
_, report = fix(b, out["teacher"], {})
sha = json.load(open("engine/manifest.json"))["sha"]
json.dump({"engine": sha, "readings": out, "report": report}, open("samples/baked/ny2023-grade3-page9.json", "w"), ensure_ascii=False)
print("baked", len(out["teacher"]), "readings with engine", sha)
