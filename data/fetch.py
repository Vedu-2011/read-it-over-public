"""Fetch the verified public release links in SOURCES.csv into the local corpus."""

import argparse
import csv
from datetime import date
import hashlib
import http.client
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit

ROOT = Path.home() / "Hackathons" / "_data" / "forge"
CONTROL = ROOT.parents[1] / "shared" / "CONTROL.md"
MANIFEST = Path(__file__).with_name("SOURCES.csv")
CAP = 300_000_000
MIN_FREE = 8 * 1024**3
BLOCKED = {401, 403, 407, 429, 451, 503}
HOSTS = {
    "www.doe.mass.edu": ("ma", 15),
    "www.nysedregents.org": ("ny", 10),
}
FIELDS = ["doc", "publisher", "grade", "year", "language", "split", "url",
          "release_page", "accessed", "sha256", "bytes", "status"]
USER_AGENT = "ReadItOver/1.0 (user-directed educational PDF accessibility research)"


class AccessBlocked(Exception):
    pass


def split_for(doc: str) -> str:
    match = re.fullmatch(r"(ma|ny)(\d{4})g(3|4|5|6|7|8|10)", doc)
    if not match:
        raise ValueError(f"Unknown source document {doc!r}")
    state, year, grade = match.groups()
    year = int(year)
    if state == "ma":
        if year == 2025:
            return "frozen_a"
        if year == 2024:
            return "dev" if grade == "10" else "information"
        if year in {2019, 2021, 2022, 2023}:
            return "train"
    elif year in {2024, 2025} and grade != "10":
        return "frozen_b"
    elif year == 2023 and grade != "10":
        return "dev" if grade == "3" else "audit"
    raise ValueError(f"Unknown source document {doc!r}")


