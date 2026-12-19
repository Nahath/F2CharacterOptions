"""
check_null_guard.py -- find `x != 0 and f(x)` style conditions in SSL.

SSL `and` / `or` do not short-circuit (we compile without -s), so a null
check and a use of the same object in one expression still runs f(0).
See mcp/docs/ssl-compiler.md and debugging-facts.md ("Crashes").

Scans if/while conditions (single- and multi-line) in data/scripts/*.ssl and
data/headers/*.h, after stripping comments. Reports any condition that uses
and/or, compares an identifier to 0, and also passes that identifier to a
function call. Heuristic: an enclosing `if` that already guards the object
is not seen, so check each hit by hand.

Usage:  python tools/check_null_guard.py [file_or_glob ...]
Exit code 1 if anything was found.
"""

import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GLOBS = [os.path.join(ROOT, "data", "scripts", "*.ssl"),
                 os.path.join(ROOT, "data", "headers", "*.h")]

COND_RE = re.compile(r"\b(if|while)\b(.*?)\b(then|do)\b", re.S | re.I)
LOGIC_RE = re.compile(r"\b(and|or)\b", re.I)
NULLCHK_RE = re.compile(r"\b([A-Za-z_]\w*)\s*(?:!=|==)\s*0\b")
NULLCHK_REV_RE = re.compile(r"\b0\s*(?:!=|==)\s*([A-Za-z_]\w*)")


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def scan(path):
    src = strip_comments(open(path, encoding="latin-1").read())
    hits = []
    for m in COND_RE.finditer(src):
        cond = m.group(2)
        if not LOGIC_RE.search(cond):
            continue
        ids = set(NULLCHK_RE.findall(cond)) | set(NULLCHK_REV_RE.findall(cond))
        used = sorted(i for i in ids
                      if re.search(r"\w\s*\([^()]*\b%s\b" % re.escape(i), cond))
        if used:
            line = src[:m.start()].count("\n") + 1
            hits.append((line, used, " ".join(cond.split())[:160]))
    return hits


def main(argv):
    patterns = argv or DEFAULT_GLOBS
    files = sorted({f for p in patterns for f in glob.glob(p)})
    found = 0
    for f in files:
        for line, used, cond in scan(f):
            found += 1
            print(f"{os.path.relpath(f, ROOT)}:{line}: [{', '.join(used)}] {cond}")
    print(f"{found} hit(s) in {len(files)} file(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
