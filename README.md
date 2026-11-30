# runescapetracker

A completionist-cape ledger for **Chaosking55** — every hiscore reading since April 2026,
charted, with the remaining work costed.

Live at **https://scrambles56.github.io/runescapetracker/**

## What's here

| | |
|---|---|
| `index.html` | the whole site — one file, no build, no dependencies |
| `pulls.jsonl` | the data: one JSON object per hiscore reading |
| `build/make-index.py` | regenerates `index.html` from the source ledger |

`index.html` carries a copy of every pull inlined, so it renders with no network at all.
When `pulls.jsonl` sits beside it and holds more rows, that file wins — which is how a new
reading reaches the page.

## Adding a reading

**Log out of RuneScape first.** The hiscores only refresh on logout; a reading taken
while logged in repeats the last one. `pull.py` checks for that and refuses to write.

```
python3 pull.py                         # fetch, show what changed, write
python3 pull.py --dry-run               # fetch and show, write nothing
python3 pull.py --title "FARMING 120"   # set the row title by hand
git add -A && git commit -m "Pull: ..." && git push
```

It appends one row to `pulls.jsonl` and rewrites the `SKILLS` and `PULLS_INLINE`
blocks in `index.html`, so both files stay in step. No dependencies — standard
library only.

Source: `https://secure.runescape.com/m=hiscore/index_lite.json?player=Chaosking55`,
which returns skills and activities as named objects. The ledger calls two of them
by different names than the API does — `Hitpoints` is Constitution and `Runecraft`
is Runecrafting — and `pull.py` maps both.

### Coin pouch and total wealth

The hiscores carry no gp, so both come off the in-game wealth evaluator and are typed
in. `pull.py` asks for them after a successful pull, or takes them as arguments:

```
python pull.py --pouch 396904954 --wealth 3.5808b
python pull.py --no-money
python money.py --pouch 396.9m              # a reading with no pull
python money.py --wealth 3.5808b --at 2026-11-29T23:58
```

They are stored in `money.jsonl`, not in `pulls.jsonl` — the two series have different
cadences (pouch per pull, wealth roughly weekly, and sometimes a reading arrives with no
pull at all), and ten historical readings sit at timestamps no pull shares. A reading
taken with a pull inherits that pull's timestamp, so the series line up by construction.

`money.py` rewrites the `CASH` and `WEALTH` arrays in `index.html` from `money.jsonl`
every time, so that file is the single source for both.

**One reading is computed rather than read:** the 16 October pre-sale figure, 551m minus
the 471m the Nodon spike harness sold for. It carries a `derived` note in `money.jsonl`,
draws hollow on the chart, and its tooltip says "computed, not read". Any further derived
point gets the same treatment or it does not go in.

### Committing

Both scripts push by default (`AUTO_PUSH = True`), after verifying the working tree.
They commit only `pulls.jsonl`, `money.jsonl` and `index.html` by name — never
`git add -A`, so nothing else can ride along.

```
python pull.py --pouch 396.9m
python money.py --wealth 3.5808b
python pull.py --pouch 396.9m --no-push     # write, hold the push
```

Three checks have to pass:

- **`pulls.jsonl` and `money.jsonl` are append-only.** Every committed row must still
  be present and byte-identical. Editing history is refused.
- **`index.html` changed only in its generated blocks.** Rather than reading the diff,
  it takes the committed page, re-runs the generators over it, and requires the result
  to equal the file on disk. A hand edit anywhere in those 444 KB fails this.
- At least one of the three actually changed.

Anything else in the tree is reported as "left alone" and ignored. If a check fails
nothing is committed and the files stay on disk to look at. If the commit succeeds but
the push fails, it says so — the commit is safe locally.

Set `AUTO_PUSH = False` at the top of either script to make pushing opt-in again; the
checks run either way.

### When a new skill is released

`pull.py` compares the skills the API returns against the ones it knows. Anything new,
or anything missing, stops it with an explanation and writes nothing.

This is deliberate. A 30th skill changes the Master Skiller requirement, so the
denominator moves and **every percentage in the ledger changes** — including the
historical ones. That is not something to log quietly in the middle of a routine pull.

To take one on board:

1. add it to `TARGETS` in `pull.py`, with the XP at its cap
2. add it to `ORDER`, in the position the hiscores return it
3. run `python3 pull.py --rebase`

`--rebase` recomputes `counted`, `remaining`, `pct` and `mastered` for every historical
row against the new total, then rewrites `index.html`. Your XP in a skill that did not
exist yet was zero, which is correct, so the percentage steps down on the day it
launched rather than being quietly restated. The drop is real and the chart should
show it.

Removing a skill works the same way in reverse, though that has never happened.

## How the numbers work

**Counted XP** is `Σ min(skill_xp, target)`. XP past a skill's mastery target does not count
toward Master Skiller, so training a capped skill adds nothing.

| tier | target |
|---|---|
| 99 | 13,034,431 |
| 110 | 38,737,661 |
| 120 | 104,273,167 |
| Invention 120 | 80,618,654 |

The 29 targets sum to **1,746,073,394** — the Master Skiller requirement.

Combat level is computed from the formula rather than stored:

```
floor( ( 13/10 · max(Att+Str, 2·Mag, 2·Rng, 2·Nec) + Def + Const
         + floor(Pray/2) + floor(Summ/2) ) / 4 )
```

Everything on the page — percentages, projections, per-skill remainders, the pace tiles — is
derived at load time from `pulls.jsonl` and the skills block. Nothing is hardcoded, so the
figures cannot drift out of agreement with each other.

## Licence

Personal project. RuneScape is a trademark of Jagex Ltd; this is unaffiliated with Jagex.
