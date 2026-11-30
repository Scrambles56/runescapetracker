#!/usr/bin/env python3
"""
Record one hiscore reading.

    python3 pull.py                       fetch, show what changed, write
    python3 pull.py --dry-run             fetch and show, write nothing
    python3 pull.py --title "FARMING 120" set the row title by hand
    python3 pull.py --from-file raw.json  parse a saved response instead of fetching

Writes two files, both in this directory:
  pulls.jsonl   one row appended
  index.html    its SKILLS and PULLS_INLINE blocks rewritten

The hiscores only refresh when the account logs out, so a reading taken while
logged in repeats the last one. The script refuses to write in that case.
"""

import argparse, json, math, pathlib, re, sys, urllib.request
from datetime import datetime

import money     # same folder; owns money.jsonl and the CASH/WEALTH arrays
import publish   # verifies the working tree, then commits and pushes

# Push without being asked. publish.py still has to pass its checks first — this only
# decides whether --push has to be typed. Set False to go back to opt-in.
AUTO_PUSH = True

# Windows consoles default to cp1252 and mangle the em dash in titles.
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

def stop(msg, code=1):
    """Explain and exit. Goes to stdout, not stderr: PowerShell renders anything a
    native command writes to stderr as a red error record, which makes an ordinary
    'nothing to do' read like a crash."""
    print(msg)
    raise SystemExit(code)

HERE   = pathlib.Path(__file__).resolve().parent
PULLS  = HERE / "pulls.jsonl"
PAGE   = HERE / "index.html"
PLAYER = "Chaosking55"
URL    = "https://secure.runescape.com/m=hiscore/index_lite.json?player={}"

# The hiscores use two names the ledger does not.
ALIASES = {"Hitpoints": "Constitution", "Runecraft": "Runecrafting"}

# Mastery target per skill: the XP at its cap. Master Skiller needs all of them.
# Invention's curve differs from every other skill, which is why its 120 is lower.
TARGETS = {
    "Attack": 104273167, "Defence": 13034431, "Strength": 104273167,
    "Constitution": 13034431, "Ranged": 104273167, "Prayer": 13034431,
    "Magic": 104273167, "Cooking": 13034431, "Woodcutting": 38737661,
    "Fletching": 38737661, "Fishing": 13034431, "Firemaking": 38737661,
    "Crafting": 38737661, "Smithing": 38737661, "Mining": 38737661,
    "Herblore": 104273167, "Agility": 13034431, "Thieving": 104273167,
    "Slayer": 104273167, "Farming": 104273167, "Runecrafting": 38737661,
    "Hunter": 38737661, "Construction": 104273167, "Summoning": 13034431,
    "Dungeoneering": 104273167, "Divination": 13034431, "Invention": 80618654,
    "Archaeology": 104273167, "Necromancy": 104273167,
}
CAPS = {n: (99 if t == 13034431 else 110 if t == 38737661 else 120)
        for n, t in TARGETS.items()}
ORDER = list(TARGETS)                       # hiscore order, Overall excluded
TOTAL = sum(TARGETS.values())               # 1,746,073,394

def xp_table(top=121):
    """Standard RS3 curve: xp(L) = floor(sum(floor(n + 300*2**(n/7))) / 4)."""
    out, acc = {}, 0.0
    for n in range(1, top):
        acc += math.floor(n + 300 * 2 ** (n / 7))
        out[n + 1] = math.floor(acc / 4)
    return out
XP_AT = xp_table()

