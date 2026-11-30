#!/usr/bin/env python3
"""
Record a coin-pouch or total-wealth reading.

    python3 money.py --pouch 396904954
    python3 money.py --pouch 396904954 --wealth 3580896815
    python3 money.py --wealth 3580896815 --at 2026-11-29T23:58

Both numbers come off the in-game wealth evaluator and are typed in by hand — the
hiscores carry no gp at all. `pull.py --pouch/--wealth` calls straight into this, so
a reading taken alongside a pull shares that pull's timestamp.

Writes money.jsonl (append-only) and rewrites the CASH and WEALTH arrays in index.html.
"""

import argparse, json, pathlib, re, sys
from datetime import datetime

# Push without being asked. publish.py still has to pass its checks first.
AUTO_PUSH = True

HERE  = pathlib.Path(__file__).resolve().parent
MONEY = HERE / "money.jsonl"
PAGE  = HERE / "index.html"

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

def stop(msg, code=1):
    print(msg)
    raise SystemExit(code)

def load():
    if not MONEY.exists():
        return []
    return [json.loads(l) for l in MONEY.read_text(encoding="utf-8").splitlines() if l.strip()]

def save(rows):
    rows.sort(key=lambda r: (r["ts"], r["kind"]))
    MONEY.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows),
                     encoding="utf-8")

def array_literal(rows, kind):
    """The JS array for one series. A reading whose provenance is not obvious carries
    its explanation in money.jsonl and it is emitted above the row, so regenerating the
    page cannot quietly strip it."""
    parts = []
    for r in rows:
        if r["kind"] != kind:
            continue
        for line in r.get("note", []):
            parts.append("      // %s\n" % line)
        parts.append('      ["%s", %d%s],\n'
                     % (r["ts"], r["gp"], ", 1" if r.get("derived") else ""))
    return "[\n" + "".join(parts).rstrip(",\n") + "\n    ]"

def write_page(rows):
    """Regenerate both arrays from money.jsonl. A derived reading keeps its third
    element, which is what makes the page draw it hollow and label it in the tooltip,
    and any `note` is re-emitted as comments above the row."""
    page = PAGE.read_text(encoding="utf-8")
    for name, kind in (("CASH", "pouch"), ("WEALTH", "wealth")):
        lit = array_literal(rows, kind)
        page, n = re.subn(r"var %s = \[.*?\];" % name,
                          lambda _m: "var %s = %s;" % (name, lit),
                          page, count=1, flags=re.S)
        if n != 1:
            stop(f"could not find the {name} array in index.html", 3)
    PAGE.write_text(page, encoding="utf-8")

def add(rows, kind, gp, ts, quiet=False):
    """Append one reading. Returns True if it was written."""
    prior = [r for r in rows if r["kind"] == kind]
    last  = prior[-1] if prior else None

    if any(r["ts"] == ts for r in prior):
        print(f"  {kind}: a reading already exists at {ts} — skipped")
        return False

    row = {"ts": ts, "kind": kind, "gp": gp}
    rows.append(row)

    if not quiet:
        label = "coin pouch" if kind == "pouch" else "total wealth"
        if last:
            d = gp - last["gp"]
            print(f"  {label:<13} {gp:>15,}  ({d:+,} since {last['ts']})")
        else:
            print(f"  {label:<13} {gp:>15,}  (first reading)")
    return True

def sanity(rows, kind, gp):
    """The evaluator is read off a screenshot, so a digit can go astray. Flag a move
    that is large in proportion rather than refusing it — big jumps are real."""
    prior = [r for r in rows if r["kind"] == kind]
    if not prior:
        return
    last = prior[-1]["gp"]
    if last and abs(gp - last) > max(last * 0.5, 50_000_000):
        print(f"  ! {kind} moved {(gp-last)/last*100:+.0f}% from {last:,} to {gp:,}."
              f"\n    Worth re-reading the screenshot before you commit.")

def record(pouch=None, wealth=None, ts=None, quiet=False):
    """Entry point pull.py uses too."""
    ts = ts or datetime.now().strftime("%Y-%m-%dT%H:%M")
    rows = load()
    wrote = False
    for kind, gp in (("pouch", pouch), ("wealth", wealth)):
        if gp is None:
            continue
        sanity(rows, kind, gp)
        wrote |= add(rows, kind, gp, ts, quiet)
    if wrote:
        save(rows)
        write_page(rows)
    return wrote

def parse_gp(s):
    """Accepts 396904954, 396,904,954, 396.9m, 3.5808b."""
    s = str(s).strip().lower().replace(",", "").replace("_", "")
    mult = 1
    if s.endswith("b"): mult, s = 1_000_000_000, s[:-1]
    elif s.endswith("m"): mult, s = 1_000_000, s[:-1]
    elif s.endswith("k"): mult, s = 1_000, s[:-1]
    try:
        v = float(s) * mult
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a gp amount: {s!r}")
    if v < 0:
        raise argparse.ArgumentTypeError("gp cannot be negative")
    return int(round(v))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pouch",  type=parse_gp, help="coin pouch, e.g. 396904954 or 396.9m")
    ap.add_argument("--wealth", type=parse_gp, help="evaluator total, e.g. 3.5808b")
    ap.add_argument("--at", help="timestamp YYYY-MM-DDTHH:MM (default: now)")
    ap.add_argument("--push", action="store_true",
                    help="verify the working tree, then commit and push")
    ap.add_argument("--no-push", action="store_true",
                    help="write the files but do not push")
    a = ap.parse_args()
    if a.pouch is None and a.wealth is None:
        stop("nothing to record — pass --pouch and/or --wealth")
    if record(a.pouch, a.wealth, a.at):
        rows = load()
        print(f"\nwrote money.jsonl ({len(rows)} readings) and index.html")
        if (a.push or AUTO_PUSH) and not a.no_push:
            import publish
            bits = [b for b in (("pouch" if a.pouch else None),
                                ("wealth" if a.wealth else None)) if b]
            publish.push("Money: " + " and ".join(bits) + " reading")
        else:
            print('  git add -A && git commit -m "Money: reading" && git push\n')

if __name__ == "__main__":
    main()
