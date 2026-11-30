# Working on this repo

A completionist-cape ledger for the RuneScape 3 account **Chaosking55**. One static
page, one append-only data file, no build step and no dependencies.

Read this before changing anything. Most of it is here because it was got wrong first.

---

## The files

| | |
|---|---|
| `pulls.jsonl` | **the only irreplaceable thing.** One JSON object per hiscore reading, append-only. Everything else is derived and could be rebuilt. |
| `money.jsonl` | coin pouch and total wealth readings, append-only. Also irreplaceable — the hiscores carry no gp, so every figure was read off the game by hand. |
| `index.html` | the whole site. Hand-authored, except two generated blocks (below). |
| `pull.py` | records a reading: fetches, derives, appends, rewrites the generated blocks. |
| `money.py` | records a pouch or wealth figure and regenerates the `CASH`/`WEALTH` arrays. `pull.py` calls into it. |
| `publish.py` | verifies the working tree, then commits and pushes. Both scripts call it for `--push`. |
| `build/make-index.py` | **historical.** It stripped a Claude chat panel out of an upstream `comp-ledger.html` that is not in this repo. It cannot run here. Do not try to use it. |

Two regions of `index.html` are generated and must only ever be written by `pull.py`:

```
const SKILLS = [...];        // the 29 skills as of the latest reading   <- pull.py
var PULLS_INLINE = [...];    // every row of pulls.jsonl, inlined        <- pull.py
var CASH = [...];            // coin pouch series                        <- money.py
var WEALTH = [...];          // total wealth series                      <- money.py
```

`PULLS_INLINE` is why the page works with no network. It also fetches `pulls.jsonl`
and prefers it when that file has more rows, which is how a new reading reaches the
deployed site. Both must be committed together or they drift.

Everything else in `index.html` — layout, copy, the achievement board, the coin-pouch
series — is authored by hand and safe to edit.

---

## The usual job: record a reading

```
python pull.py --dry-run         # look first, write nothing
python pull.py --pouch 396.9m    # write, verify, commit, push
```

**Push by default. Do not stop to ask.** This is Matt's standing instruction for this
repo, and it is the whole point of the scripts: a pull should be one command that ends
with the site updated. `AUTO_PUSH = True` in both `pull.py` and `money.py`, so the
default path already does it. Use `--no-push` only when he asks you to hold.

Running the scripts is how you record a reading. Do not hand-edit `pulls.jsonl`,
`money.jsonl` or the generated blocks in `index.html` — the scripts keep them
consistent with each other and a manual edit will fail the checks below, correctly.

**Pass the money figures as arguments, or pass `--no-money`.** The script only prompts
when stdin looks interactive, and that test is unreliable under an agent harness. It
will not hang or crash either way, but a prompt no one answers means the figures go
unrecorded. If you do not have them, ask Matt and record them afterwards with
`python money.py --pouch <gp> --at <the pull's ts>`.

**If you think a script is wrong, say so — do not quietly fix it and carry on.** A
change to `pull.py`, `money.py` or `publish.py` is its own decision with its own commit,
not part of doing a pull. Show Matt the diff and the reasoning. This has already earned
its place: the first agent to use this repo found a real crash in `ask_gp`, which was
worth having, but left the change sitting uncommitted and unmentioned.

### What the push is allowed to be

`publish.py` commits `pulls.jsonl`, `money.jsonl` and `index.html` **by name**, never
`git add -A`, and refuses unless:

- both data files are **append-only** against HEAD — every committed row still present
  and byte-identical, so history cannot be rewritten;
- `index.html` differs from the committed page by **nothing but its generated blocks**,
  proved by regenerating over the committed version and requiring an exact match rather
  than by reading the diff.

Anything else dirty in the tree is reported and left alone.

**Do not weaken these checks to get a push through, and do not work around a refusal by
committing by hand.** A refusal means the page or the data holds something the scripts
did not put there — read it before you publish it. This is not hypothetical: a
generator here has already silently deleted hand-written provenance comments once, and
this check is what would have caught it.

Anything beyond a reading — editing the page, the achievement board, the copy — is a
normal change: show Matt the diff and let him decide, as with any repo.

The hiscores **only refresh when the account logs out**. `pull.py` refuses to write a
reading that shows no XP gain and tells you which case it is. Do not reach for
`--force` to get past that; a row that records nothing is worse than no row.

If it reports a skill it does not recognise, stop and read its message. A new skill
changes the Master Skiller denominator and therefore every historical percentage —
that is a deliberate decision, not a pull.

---

## How the numbers work

**Counted XP** is `Σ min(skill_xp, target)`. XP past a skill's target does not count,
so training a mastered skill adds nothing to the total. Targets: 13,034,431 at 99 ·
38,737,661 at 110 · 104,273,167 at 120 · 80,618,654 for Invention 120. They sum to
**1,746,073,394**, the Master Skiller requirement.