def rows_from(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        doc = row["doc"]
        url = urlsplit(row["url"])
        if (split_for(doc) != row["split"] or url.scheme != "https"
                or url.netloc not in HOSTS or HOSTS[url.netloc][0] != doc[:2]
                or not url.path.lower().endswith(".pdf")):
            raise ValueError(f"Invalid source row for {doc}")
    if len({row["doc"] for row in rows}) != len(rows):
        raise ValueError("Duplicate source document in manifest")
    return rows


def source_path(root: Path, doc: str) -> Path:
    directory = root / "frozen" if split_for(doc).startswith("frozen_") else root
    return directory / f"{doc}.pdf"


def save_rows(path: Path, rows: list[dict[str, str]]) -> None:
    staging = path.with_suffix(".csv.new")
    with staging.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    staging.replace(path)


def existing_record(path: Path, row: dict[str, str]) -> None:
    with path.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    if row["sha256"] and row["sha256"] != checksum:
        raise ValueError(f"{path.name}: SHA-256 mismatch")
    row.update(sha256=checksum, bytes=str(path.stat().st_size),
               accessed=row["accessed"] or date.today().isoformat(), status="ready")


def download(url: str, part: Path, allowance: int) -> None:
    """Resume only when the server supplies a matching byte range."""
    offset = part.stat().st_size if part.exists() else 0
    cmd = ["/usr/bin/curl", "--silent", "--show-error", "--include", "--http1.1",
           "--max-time", "90", "--user-agent", USER_AGENT, "--", url]
    if offset:
        cmd[1:1] = ["--range", f"{offset}-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as client:
        try:
            status_line = client.stdout.readline()
            code = int(status_line.split()[1])
            headers = http.client.parse_headers(client.stdout)
            if code in BLOCKED:
                raise AccessBlocked(f"HTTP {code}")
            if code == 416 and offset and headers.get("Content-Range") == f"bytes */{offset}":
                return
            if code != (206 if offset else 200):
                raise ValueError(f"HTTP {code}" + (" while resuming" if offset else ""))
            remaining = headers.get("Content-Length")
            if offset:
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", headers.get("Content-Range", ""))
                if not match or int(match[1]) != offset or int(match[2]) + 1 != int(match[3]):
                    raise ValueError("Unexpected Content-Range")
                remaining = str(int(match[3]) - offset)
            if remaining is not None and int(remaining) > allowance:
                raise ValueError("300 MB corpus cap would be exceeded")
            initial = b"" if offset else client.stdout.read(5)
            if not offset and initial != b"%PDF-":
                raise AccessBlocked("Response is not a PDF (possible access challenge)")
            written = len(initial)
            if written > allowance:
                raise ValueError("300 MB corpus cap would be exceeded")
            with part.open("ab" if offset else "xb") as stream:
                stream.write(initial)
                while chunk := client.stdout.read(65_536):
                    if written + len(chunk) > allowance:
                        raise ValueError("300 MB corpus cap would be exceeded")
                    stream.write(chunk)
                    written += len(chunk)
            if client.wait() or (remaining is not None and written != int(remaining)):
                raise ValueError("Transfer interrupted. Partial file preserved for resume.")
        except (IndexError, ValueError) as exc:
            if not status_line:
                raise ValueError("No HTTP response") from exc
            raise
        finally:
            if client.poll() is None:
                client.terminate()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    rows = rows_from(args.manifest)
    args.root.mkdir(parents=True, exist_ok=True)
    total = sum(path.stat().st_size for path in args.root.rglob("*")
                if path.is_file() and path.suffix in {".pdf", ".part", ".verified"})
    blocked = {urlsplit(row["url"]).netloc for row in rows if row["status"].startswith("blocked:")}
    last_at = float("-inf")
    last_by_host = {}
    failures = 0
    pending = list(rows)
    while pending:
        row = min(pending, key=lambda entry: last_by_host.get(
            urlsplit(entry["url"]).netloc, float("-inf")
        ) + HOSTS[urlsplit(entry["url"]).netloc][1])
        pending.remove(row)
        dest = source_path(args.root, row["doc"])
        host = urlsplit(row["url"]).netloc
        if dest.is_file() and row["sha256"]:
            try:
                existing_record(dest, row)
            except ValueError as exc:
                print(exc, file=sys.stderr)
                failures += 1
            continue
        if host in blocked:
            failures += 1
            continue
        if CONTROL.is_file() and CONTROL.read_text().splitlines()[0] == "STATE: PAUSE":
            print("Paused by CONTROL.md", file=sys.stderr)
            return 1
        if shutil.disk_usage(args.root).free < MIN_FREE or total >= CAP:
            print("Disk limit reached", file=sys.stderr)
            return 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_suffix(".part")
        size_before = part.stat().st_size if part.exists() else 0
        time.sleep(max(0, last_at + 2 - time.monotonic(),
                       last_by_host.get(host, float("-inf")) + HOSTS[host][1] - time.monotonic()))
        last_at = last_by_host[host] = time.monotonic()
        try:
            download(row["url"], part, CAP - total)
            total += part.stat().st_size - size_before
            if dest.exists():
                # Preserve the planner's seed and verify provenance byte for byte.
                official = dict(row)
                local = dict(row)
                existing_record(part, official)
                existing_record(dest, local)
                if official["sha256"] != local["sha256"]:
                    raise ValueError("Existing seed differs from official PDF. Both copies retained.")
                part.rename(part.with_suffix(".verified"))
            else:
                part.rename(dest)
            existing_record(dest, row)
        except AccessBlocked as exc:
            blocked.add(host)
            row.update(status=f"blocked: {exc}")
            failures += 1
        except (OSError, ValueError) as exc:
            total = sum(path.stat().st_size for path in args.root.rglob("*")
                        if path.is_file() and path.suffix in {".pdf", ".part", ".verified"})
            row.update(status=f"error: {exc}")
            failures += 1
        save_rows(args.manifest, rows)
        print(f"{row['doc']} {row['status']}", flush=True)
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
