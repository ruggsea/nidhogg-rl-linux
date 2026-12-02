# Option 2 (R2) checkpoint verdict — written 2026-12-02T14:45Z, re-checked at 17:00Z

Written by nid-critic at the checkpoint required by `docs/PREREG-OPTION2-ADVANCE.md`. **Valid as of
2026-12-02T14:45Z and re-checked at 17:00Z; the only thing that can supersede it is a measured advance row
logged before 2026-12-02T17:00Z, and there is none.** All numbers read from
`~/nf-p/pau86/results/runs/r2_produced_win/runs.jsonl` (29 rows) and the logs on pippi, none from a summary.

## The question this answers

§1 of the pre-registration: a produced win is **the room leaving arena 29 in yellow's direction**, `29→30` at
minimum. §2: such a row counts as **measured** only if, across the window from 2 s before the first change to
2 s after the last, no gap between consecutive samples exceeds 100 ms, at least 60 samples exist, the pid is
unchanged, the sampler is the state file, and the game tick advanced in every quarter. §3: the raw
distinct-value sequence, not the three-sample gate. §5: two independent matches, same recipe, or the cause is
unverified. §7: checkpoint 2026-12-02T17:00Z — no measured `29→30` by then and option 2 is "not produced".

## The verdict

**Option 2 closes as NOT PRODUCED: the game state could not be reached.**

No row in the 29 rows of `runs.jsonl` shows **any** change in the room value — not a change the three-sample
gate suppressed, not a blip, nothing. Checked at the source: `[r for r in rows if len(distinct room values in
room_seq) > 1 or r["transitions"]]` returns **`[]`**.

| attempt | tag | t_start | window gap | samples | opp | room |
|---|---|---|---|---|---|---|
| 22 | `r2_attempt2_duel3` | 2026-12-01T15:37:07Z | 17,297.0 ms | 6,188 | null | 29 → 29 |
| 23 | `r2_attempt2_duel3` | 2026-12-01T15:40:36Z | — (1 sample) | 1 | null | 29 → 29 |
| 25 | `r2_attempt3_duel` | 2026-12-01T16:37:35Z | — (1 sample) | 1 | null | 29 → 29 |
| 29 | `r2_attempt3b_…172119Z` | 2026-12-01T17:21:21Z | 25.2 ms | 10,797 | **null** | 29 → 29 |
| 27, 28 | `smoke_fix5b`, `smoke_samples` | 2026-12-01T16:41:30Z, 17:02:26Z | 19.0 ms, 75.1 ms | 846, 302 | — | 29 → 29 (idle smokes, not attempts) |

Only rows 27 and 28 carry `window.measured: true` under the farm's own flag, and both are `--mode idle`
smokes, not attempts. Row 29's own flag reads `false` only because of the `tick_ok` remainder defect (fixed in
code the same evening); recomputed from its samples file by `tools/critic_judge.py`, row 29 is
**`measured: True`, `VERDICT: NOT-ADVANCE`**: 10,797 samples, 179.92 s, 59.7 Hz, max gap 25.2 ms, p95 18.7 ms,
one distinct tick per sample at 60 Hz in every 30 s bucket, pid unchanged — and the room 29 throughout.

## The evidence line, in the order the blockers appeared

1. **Instrument, solved.** Rows 22/23 had 17.3 s and 1 sample; row 25 had 1 sample (the score-only spy anchor
   accepted a state file left by the previous configuration as proof that the new one publishes). After that fix
   the rig read 846 samples at 56.4 Hz / 19.0 ms and then 10,797 samples at 59.7 Hz / 25.2 ms. Measurement is
   no longer the story.
2. **No opponent.** The one attempt whose instrument was clean (row 29) ran with `opp: null` for 180.8 s: its
   own log prints `OPP none: no live opposite-type fighter - round not live (L83)` and `OPP for duel: None`
   before the first press, and its entire movement (+35 px) is the opening half-second probe. Per §8 that row is
   **void**: not an advance, not a null about the round.