def fetch(path=None):
    if path:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    req = urllib.request.Request(URL.format(PLAYER),
                                 headers={"User-Agent": "runescapetracker/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def parse(doc):
    by = {}
    overall = None
    for s in doc["skills"]:
        name = ALIASES.get(s["name"], s["name"])
        if s["id"] == 0 or name == "Overall":
            overall = {"rank": s["rank"], "lv": s["level"], "xp": s["xp"]}
            continue
        by[name] = {"lv": s["level"], "xp": s["xp"], "rank": s["rank"]}
    if overall is None:
        stop("no Overall row in the response — did the format change?", 3)

    unknown = sorted(set(by) - set(TARGETS))
    missing = sorted(set(TARGETS) - set(by))
    if unknown or missing:
        print("\nThe skill list does not match this script's.\n")
        for n in unknown:
            print(f"  NEW    {n}  (level {by[n]['lv']}, {by[n]['xp']:,} xp)")
        for n in missing:
            print(f"  GONE   {n}")
        print(
            "\nNothing written. A new skill changes the Master Skiller total, so every\n"
            "percentage in the ledger moves — it is not a thing to log quietly.\n"
            "To take it on board:\n"
            "  1. add it to TARGETS above with the XP at its cap (99/110/120 tier)\n"
            "  2. add it to ORDER in the position the hiscores return it\n"
            "  3. run:  python3 pull.py --rebase\n"
            "     which recomputes counted/remaining/pct for every historical row\n"
            "     against the new total. Your XP in it was 0 before it existed, so\n"
            "     the percentage correctly steps down on the day it launched.\n")
        raise SystemExit(2)

    runescore = next((a["score"] for a in doc.get("activities", [])
                      if a.get("name") == "RuneScore"), None)
    if runescore is None:
        stop("no RuneScore activity in the response — did the format change?", 3)
    return overall, by, runescore

def derive(by):
    counted  = sum(min(by[n]["xp"], TARGETS[n]) for n in ORDER)
    mastered = sum(1 for n in ORDER if by[n]["xp"] >= TARGETS[n])
    return counted, mastered

def skills_block(by):
    """The SKILLS array the page renders from. Keeps the soft-hyphened labels
    already in index.html so column widths do not change."""
    page = PAGE.read_text(encoding="utf-8")
    m = re.search(r"  const SKILLS = (\[.*?\]);", page, re.S)
    labels = {s["n"]: s["ab"] for s in json.loads(m.group(1))} if m else {}
    out = []
    for n in ORDER:
        s = by[n]
        rem = max(0, TARGETS[n] - s["xp"])
        nxt = None
        if rem > 0:
            nl = s["lv"] + 1
            nxt = XP_AT[nl] - s["xp"] if nl in XP_AT else None
        out.append({"n": n, "ab": labels.get(n, n), "lv": s["lv"], "xp": s["xp"],
                    "rk": s["rank"], "cap": CAPS[n], "tgt": TARGETS[n],
                    "rem": rem, "nxt": nxt})
    return out

def write_page(rows, by):
    page = PAGE.read_text(encoding="utf-8")
    for pat, val in (
        (r"  const SKILLS = \[.*?\];",
         "  const SKILLS = " + json.dumps(skills_block(by), separators=(",", ":")) + ";"),
        (r"  var PULLS_INLINE = \[.*?\];",
         "  var PULLS_INLINE = " + json.dumps(rows, separators=(",", ":")) + ";"),
    ):
        page, n = re.subn(pat, lambda _m: val, page, count=1, flags=re.S)
        if n != 1:
            stop(f"could not find the block matching {pat!r} in index.html", 3)
    PAGE.write_text(page, encoding="utf-8")

def load_rows():
    if not PULLS.exists():
        return []
    return [json.loads(l) for l in PULLS.read_text(encoding="utf-8").splitlines() if l.strip()]

def rebase():
    rows = load_rows()
    for r in rows:
        c, m = derive(r["skills"])
        r["counted"], r["mastered"] = c, m
        r["remaining"] = TOTAL - c
        r["pct"] = round(c / TOTAL * 100, 3)
    PULLS.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows),
                     encoding="utf-8")
    write_page(rows, rows[-1]["skills"])
    print(f"rebased {len(rows)} rows against a total of {TOTAL:,}")

