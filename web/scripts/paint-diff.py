"""Finds dropped tiles in a paint-probe run: compares every rest frame from the screen stream with a clean still of the
same scene (by default the first time that scene was reached in the same run; --ref=<dir> uses another run's frames,
e.g. a run where the scene is known clean). A dropped tile is a large, straight-edged block that differs strongly.
usage: python3 scripts/paint-diff.py <probe outdir> [--ref=<other probe outdir>] [--sheet]
Writes <outdir>/diff.json and side-by-side pictures of the worst frames in <outdir>/worst/."""
import json, os, sys
import numpy as np
from PIL import Image

BLOCK = 16            # px of the (downscaled) frame per block
STRONG = 38           # mean gray difference that counts as a changed block
MISSING_BLOCKS = 12   # this many strongly changed blocks touching each other = a missing piece


def load(p):
    im = Image.open(p).convert("L")
    im = im.resize((im.width // 2, im.height // 2))
    return np.asarray(im, dtype=np.int16)


def worst_region(a, b):
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    d = np.abs(a[:h, :w] - b[:h, :w])
    gh, gw = h // BLOCK, w // BLOCK
    g = d[: gh * BLOCK, : gw * BLOCK].reshape(gh, BLOCK, gw, BLOCK).mean(axis=(1, 3))
    bad = g > STRONG
    # biggest 4-connected group of strongly changed blocks
    seen = np.zeros_like(bad)
    best = 0
    for y in range(gh):
        for x in range(gw):
            if not bad[y, x] or seen[y, x]:
                continue
            stack, n = [(y, x)], 0
            seen[y, x] = True
            while stack:
                cy, cx = stack.pop()
                n += 1
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    if 0 <= ny < gh and 0 <= nx < gw and bad[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            best = max(best, n)
    return int(best), float(d.mean())


def main():
    out = sys.argv[1]
    ref_dir = next((a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith("--ref=")), None)
    rest = os.path.join(out, "rest")
    files = sorted(f for f in os.listdir(rest) if f.endswith(".jpg"))
    refs = {}
    if ref_dir:
        for f in sorted(os.listdir(os.path.join(ref_dir, "rest"))):
            refs.setdefault(f.split("-", 1)[1], os.path.join(ref_dir, "rest", f))
    rows = []
    for f in files:
        stop = f.split("-", 1)[1]
        if stop not in refs:
            refs[stop] = os.path.join(rest, f)
            continue
        blocks, mean = worst_region(load(refs[stop]), load(os.path.join(rest, f)))
        rows.append({"file": f, "stop": stop[:-4], "missingBlocks": blocks, "meanDiff": round(mean, 2), "broken": blocks >= MISSING_BLOCKS})
    os.makedirs(os.path.join(out, "worst"), exist_ok=True)
    for r in sorted(rows, key=lambda r: -r["missingBlocks"])[:6]:
        if not r["broken"]:
            break
        a = Image.open(refs[r["file"].split("-", 1)[1]]).convert("RGB")
        b = Image.open(os.path.join(rest, r["file"])).convert("RGB")
        both = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), "white")
        both.paste(a, (0, 0)); both.paste(b, (a.width, 0))
        both.save(os.path.join(out, "worst", r["file"]))
    broken = [r for r in rows if r["broken"]]
    summary = {"compared": len(rows), "broken": len(broken), "brokenStops": sorted({r["stop"] for r in broken}), "worst": max((r["missingBlocks"] for r in rows), default=0), "rows": rows}
    json.dump(summary, open(os.path.join(out, "diff.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}))


main()
