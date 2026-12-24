"""Polite fetcher. Reads robots.txt first, one request at a time per site, 3 s apart.

  fetch.py page URL [--grep REGEX] [--text] [--max N]   list links on a page (or its text)
  fetch.py pdf  URL                                     save a PDF in the temp folder, print its path

A 403, a login, a CAPTCHA or a robots block closes that site for the rest of the survey.
Every request is written to requests.csv.
"""
import argparse, csv, fcntl, hashlib, json, os, re, sys, time
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit, quote, unquote
import requests
from bs4 import BeautifulSoup
from protego import Protego

UA = "Mozilla/5.0 (compatible; pdf-structure-survey/1.0)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.environ.get("SURVEY_TMP", "/tmp/fh7-010")
HOSTS, FILES = os.path.join(TMP, "hosts"), os.path.join(TMP, "pdf")
LOG = os.path.join(ROOT, "requests.csv")
MAX_BYTES = 200_000_000
WALL = re.compile(r"_Incapsula_Resource|cf-chl-|cf_chl_opt|Just a moment\.\.\.|Request Rejected|px-captcha|"
                  r"g-recaptcha-response|hcaptcha\.com/1/api|awswaf|Pardon Our Interruption|Access Denied", re.I)


class Stop(Exception):
    pass


def log(host, url, status, n, note=""):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        w = csv.writer(f)
        if new and f.tell() == 0:
            w.writerow(["utc", "host", "url", "status", "bytes", "note"])
        w.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), host, url, status, n, note])


def raw(url, st, stream=False):
    """One request on a host whose lock is held. Never follows redirects by itself."""
    wait = st.get("last", 0) + max(3.0, st.get("delay", 0)) - time.time()
    if wait > 0:
        time.sleep(wait)
    try:
        return requests.get(url, headers={"User-Agent": UA, "Accept": "*/*"}, timeout=(20, 90),
                            allow_redirects=False, stream=stream)
    finally:
        st["last"] = time.time()


def read_robots(origin, host, st):
    url = origin + "/robots.txt"
    try:
        for _ in range(5):
            r = raw(url, st)
            log(host, url, r.status_code, len(r.content), "robots")
            if r.status_code in (301, 302, 303, 307, 308):
                nxt = urljoin(url, r.headers.get("location", ""))
                url = nxt
                continue
            break
    except requests.RequestException as e:
        log(host, url, "ERR", 0, "robots " + type(e).__name__)
        st["blocked"] = "robots.txt could not be read (%s)" % type(e).__name__
        return
    if r.status_code == 200:
        if WALL.search(r.text[:20000]):
            st["blocked"] = "robots.txt is behind a bot check"
        else:
            st["robots"] = r.text
    elif r.status_code in (404, 410):
        st["robots"] = ""
    else:
        st["blocked"] = "robots.txt gave HTTP %s" % r.status_code


def allowed(st, url):
    p = Protego.parse(st.get("robots", ""))
    d = [x for x in (p.crawl_delay(UA), p.crawl_delay("Claude-User")) if x]
    st["delay"] = max([float(x) for x in d], default=0)
    return p.can_fetch(url, UA) and p.can_fetch(url, "Claude-User")