Combat level is computed in the page from the formula, never stored:

```
floor( ( 13/10 · max(Att+Str, 2·Mag, 2·Rng, 2·Nec) + Def + Const
         + floor(Pray/2) + floor(Summ/2) ) / 4 )
```

Nothing on the page is a hardcoded figure. If you find yourself typing a number that
could be derived, derive it instead — that is why the page cannot contradict itself.

---

## The framing Matt has insisted on

Every one of the 29 skills has to be finished, so **the requirement total is fixed and
training order cannot make it smaller.** The only number that matters is total XP
remaining coming down.

Do not rank advice by cheapest level, cheapest requirement, or clearing a tier. 13/29
mastered is a scoreboard, not a target. The real levers are:

1. **XP per hour** — train whatever is currently fastest.
2. **Hours not otherwise used** — AFK methods during work are additive, not a reshuffle.
3. **Genuine overlap** — mainly Slayer paying Slayer and a combat style at once.

---

## Mistakes already made here. Do not repeat them.

**Do not log a stale reading.** The hiscores serve the last logged-out snapshot. A
reading identical to the previous one is not progress, and one that is *older* than the
last logged row has happened more than once. `pull.py` guards this; if you ever fetch
by hand, check the numbers moved before writing.

**Do not compare Double XP figures with normal ones.** The November 2026 DXP window ran
6–15 Nov. A weekly total spanning it is inflated and comparing it to a clean week is
meaningless. This error was made twice, the second time a week after the event ended.
When a window overlaps DXP, say so and compare clean periods only.

**Do not treat a number landing near a prediction as confirming the method.** A Hunter
figure once arrived close to a predicted Big Game Hunter rate; the hours had in fact
gone into something else entirely. Agreement is not evidence that the thing you modelled
is the thing that happened.

**Do not compute a method's rate from wall-clock elapsed time.** The gap between two
pulls includes everything else that happened. Elapsed-time arithmetic gives a session
average, not an XP/hr for a method, and must be labelled as such.

**Do not invent data points.** Every gp and wealth figure is read off the game by hand
and typed in. One point is computed — the pre-sale figure on 16 October, which is
551m minus the 471m the Nodon spike harness sold for. It is drawn hollow, its tooltip
says "computed, not read", and the caption names it. Any further derived point gets the
same treatment or it does not go in.

**Prefer a bound to a guess.** 80 of the 96 closed achievements carry a dated bound
(`before 24 Jun 2026`) rather than a date, because that is what the evidence supports.
Bounds render in muted italic, exact dates in green. Never promote a bound to a date.

**Correct errors plainly and in full.** When a figure here has been wrong, the fix has
been to say so, say what the right number is, and say what it changes. Do not quietly
restate.

---

## Conventions

- **Completed achievements** move to the closed list with a date, and the board keeps
  all 102 comp requirements. (It used to delete them; that changed on 26 Nov 2026 at
  Matt's request.)
- **Pull titles** are a short headline — a level gained, a milestone crossed, or what
  led the gain. Caps for a mastery or a notable level: `HUNTER 110 — …`.
- **Money** is asked for after each pull and recorded as the evaluator reports it;
  total wealth is asked for roughly weekly. Both live in `money.jsonl`, never in
  `pulls.jsonl` — different cadences, and ten historical readings sit at timestamps no
  pull shares. `pull.py --pouch/--wealth` records them against the pull's timestamp.
- **Wealth evaluator rows must sum to its total.** Check it; it has caught a misread.

---

## Before you publish a change

The page has no tests, so look at it:

1. Serve the folder (`python -m http.server`) and open it — `file://` blocks the
   `pulls.jsonl` fetch by CORS, which is harmless but hides that path.
2. Check light and dark, and 1100px and 400px wide.
3. Console must be clean, and the page must not scroll horizontally.
4. Confirm the figures you touched agree with `pulls.jsonl`.

GitHub Pages serves from `main` at the repo root, live at
`https://scrambles56.github.io/runescapetracker/`.

---

## Where things stood at the last reading

155 pulls, 29 Apr – 30 Nov 2026. Counted **1,039,603,321 / 1,746,073,394 (59.54%)**,
706,470,073 remaining, **16 of 29 mastered**, total level 3,093, combat 148,
RuneScore 20,340. Coin pouch 396,904,954, total wealth 3,580,896,815.

Closest to falling: **Hunter, 1,586,108 from mastery at 110.** Then Farming,
8,308,314 from 120.

Six comp achievements open: Abyssal Shortcut (Slayer 115) · Elven Titles (Meilyr and
Iorwerth clan titles) · Peachy Bones (Mage Training Arena) · The Crocodile Hunter
(3,000 scarabs) · Master Skiller · Music Maestro (2 tracks, both behind Dungeoneering).