def ask_gp(prompt):
    """Never raises. isatty() is a weak signal — an agent harness can hand us a pty
    with nothing behind it — and this is called after the row is already on disk, so
    an exception here would strand the write without a push."""
    while True:
        try:
            s = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if not s:
            return None
        try:
            return money.parse_gp(s)
        except Exception as e:
            print(f"    {e}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--title")
    ap.add_argument("--from-file")
    ap.add_argument("--rebase", action="store_true",
                    help="recompute every historical row, then stop")
    ap.add_argument("--force", action="store_true",
                    help="write even if the reading is identical to the last one")
    ap.add_argument("--pouch",  type=money.parse_gp,
                    help="coin pouch from the wealth evaluator, e.g. 396904954 or 396.9m")
    ap.add_argument("--wealth", type=money.parse_gp,
                    help="evaluator total, e.g. 3.5808b")
    ap.add_argument("--no-money", action="store_true",
                    help="do not ask for pouch or wealth")
    ap.add_argument("--push", action="store_true",
                    help="verify the working tree, then commit and push")
    ap.add_argument("--no-push", action="store_true",
                    help="never push, even if AUTO_PUSH is on")
    a = ap.parse_args()

    if a.rebase:
        return rebase()

    overall, by, runescore = parse(fetch(a.from_file))
    counted, mastered = derive(by)
    rows = load_rows()
    prev = rows[-1] if rows else None

    if prev and prev["overall"]["xp"] == overall["xp"] and not a.force:
        same_ranks = all(prev["skills"][n]["rank"] == by[n]["rank"] for n in ORDER)
        if same_ranks:
            why = ("Byte-identical to the last reading, ranks included. Everyone else's rank\n"
                   "drifts constantly, so this is the same snapshot served again rather than a\n"
                   "fresh one — the hiscores only refresh when the account logs out.\n\n"
                   "Log out, then run it again.")
        else:
            why = ("Ranks have drifted, so this is a fresh read, but your XP has not moved\n"
                   "since the last row. Either nothing has been trained, or you have not\n"
                   "logged out since training it — the hiscores only refresh on logout.")
        stop(f"\nNo XP gained since {prev['ts']}.\n\n{why}\n\n"
             "Nothing written. Pass --force if you want the row anyway.")

    gains = [(by[n]["xp"] - prev["skills"][n]["xp"], n) for n in ORDER] if prev else []
    gains = sorted((g for g in gains if g[0]), reverse=True)

    title = a.title
    if not title:
        d = datetime.now().strftime("%-d %B") if sys.platform != "win32" else datetime.now().strftime("%#d %B")
        lead = gains[0][1] if gains else "no skill moved"
        title = f"{d} — {lead} led, {counted/TOTAL*100:.2f}% counted"

    row = {
        "ts": datetime.now().strftime("%Y-%m-%dT%H:%M"),
        "title": title,
        "overall": overall,
        "counted": counted,
        "remaining": TOTAL - counted,
        "pct": round(counted / TOTAL * 100, 3),
        "mastered": mastered,
        "runescore": runescore,
        "skills": by,
    }

    print(f"\n{row['ts']}  {title}")
    print(f"  overall   {overall['xp']:>15,}  ({overall['xp'] - prev['overall']['xp']:+,})" if prev
          else f"  overall   {overall['xp']:>15,}")
    print(f"  counted   {counted:>15,}  ({counted - prev['counted']:+,})" if prev
          else f"  counted   {counted:>15,}")
    print(f"  pct       {row['pct']:>15.3f}%   remaining {row['remaining']:,}")
    print(f"  mastered  {mastered:>15}      runescore {runescore:,}"
          + ("" if not prev or runescore == prev["runescore"]
             else f"  ({runescore - prev['runescore']:+})"))
    if gains:
        print("  changed:")
        for g, n in gains:
            counts = "" if by[n]["xp"] - g >= TARGETS[n] else "  counts"
            print(f"    {n:<14} {g:>+12,} -> {by[n]['lv']:>3}  {by[n]['xp']:>13,}{counts}")
    waste = (overall["xp"] - prev["overall"]["xp"]) - (counted - prev["counted"]) if prev else 0
    if prev and waste:
        print(f"  {waste:,} of that went into skills already at their target")

    if a.dry_run:
        print("\ndry run, nothing written\n")
        return

    rows.append(row)
    with PULLS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, separators=(",", ":")) + "\n")
    write_page(rows, by)
    print(f"\nwrote pulls.jsonl ({len(rows)} rows) and index.html")

    # Money is read off the in-game evaluator by hand — the hiscores carry no gp — so
    # it is asked for rather than fetched. Readings taken with a pull share its
    # timestamp, which is what keeps the two series lined up.
    # The pull row is already on disk at this point, so everything below has to be
    # survivable: a failure here must not leave the data written and unpushed.
    pouch, wealth = a.pouch, a.wealth
    try:
        if not a.no_money and pouch is None and wealth is None and sys.stdin.isatty():
            print("\nWealth evaluator — Enter to skip either.")
            pouch  = ask_gp("  coin pouch  : ")
            wealth = ask_gp("  total wealth: ")
        if pouch is not None or wealth is not None:
            money.record(pouch, wealth, ts=row["ts"])
            print(f"  wrote money.jsonl ({len(money.load())} readings)")
    except Exception as e:
        print(f"\n  money step failed ({e.__class__.__name__}: {e})."
              f"\n  The pull itself is written. Record the figures with:"
              f"\n    python money.py --pouch <gp> --at {row['ts']}")

    if (a.push or AUTO_PUSH) and not a.no_push:
        publish.push("Pull: " + title)
    else:
        print("  git add -A && git commit -m \"Pull: " + title.replace('"', "'") + "\" && git push\n")

if __name__ == "__main__":
    main()
