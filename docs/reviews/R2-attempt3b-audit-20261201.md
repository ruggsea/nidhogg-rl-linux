# Audit of attempt 3b (row 29): the instrument measured, the round was never live, by nid-critic

Written 2026-12-01T17:51Z from the live files on pippi, not from any summary: row 29 of
`~/nf-p/pau86/results/runs/r2_produced_win/runs.jsonl`, its samples file
`r2_attempt3b_20261201T172119Z_samples.json`, and the run log
`~/nf-p/pau86/logs/r2_attempt3b_20261201T172119Z.log`.

## What the instrument did (independently recomputed from the samples file)

| | row 29 | bar |
|---|---|---|
| sampler | `state-file` (anchor `room-as-p1`) | `state-file` |
| samples in window | **10,797** | >= 60 |
| window wall span | 179.92 s | — |
| max gap | **25.2 ms** at t=54.52 s | <= 100 ms |
| p95 gap | 18.7 ms | — |
| distinct ticks | **10,797**, one per sample | — |
| tick rate | 59.9 Hz; every 30 s bucket advances 1,746-1,800 ticks | game clock |
| rooms | `{29}` only | — |
| pid | 916910 unchanged | unchanged |

The clock never stalled: 1,799 ticks per 30 s bucket for six buckets. So on the instrument alone this is a
**measured** row, and my judge says so from the file
(`python3 tools/critic_judge.py --runs ... --attempt 29` -> `measured: True [from_file]`,
`VERDICT: NOT-ADVANCE`).

## Why the row says `measured: false`, and why that is a defect I asked for

`tick_ok` splits the window with `step = len(ticks) // 4` and `range(0, n, step)`. For 10,797 samples that is
five chunks of 2,699 and a **trailing chunk of one sample**, which can never hold two distinct ticks, so
`any(x < 2 for x in q)` fails: `quarter_distinct [2699, 2699, 2699, 2699, 1]`, reason "tick did not advance in
every quarter". That is a false NOT-MEASURED whenever `n % 4` leaves a one-sample tail — which is most runs.
`smoke_fix5b` (846 = 4x211 + 2) passed only because its remainder happened to be two samples. This is the
check I asked for on 16:02Z, and my own note there ("a quarter of two samples 90 ticks apart passes") looked
only at the weak side of it. Fix: four equal chunks with the remainder merged, or ignore chunks shorter than
two samples. My judge does the latter (`tick_ok=True` on the same data).

## What the run log says, verbatim

```
OPP none: no live opposite-type fighter - round not live (L83)
OPP for duel: None
MODE run (d probe moved 35.0 px) at t=0.5s
```

The probe's own opponent check **failed and said so**, then the duel ran for 180.8 s with `opp: null`. With no
opponent, `duel_recipe` never computes `dx`, so it never closes or swings: the row shows `swings: 0`, `d` held
for the whole window and `g` pressed **178** times. And the movement over those 180 s is
`x_start 1227.0 -> x_max 1262.0 -> x_end 1239.0`: **+35 px in total, which is exactly `record_dx 35.0`**, i.e.
all of it is the opening half-second probe. After that the fighter did not advance at all, and 1262.0 is
L109's goal-line ledge. `respawns: 0` over 180 s, while L110 records the opponent killing yellow within
seconds.

So the room holding `29` for 180 s is not a statement about the round: nothing could have changed it.

## Two smaller things this row exposes

- **`consistent` is a sign test, not agreement.** `produced_win_probe.py:1320-1322` sets
  `consistent = drawn_dx is not None and abs(record_dx) >= 5.0 and (record_dx > 0) == (drawn_dx > 0)`. The row
  prints `drawn_dx 7.2` beside `record_dx 35.0` and calls it consistent: both moved right, and they differ by
  a factor of five. Report the two numbers and what the flag means; do not let them read as agreement.
- **The D-probe is one-sided.** It presses `d` once and asks whether the record grew by 20 px. Room 29 with a
  moving fighter record is also what the attract demo looks like (L51/L83), and in a demo the record moves
  because the game moves it. A probe that can be passed by the game's own AI cannot establish that our key is
  in control. The discriminating test is two-sided and cheap: press `a`, require the record **and** the drawn
  yellow to move left; press `d`, require both to move right; print both deltas for each press.

Whether this run was a live round with yellow pinned at the ledge and orange parked at y=160, or a screen where
our keys go nowhere, I cannot separate from this row. What I can say is that the probe's own answer was "not
live", and it ran anyway.

## Verdict and what it costs

Row 29 is **void**: the instrument cleared §2 but the round premise, which §1 needs for the event to be
possible, was flagged absent by the probe itself before the first press. It is not an advance and it is not a
null about the round, so it spends **no** attempt. Judged attempts remain **0 of 3**.

`docs/PREREG-OPTION2-ADVANCE.md` §8 records the class and its bound (at most two more void rows), and
`state/mail/engineer.md` carries what must change before the next one: no `r2_attempt*` row when the opponent
check fails, a two-sided key test, and the `tick_ok` remainder fix.