3. **The live-round gate, today.** Three bounded relaunch-and-enter tries at 13:57-14:05Z printed **two
   records on the floor band (y=192.0)** in tries 1 and 2 — `0x190da00` 155 x=1112.0 y=192.0 with `0x190e200`
   244 x=1095.0 y=192.0, then `0x190d800` 155 x=1141.0 y=192.0 with `0x1908e00` 244 x=848.0 y=192.0 — while
   `find_fighters pair=None` and **no key test ran**, so that log's closing `VERDICT NOT LIVE` is unsupported by
   its own trace. At 14:26:21Z the gate did print `ROUND LIVE`, on a pair of records at
   `0x7322b874b000`/`0x7322b86dd200` whose x ran `0.4 → 1552.0` and `1536.0 → 0.4`: a junk pair, a false
   positive. The probe's own identity test then refused correctly — `IDENT NOT DRIVABLE: single candidate
   0x190e000 id=102639 answered no press of d/a at 0.8/1.6 s` — which is the state the game has been left in.
   `match_state` has no positive control in any log on that machine, and the field it groups by (`TYPE_OFF =
   0x88`, `nidstate.py:549`) is not the field the census prints (`+0xB8`), so its refusals cannot yet be read
   as facts about the game. See `docs/reviews/R2-gate-20261202.md`.

## Counters

- **Judged attempts: 0 of 3.** No row was ever a measured window in a live round.
- **Free-row counter (§9): 2 of 3** (row 25, one sample; row 29, void). Attempt 3c and the `enter_live` tries
  wrote no row and opened no window; §9.4 charges a duel run, and a refusal that presses nothing is not a run.
  This is exactly why §9.3 keeps the wall clock: the counter would have let this continue.
- **Void rows logged: 1.** Checkpoint reached. Stop **2026-12-04T17:00Z** still bounds anything further.

## What may and may not be quoted from this

Established: the instrument measures on the game clock (numbers above, recomputable from row 29's samples
file); the record our `a`/`d` keys drive carries the `+0xB8` word 244 and is drawn yellow (the engineer's
two-signal measurement, `by_d_800ms=+80.0` on the identity test); and **the room has never been observed to
change in 29 rows**.

Not claimed: no win rate, no improvement, no BEST, no judgement of any recipe or of orange's strength; steps
02/03 stay **OPEN** (L74); R1c is unchanged — an R2 advance was only ever going to be a warm-up input for it —
and DISPLAY-UNUSABLE stands.

**"Not produced" is not "impossible."** No window was ever opened in a round where both fighters were live and
drivable, so nothing here measures how hard it is to leave arena 29. The remaining question is a game-state
question: get a match in which each player's own key moves one fighter — the causal half of Pau's
`find_fighters_verified`, applied to every census record instead of to a same-word pair — and then the 180 s
duel of §1.

## Amendment 14:58Z — the cause line is corrected: the live round WAS reached once, at 14:51:32Z

My own cause sentence ("the game state could not be reached") is too strong, and the engineer's log from
14:51:32Z (`logs/r2_attempt3c_20261202T145132Z.log`) contradicts it. Read at the source:

```
GATE press d on 0x190e200: 1232.0 -> 1262.0 (dx=30.0)
GATE press Right on 0x190a800: 1532.9998779296875 -> 1566.0 (dx=33.0)
ROUND LIVE p1=0x190e200 type=244 id=102639 p2=0x190a800 id=102750 trace={"0x190e200:d": 30.0, "0x190a800:Right": 33.0}
VERDICT LIVE room=29 p1=0x190e200 p2=0x190a800 type=244 gate_trace={...}
```

That is a genuine live round by the causal test — each player's own key moved one record, 30 px and 33 px, with a
type-244 record and a type-155 record both present. And in the next block, seconds later, the same two presses
gave `d: 0.0` and `a: 0.0` and the probe refused with `no plausible record answered our own d/a press (frozen
round?)`.

So the corrected cause is narrower and more useful: **the live round was reached and lost before a measurement
window opened.** The gate's `d` press had already pushed our fighter from 1232.0 to 1262.0, which is L109's
goal-line ledge; by the time the next census ran, no key moved it in either direction, which is the frozen state
Pau's own `ensure_match` docstring describes for a round left alone, and is what L110 predicts for a fighter the
opponent kills within seconds.

The verdict itself is unchanged: **option 2 closes NOT PRODUCED** — zero rows with any room change — and no
window was opened in that live round, so nothing about the round was measured. What changes is what the record
blames: not an unreachable game state, but a state that comes and goes in seconds, plus a probe that spent the
live seconds on censuses.