def get(url, hop=0):
    """Fetch one URL under the rules; follows redirects by re-checking every new site."""
    if hop > 6:
        raise Stop("too many redirects")
    s = urlsplit(url)
    if s.scheme not in ("http", "https"):
        raise Stop("not a web link")
    url = quote(url.split("#")[0], safe="%/:=&?~#+!$,;'@()*[]")
    host, origin = s.netloc.lower(), "%s://%s" % (s.scheme, s.netloc)
    os.makedirs(HOSTS, exist_ok=True)
    path = os.path.join(HOSTS, re.sub(r"[^a-z0-9.-]", "_", host) + ".json")
    with open(path, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        st = json.loads(f.read() or "{}")

        def save():
            f.seek(0); f.truncate(); f.write(json.dumps(st)); f.flush()
        try:
            if "robots" not in st and "blocked" not in st:
                read_robots(origin, host, st)
            if "blocked" in st:
                raise Stop("SITE CLOSED: %s: %s" % (host, st["blocked"]))
            if not allowed(st, url):
                log(host, url, "ROBOTS", 0, "robots.txt disallows; not requested")
                raise Stop("ROBOTS disallows %s" % url)
            try:
                r = raw(url, st, stream=True)
                body = b""
                if r.status_code == 200:
                    for part in r.iter_content(1 << 16):
                        body += part
                        if len(body) > MAX_BYTES:
                            raise Stop("over 200 MB")
                st["last"] = time.time()
                r.close()
            except requests.RequestException as e:
                log(host, url, "ERR", 0, type(e).__name__)
                raise Stop("ERROR %s on %s" % (type(e).__name__, url))
            log(host, url, r.status_code, len(body))
            if r.status_code in (401, 403, 407, 429):
                st["blocked"] = "HTTP %s on %s" % (r.status_code, url)
                raise Stop("SITE CLOSED: " + st["blocked"])
            if r.status_code == 200 and not body.startswith(b"%PDF") and len(body) < 60000 \
                    and WALL.search(body.decode("utf8", "replace")):
                st["blocked"] = "bot check page on " + url
                raise Stop("SITE CLOSED: " + st["blocked"])
        finally:
            save()
    if r.status_code in (301, 302, 303, 307, 308):
        return get(urljoin(url, r.headers.get("location", "")), hop + 1)
    if r.status_code != 200:
        raise Stop("HTTP %s on %s" % (r.status_code, url))
    return url, r.headers, body


def main():
    a = argparse.ArgumentParser()
    a.add_argument("what", choices=["page", "pdf"]); a.add_argument("url")
    a.add_argument("--grep", default=""); a.add_argument("--text", action="store_true")
    a.add_argument("--max", type=int, default=150)
    o = a.parse_args()
    try:
        url, head, body = get(o.url)
    except Stop as e:
        print("STOP:", e); return 2
    if o.what == "pdf":
        if b"%PDF" not in body[:1024]:
            print("STOP: not a PDF (%s) at %s" % (head.get("content-type"), url)); return 3
        os.makedirs(FILES, exist_ok=True)
        sha = hashlib.sha256(body).hexdigest()
        p = os.path.join(FILES, sha + ".pdf")
        with open(p, "wb") as f:
            f.write(body)
        print(json.dumps({"path": p, "sha256": sha, "bytes": len(body), "final_url": url}))
        return 0
    if body.startswith(b"%PDF"):
        print("This is a PDF, not a page:", url); return 0
    soup = BeautifulSoup(body, "html.parser")
    print("PAGE", url, "| title:", (soup.title.get_text(" ", strip=True) if soup.title else "")[:150])
    rx = re.compile(o.grep, re.I) if o.grep else None
    if o.text:
        lines = [x for x in (re.sub(r"\s+", " ", t).strip() for t in soup.get_text("\n").split("\n")) if x]
        lines = [x for x in lines if not rx or rx.search(x)]
        print("\n".join(x[:300] for x in lines[:o.max])); return 0
    seen, out = set(), []
    for t in soup.find_all(["a", "iframe", "option"]):
        h = t.get("href") or t.get("src") or t.get("value") or ""
        if not h or h.startswith(("#", "javascript", "mailto", "tel:")):
            continue
        if t.name == "option" and "/" not in h:
            continue
        u = urljoin(url, h.strip()); x = re.sub(r"\s+", " ", t.get_text(" ", strip=True))[:120]
        if (u, x) in seen or (rx and not rx.search(unquote(u) + " " + x)):
            continue
        seen.add((u, x)); out.append((x, u))
    for x, u in out[:o.max]:
        print("-", x, "=>", u)
    print("%d links shown of %d matching" % (min(len(out), o.max), len(out)))


if __name__ == "__main__":
    sys.exit(main())
