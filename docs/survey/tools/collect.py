"""Download every picked PDF (politely, sites side by side, one file at a time per site), count it, keep the counts.

Reads picks/*.json, writes counts.json (by link) and leaves the PDFs in the temp folder until --clean is run by hand.
Sealed files (see METHOD.md) are counted in numbers-only mode.
"""
import glob, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "counts.json")


def sealed(state, year):
    y = str(year)
    return state == "OK" or state == "MA" and "2025" in y or state == "NY" and ("2024" in y or "2025" in y)


def run(*a):
    p = subprocess.run([sys.executable, "-W", "ignore", *a], capture_output=True, text=True, timeout=900)
    return p.stdout.strip()


def one(job):
    url, seal = job
    got = run(os.path.join(HERE, "fetch.py"), "pdf", url)
    if not got.startswith("{"):
        return url, {"error": got}
    d = json.loads(got)
    m = run(os.path.join(HERE, "measure.py"), d["path"], *(["--sealed"] if seal else []))
    d.pop("path")
    d.update(checked=str(date.today()), sealed=seal, **(json.loads(m) if m.startswith("{") else {"error": "could not be counted: " + m[-200:]}))
    return url, d


def main():
    done = json.load(open(OUT)) if os.path.exists(OUT) else {}
    hosts = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "picks", "*.json"))):
        p = json.load(open(f))
        for s in p["slots"].values():
            if s["status"] == "picked" and s["pdf_url"] not in done:
                job = (s["pdf_url"], sealed(p["state"], s["year"]))
                q = hosts.setdefault(urlsplit(s["pdf_url"]).netloc, [])
                if job not in q:
                    q.append(job)
    with ThreadPoolExecutor(8) as ex:
        for res in ex.map(lambda q: [one(j) for j in q], hosts.values()):
            for url, d in res:
                done[url] = d
                print(url[-70:], d.get("sha256", "")[:8], {k: v for k, v in d.items() if k in ("error", "pages", "tagged", "formula_tags", "formula_with_words", "figures_with_alt", "other_tags_with_words", "marked_text_with_words", "mathml_tags", "mathml_files", "pages_no_text")})
            json.dump(done, open(OUT, "w"), indent=1, ensure_ascii=False)


main()
