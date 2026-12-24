"""Marks inside a web address or an email address are never math (strict read, item 12; fh7 job 050).

"data.census.gov/cedsci/table?q=DP05&g=0100000US" holds =, digits and slashes, and the finder boxed parts of it. Only a
run of marks with no space in it that has the clear shape of an address counts, and its second line when the address
is broken over two lines."""
from __future__ import annotations

import re

JOINED = 0.17        # em: marks closer than this have no space between them (as in finder.tokens_of)
ENDINGS = "com|org|net|gov|edu|info|mil"
SHORT = "io|us|uk|ca|au|nz"         # these can also end a word ("end.Us"), so a slash must follow
STARTS = re.compile(r"(?i)(?:https?|ftp)://|(?<![a-z0-9])www\d?\.[a-z]")
DOMAIN = re.compile(rf"(?i)(?<![a-z0-9.])[a-z][a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:(?:{ENDINGS})(?:/|[).,;:]*$)|(?:{SHORT})/)")
EMAIL = re.compile(r"(?i)[\w.+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+")
CARRIES_ON = re.compile(r"(?i)&[a-z]\w*=|_\w+|\.(?:html?|pdf|php|aspx?|txt)\b")     # what only the rest of an address has


def _runs(pm) -> list[list[list[int]]]:
    """The marks row by row (one baseline), each row cut at every space."""
    rows: list[list[int]] = []
    for i in sorted(pm.atoms, key=lambda i: (-round(pm.g(i).origin[1], 1), pm.box[i].x0)):
        g = pm.g(i)
        if rows and abs(pm.g(rows[-1][-1]).origin[1] - g.origin[1]) <= 0.1 * g.size:
            rows[-1].append(i)
        else:
            rows.append([i])
    out = []
    for row in rows:
        row.sort(key=lambda i: pm.box[i].x0)
        cut = [[row[0]]]
        for a, b in zip(row, row[1:]):
            if pm.box[b].x0 - pm.box[a].x1 > JOINED * pm.g(b).size:
                cut.append([])
            cut[-1].append(b)
        out.append(cut)
    return out


def address_marks(pm) -> set[int]:
    out: set[int] = set()
    open_from = None                                   # the last run of the row above, when it is an address
    for row in _runs(pm):
        texts = ["".join(pm.g(i).ch or "\0" for i in run) for run in row]
        found = [bool(STARTS.search(t) or DOMAIN.search(t) or EMAIL.search(t)) for t in texts]
        if open_from is not None and not found[0] and CARRIES_ON.search(texts[0]):
            a, b = pm.g(open_from[0]), pm.g(row[0][0])
            found[0] = abs(pm.box[open_from[0]].x0 - pm.box[row[0][0]].x0) <= 0.5 * b.size and \
                0 < a.origin[1] - b.origin[1] <= 1.8 * b.size
        for run, is_link in zip(row, found):
            if is_link:
                out |= set(run)
        open_from = row[-1] if found[-1] else None
    return out
