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

The hiscores are at:

```
https://secure.runescape.com/m=hiscore/index_lite.ws?player=Chaosking55
```

30 lines of `rank,level,xp` — overall first, then the 29 skills in hiscore order — then
activity lines of `rank,score`. RuneScore is the activity row scoring between 15,000 and 40,000.
**The hiscores only refresh when the account logs out.**

Append one line to `pulls.jsonl`:

```json
{"ts":"2026-11-30T22:31","title":"...","overall":{"rank":67741,"lv":3093,"xp":1090617662},
 "counted":1039603321,"remaining":706470073,"pct":59.539,"mastered":16,"runescore":20340,
 "skills":{"Attack":{"lv":103,"xp":20167485,"rank":117198}, ...}}
```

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
