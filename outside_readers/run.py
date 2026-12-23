"""One command: fix every practice file with one engine commit, read before and after with outside programs, compare.

    ~/Hackathons/ForgeHacks/.venv/bin/python -m outside_readers.run                  # this worktree's engine
    ~/Hackathons/ForgeHacks/.venv/bin/python -m outside_readers.run --engine origin/tagged
    options: --out DIR (default /tmp/fh12-outside/<engine>), --only a,b  --no-chrome  --jobs 3  --fresh

Readers are programs that are not ours: pdf.js (Firefox), PDFium (Chrome's PDF library), macOS PDFKit and
CoreGraphics, Chrome's PDF accessibility tree, qpdf --check and veraPDF. Poppler, MuPDF and Ghostscript are looked
for and reported missing if absent; nothing is installed. Output: <out>/results.json and <out>/tables.md.
Never opens frozen files: every path goes through files.safe().
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from outside_readers import analyse
from outside_readers.files import REPO, practice_files, safe

HERE = Path(__file__).resolve().parent
WANTED = ["pdfinfo", "pdftotext", "pdftoppm", "mutool", "gs", "qpdf", "verapdf", "node", "swiftc"]
NEEDED = ["qpdf", "verapdf", "node", "swiftc"]
OUTPUTS = ["pdfjs.json", "pdfium.json", "pdfium-pixels.json", "apple.json", "chrome.json", "checkers.json",
           "results.json", "summary.json", "tables.md"]


def git(*args: str) -> str:
    p = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f"this check needs a git checkout of the repo (git {' '.join(args)}: {p.stderr.strip()})")
    return p.stdout


def engine_root(ref: str | None, out: Path) -> tuple[Path, str]:
    """This worktree's engine, or the engine/ folder of another git ref exported into the out folder."""
    if not ref:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "engine"], cwd=REPO, capture_output=True,
                               text=True).stdout.strip()
        return REPO, sha + ("+uncommitted engine changes" if dirty else "")
    sha = subprocess.run(["git", "rev-parse", ref], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
    dest = out / "engine-src"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    blob = subprocess.run(["git", "archive", sha, "engine"], cwd=REPO, capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
        tar.extractall(dest, filter="data")
    return dest, sha


def engine_tree(ref: str | None) -> str:
    """git's hash of the engine/ folder; with uncommitted engine changes, plus a hash of those changes."""
    tree = git("rev-parse", f"{ref or 'HEAD'}:engine").strip()
    if ref:
        return tree
    changes = git("diff", "HEAD", "--", "engine").encode()
    for name in git("ls-files", "--others", "--exclude-standard", "--", "engine").split():
        changes += name.encode() + (REPO / name).read_bytes()
    return tree + ("+changes-" + hashlib.sha1(changes).hexdigest()[:12] if changes else "")


def fix_all(root: Path, names: dict[str, Path], files: Path, jobs: int, fresh: bool) -> dict[str, str]:
    def one(item):
        name, src = item
        safe(src)
        orig, fixed = files / f"{name}.orig.pdf", files / f"{name}.fixed.pdf"
        if not orig.exists():
            shutil.copyfile(src, orig)
        if fixed.exists() and not fresh:
            return name, "kept"
        fixed.unlink(missing_ok=True)   # a fix that fails must not leave an older fixed file behind
        p = subprocess.run([sys.executable, str(HERE / "fix_one.py"), str(root), str(orig), str(files), name],
                           capture_output=True, text=True)
        return name, (p.stdout.strip() or p.stderr.strip()[-300:])
    with ThreadPoolExecutor(jobs) as pool:
        return dict(pool.map(one, names.items()))


def qpdf(path: Path) -> dict:
    p = subprocess.run(["qpdf", "--check", str(path)], capture_output=True, text=True)
    lines = (p.stdout + p.stderr).splitlines()
    return {"exit": p.returncode, "warnings": sorted(l for l in lines if "WARNING" in l.upper())}


def vera(path: Path) -> dict:
    p = subprocess.run(["verapdf", "-f", "ua1", "--format", "json", "--maxfailuresdisplayed", "1", str(path)],
                       capture_output=True, text=True)
    try:
        data = json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"error": (p.stderr or p.stdout)[-300:]}
    rules, checks, per_rule = set(), 0, {}
    for job in data["report"]["jobs"]:
        for result in job.get("validationResult") or []:
            for rule in result["details"]["ruleSummaries"]:
                if rule["status"] == "failed":
                    key = f"{rule['clause']}-{rule['testNumber']}"
                    rules.add(key)
                    checks += rule.get("failedChecks", 0)
                    per_rule[key] = per_rule.get(key, 0) + rule.get("failedChecks", 0)
        if job.get("taskException") or job.get("taskResult", {}).get("exception"):
            return {"error": str(job.get("taskException") or job["taskResult"])[:300]}
    return {"failed_rules": sorted(rules), "failed_checks": checks, "failed_checks_by_rule": per_rule}


def run_readers(out: Path, pairs: list[tuple[Path, Path]], jobs: int, chrome: bool, fresh: bool) -> list[str]:
    every = [str(p) for pair in pairs for p in pair]
    tasks = {}
    node = shutil.which("node")

    def need(name):
        return fresh or not (out / name).exists()

    if need("pdfjs.json"):
        tasks["pdfjs"] = [node, str(HERE / "pdfjs_read.mjs"), str(out / "pdfjs.json"), *every]
    if need("pdfium.json"):
        tasks["pdfium"] = [sys.executable, str(HERE / "pdfium_read.py"), str(out / "pdfium.json"), *every]
    if need("pdfium-pixels.json"):
        tasks["pdfium-pixels"] = [sys.executable, str(HERE / "pdfium_pixels.py"), str(out / "pdfium-pixels.json"),
                                  *every]
    if need("apple.json"):
        binary = out / "bin" / "apple_read"
        binary.parent.mkdir(exist_ok=True)
        subprocess.run(["swiftc", "-O", "-o", str(binary), str(HERE / "apple_read.swift")], check=True)
        tasks["apple"] = [str(binary), str(out / "apple.json"), *every]
    if chrome and need("chrome.json"):
        tasks["chrome"] = [node, str(HERE / "chrome_ax.mjs"), str(out / "chrome.json"), *every]

    failed = []

    def go(item):
        name, cmd = item
        p = subprocess.run(cmd, capture_output=True, text=True)
        print(f"  {name}: exit {p.returncode} {p.stdout.strip()[-200:]} {p.stderr.strip()[-300:]}", flush=True)
        if p.returncode:
            failed.append(name)
            (out / f"{name}.json").unlink(missing_ok=True)   # never keep half a reader's output
    with ThreadPoolExecutor(max(len(tasks), 1)) as pool:
        futures = [pool.submit(go, t) for t in tasks.items()]
        if need("checkers.json"):
            with ThreadPoolExecutor(jobs) as inner:
                q = dict(zip(every, inner.map(lambda f: qpdf(Path(f)), every)))
                v = dict(zip(every, inner.map(lambda f: vera(Path(f)), every)))
            (out / "checkers.json").write_text(json.dumps(
                {"qpdf": {Path(k).name: x for k, x in q.items()},
                 "verapdf": {Path(k).name: x for k, x in v.items()}}, indent=1))
            print("  qpdf + veraPDF done", flush=True)
        for f in futures:
            f.result()
    return failed


def versions() -> dict:
    def first_line(cmd):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return ((p.stdout or p.stderr).strip().splitlines() or [""])[0]
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"failed: {e}"
    found = {t: shutil.which(t) for t in WANTED}
    return {"tools": found, "qpdf": first_line(["qpdf", "--version"]) if found["qpdf"] else None,
            "verapdf": first_line(["verapdf", "--version"]) if found["verapdf"] else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", help="git ref whose engine/ to use (default: this worktree)")
    ap.add_argument("--out")
    ap.add_argument("--only")
    ap.add_argument("--no-chrome", action="store_true")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--fresh", action="store_true")
    args = ap.parse_args()

    missing = [t for t in NEEDED if not shutil.which(t)]
    if missing:
        raise SystemExit(f"this check needs {', '.join(missing)} on the PATH (nothing is installed for you)")
    label = (args.engine or "worktree").replace("/", "-")
    out = Path(args.out or f"/tmp/fh12-outside/{label}")
    files = out / "files"
    files.mkdir(parents=True, exist_ok=True)
    names = practice_files()
    absent = [str(v) for v in names.values() if not v.exists()]
    if absent:
        raise SystemExit(f"{len(absent)} practice PDFs are not on this computer (they live outside the repo, in "
                         f"~/Hackathons/_data/forge), e.g. {absent[0]}")
    if args.only:
        names = {k: v for k, v in names.items() if k in args.only.split(",")}
    # Saved fixes and reader output are reused only when stamp.json says they came from the same engine/ folder and
    # files. The stamp is removed before anything is redone and written again only once every fix is done, so a run
    # that stops halfway never leaves another engine's files under a matching stamp.
    stamp = {"engine_tree": engine_tree(args.engine), "files": sorted(names)}
    saved = json.loads((out / "stamp.json").read_text()) if (out / "stamp.json").exists() else None
    if not args.fresh and saved != stamp:
        if saved or any(files.iterdir()):
            print("  saved output is for another engine or file list, or has no stamp: starting fresh", flush=True)
        args.fresh = True
    if args.fresh:
        for name in ["stamp.json", *OUTPUTS]:
            (out / name).unlink(missing_ok=True)
    root, sha = engine_root(args.engine, out)
    print(f"engine {sha} from {root}; {len(names)} practice files -> {out}", flush=True)

    fixed = fix_all(root, names, files, args.jobs, args.fresh)
    bad = {k: v for k, v in fixed.items() if not (files / f"{k}.fixed.pdf").exists()}
    for k, v in bad.items():
        print(f"  FIX FAILED {k}: {v}")
    (out / "stamp.json").write_text(json.dumps(stamp))
    pairs = [(files / f"{k}.orig.pdf", files / f"{k}.fixed.pdf") for k in names if k not in bad]
    failed = run_readers(out, pairs, args.jobs, not args.no_chrome, args.fresh)
    if failed:
        print(f"READER FAILED: {', '.join(failed)} (see the lines above). Nothing was compared; run the same command "
              "again to retry only the failed readers.", flush=True)
        return 1

    result = analyse.analyse(out, [k for k in names if k not in bad])
    result.update({"engine": sha, "engine_ref": args.engine or "worktree", "engine_tree": stamp["engine_tree"],
                   "versions": versions(),
                   "fix_failed": bad})
    (out / "results.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
    (out / "summary.json").write_text(json.dumps(analyse.summary(result), indent=1, ensure_ascii=False))
    (out / "tables.md").write_text(analyse.tables(result))
    print((out / "tables.md").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
