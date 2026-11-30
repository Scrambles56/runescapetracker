#!/usr/bin/env python3
"""
Commit and push, but only after proving the working tree holds nothing except the
changes these scripts are supposed to make.

The check that matters is the one on index.html. Rather than reading the diff and
hoping, it takes the committed version, re-runs the same generators over it, and
requires the result to equal the file on disk. If anything else in that 444 KB page
moved — a hand edit, a generator dropping a comment, a stray paste — the two will not
match and nothing is pushed.

    import publish; publish.push("Pull: ...")
"""

import json, pathlib, re, subprocess, sys

HERE  = pathlib.Path(__file__).resolve().parent
OURS  = {"pulls.jsonl", "money.jsonl", "index.html"}

def git(*args, check=True):
    r = subprocess.run(("git",) + args, cwd=HERE, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed:\n{r.stderr.strip()}")
    return r.stdout

def norm(s):
    """Compare on content, not line endings. `git show` hands back LF while the working
    copy on Windows is CRLF, so a naive comparison calls every line different."""
    return s.replace("\r\n", "\n").replace("\r", "\n")

def head_text(path):
    r = subprocess.run(("git", "show", f"HEAD:{path}"), cwd=HERE,
                       capture_output=True, text=True, encoding="utf-8")
    return norm(r.stdout) if r.returncode == 0 else None

def changed_paths():
    out = []
    for line in git("status", "--porcelain").splitlines():
        if not line.strip():
            continue
        out.append(line[3:].strip().strip('"'))
    return out

def jsonl(text):
    return [json.loads(l) for l in text.splitlines() if l.strip()]

def check_appended(path, key):
    """Every row that was committed must still be present and byte-identical; the only
    difference may be rows that were not there before. Covers money.jsonl too, which is
    re-sorted on write and so can gain a row in the middle rather than at the end."""
    old = head_text(path)
    if old is None:
        return f"{path}: new file"
    before, after = jsonl(old), jsonl(norm((HERE / path).read_text(encoding="utf-8")))
    idx = {key(r): r for r in after}
    for r in before:
        k = key(r)
        if k not in idx:
            return f"{path}: a committed row has been removed ({k})"
        if idx[k] != r:
            return f"{path}: a committed row has been edited ({k})"
    added = len(after) - len(before)
    if added < 1:
        return f"{path}: nothing added"
    return None, added

def check_page():
    """Regenerate the generated blocks over the committed page and require a match."""
    import money
    old = head_text("index.html")
    if old is None:
        return "index.html: not committed yet, cannot verify"

    rows  = jsonl((HERE / "pulls.jsonl").read_text(encoding="utf-8"))
    mrows = jsonl((HERE / "money.jsonl").read_text(encoding="utf-8"))

    import pull
    expected = old
    blocks = [
        (r"  const SKILLS = \[.*?\];",
         "  const SKILLS = " + json.dumps(pull.skills_block(rows[-1]["skills"]),
                                          separators=(",", ":")) + ";"),
        (r"  var PULLS_INLINE = \[.*?\];",
         "  var PULLS_INLINE = " + json.dumps(rows, separators=(",", ":")) + ";"),
    ]
    for pat, val in blocks:
        expected, n = re.subn(pat, lambda _m: val, expected, count=1, flags=re.S)
        if n != 1:
            return f"index.html: could not locate {pat!r} in the committed version"
    for name, kind in (("CASH", "pouch"), ("WEALTH", "wealth")):
        lit = money.array_literal(mrows, kind)
        expected, n = re.subn(r"var %s = \[.*?\];" % name,
                              lambda _m: "var %s = %s;" % (name, lit),
                              expected, count=1, flags=re.S)
        if n != 1:
            return f"index.html: could not locate the {name} array in the committed version"

    actual = norm((HERE / "index.html").read_text(encoding="utf-8"))
    if actual != expected:
        return ("index.html differs from the committed page by more than the generated\n"
                "    blocks. Something else in it changed — look at `git diff index.html`\n"
                "    before pushing.")
    return None

def verify():
    """Returns (ok, lines-to-print)."""
    notes, problems = [], []

    paths = changed_paths()
    # Strays are reported, not refused. The commit names its paths explicitly rather
    # than using `git add -A`, so anything else in the tree cannot ride along — and
    # blocking on an untracked scratch file would make this useless in practice.
    stray = sorted(set(paths) - OURS)
    if stray:
        notes.append("left alone: " + ", ".join(stray))
    if not set(paths) & OURS:
        problems.append("none of pulls.jsonl, money.jsonl or index.html changed")

    for path, key in (("pulls.jsonl", lambda r: r["ts"]),
                      ("money.jsonl", lambda r: (r["ts"], r["kind"]))):
        if path not in paths:
            continue
        r = check_appended(path, key)
        if isinstance(r, str):
            problems.append(r)
        elif r:
            notes.append(f"{path}: +{r[1]} row{'s' if r[1] != 1 else ''}, nothing edited")

    if "index.html" in paths:
        r = check_page()
        if r:
            problems.append(r)
        else:
            notes.append("index.html: only the generated blocks changed")

    return (not problems), notes, problems

def push(message, dry_run=False):
    ok, notes, problems = verify()
    print()
    for n in notes:
        print(f"  ok   {n}")
    for p in problems:
        print(f"  stop {p}")
    if not ok:
        print("\nNot pushed. Nothing was committed; the files are still on disk for you\n"
              "to look at.\n")
        return False
    if dry_run:
        print("\n  checks pass — would commit and push\n")
        return True

    git("add", "--", *sorted(OURS & set(changed_paths())))
    git("commit", "-m", message)
    branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()
    try:
        git("push", "origin", branch)
    except RuntimeError as e:
        print(f"\n  committed, but the push failed:\n{e}\n"
              "  Your commit is safe locally — push it when you can.\n")
        return False
    print(f"\n  pushed to origin/{branch}\n")
    return True
