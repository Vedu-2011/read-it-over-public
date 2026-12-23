"""Finds dropped tiles in a paint-probe run: compares every rest frame from the screen stream (what was really shown)
with the page screenshot taken right after it (shot/: every tile drawn fresh, so it is what the scene should look like).
Without shot/ (older runs), or with --first, it compares with the first time the same scene was reached in the same
direction instead; --ref=<dir> uses another run's frames. A dropped tile is a large block that differs strongly.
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
    im = im.resize((1512, 860))
    return np.asarray(im, dtype=np.int16)


def worst_region(a, b, live=()):
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    d = np.abs(a[:h, :w] - b[:h, :w])
    for x, y, bw, bh in live:  # CSS px boxes of live 3D canvases (frames are 1512x860 CSS px here)
        d[max(0, y - 8): max(0, y + bh + 8), max(0, x - 8): max(0, x + bw + 8)] = 0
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
    shots = os.path.join(out, "shot")
    use_shots = os.path.isdir(shots) and "--first" not in sys.argv
    refs = {}
    if ref_dir:
        for f in sorted(os.listdir(os.path.join(ref_dir, "rest"))):
            refs.setdefault(("dn-" if int(f[1:4]) % 2 == 0 else "up-") + f.split("-", 1)[1], os.path.join(ref_dir, "rest", f))
    # live canvas boxes per rest frame, from log.jsonl (or --masks-from=<run> for older runs without them, by stop name)
    live, masks_dir = {}, next((a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith("--masks-from=")), None)
    for d in [masks_dir, out]:
        if d and os.path.exists(os.path.join(d, "log.jsonl")):
            for line in open(os.path.join(d, "log.jsonl")):
                r = json.loads(line)
                if "live" in r:
                    live[r["file"]] = r["live"]
                    live.setdefault(r["stop"], r["live"])
    rows = []
    for f in files:
        # same scene AND same scroll direction (even passes go down, odd go up): scroll-driven scenes differ by direction
        stop = ("dn-" if int(f[1:4]) % 2 == 0 else "up-") + f.split("-", 1)[1]
        if use_shots and os.path.exists(os.path.join(shots, f)):
            refs[f] = os.path.join(shots, f)
            stop = f
        if stop not in refs:
            refs[stop] = os.path.join(rest, f)
            continue
        boxes = live.get(f) or live.get(f.split("-", 1)[1][:-4]) or []
        blocks, mean = worst_region(load(refs[stop]), load(os.path.join(rest, f)), boxes)
        rows.append({"file": f, "stop": f.split("-", 1)[1][:-4], "ref": os.path.relpath(refs[stop], out), "missingBlocks": blocks, "meanDiff": round(mean, 2), "broken": blocks >= MISSING_BLOCKS})
    os.makedirs(os.path.join(out, "worst"), exist_ok=True)
    for r in sorted(rows, key=lambda r: -r["missingBlocks"])[:6]:
        if not r["broken"]:
            break
        a = Image.open(os.path.join(out, r["ref"])).convert("RGB").resize((1512, 860))
        b = Image.open(os.path.join(rest, r["file"])).convert("RGB").resize((1512, 860))
        both = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), "white")
        both.paste(a, (0, 0)); both.paste(b, (a.width, 0))
        both.save(os.path.join(out, "worst", r["file"]))
    broken = [r for r in rows if r["broken"]]
    summary = {"compared": len(rows), "broken": len(broken), "brokenStops": sorted({r["stop"] for r in broken}), "worst": max((r["missingBlocks"] for r in rows), default=0), "rows": rows}
    json.dump(summary, open(os.path.join(out, "diff.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}))


main()
