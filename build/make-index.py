#!/usr/bin/env python3
"""
Build the public index.html from comp-ledger.html.

The only difference is that the "Ask about the grind" panel comes out: it talks to
window.claude, which exists only inside a Claude artifact, so on GitHub Pages it is
dead weight. Markup, styles and script for it are all removed rather than hidden.

    python3 build/make-index.py            # writes index.html next to the source
    python3 build/make-index.py --check    # verify only, write nothing
"""
import re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC  = ROOT / "comp-ledger.html"
OUT  = ROOT / "index.html"

CUTS = [
    # (name, start marker, end marker, end is inclusive)
    ("css",  "  /* ---------- chat ---------- */",
             "  .chat-note{font-size:12px;color:var(--muted);max-width:74ch}"),
    ("html", '  <section id="ask" hidden>',
             "  </section>"),
    ("js",   "  /* ================= ask claude ================= */",
             "  })();"),
]

def cut(doc, name, start, end):
    i = doc.find(start)
    if i == -1:
        raise SystemExit(f"build: {name} start marker not found — did the source change?")
    j = doc.find(end, i)
    if j == -1:
        raise SystemExit(f"build: {name} end marker not found after its start")
    j += len(end)
    while j < len(doc) and doc[j] == "\n":
        j += 1
    return doc[:i] + doc[j:], j - i

def main():
    doc = SRC.read_text(encoding="utf-8")
    before = len(doc)
    for name, a, b in CUTS:
        doc, n = cut(doc, name, a, b)
        print(f"  removed {name:4} block, {n:,} chars")

    for leftover in ("window.claude", 'id="ask"', 'id="chatLog"', "ask claude"):
        if leftover in doc:
            raise SystemExit(f"build: '{leftover}' still present after the cuts")

    print(f"  {before:,} -> {len(doc):,} chars")
    if "--check" in sys.argv:
        print("  check only, nothing written")
        return
    OUT.write_text(doc, encoding="utf-8")
    print(f"  wrote {OUT}")

main()
