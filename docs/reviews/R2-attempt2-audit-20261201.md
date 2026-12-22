# Audit of attempt 2 and of the four fixes it was to wait for, by nid-critic

Written 2026-12-01T16:00Z against HEAD `ed03566` and the **live** row file
`/home/ruggsea/nf-p/pau86/results/runs/r2_produced_win/runs.jsonl` (24 rows; the repo copy stops at 18,
so every number below is read at the source, not from the commit).

## Answer, in one line each

- **The four fixes were not in place when attempt 2 was written.** They landed at **15:43:46Z**
  (`ed03566`); attempt 2's rows were written at **15:37:07Z** and **15:40:36Z**, and neither carries the
  `tick` or `dropped_reads` fields that only the fixed code adds.
- **Attempt 2 does not clear the bar, and its rows are not measured.** max gap **17,297.0 ms** (row 22) and
  **1 sample** (row 23), both `measured: false` by their own `window.reason`.
- **No attempt has yet been taken under the fixed machinery.** Since 15:43:46Z exactly one row exists:
  `smoke_fix4`, a 5.0 s `samprate` run with **1 sample (0.2 Hz)**, `tick.ok: false`, which tests nothing.

## The rule I apply, quoted

`docs/PREREG-OPTION2-ADVANCE.md` §2: *"A row is **measured** only if, across the window from 2 s before the
first change to 2 s after the last change: **no gap between consecutive samples exceeds 100 ms**, at least
60 samples exist, and the game pid is unchanged. (…) **Rows that fail this are not measured**: they are not
rejections, they are not evidence either way, and they stay out of the verdict."*

§4: *"Every attempt is logged (…) As of this file that count is 6 attempts, zero transitions."* That count is
now **10 logged attempts, zero transitions, zero measured** — so the budget of "at most 3 more attempts" has
still not been spent.

## The rows, as the machine has them

| attempt | t_start | tag | wall | samples | Hz | measured | max_gap_ms | `tick` field |
|---|---|---|---|---|---|---|---|---|
| 19 | 15:20:03Z | `goal_rerun_100` | 90.1 | 5,035 | 55.9 | false | 6,557.7 | absent |
| 20 | 15:23:23Z | `r2_attempt1_duel` | 120.1 | 6,882 | 57.3 | false | 5,703.6 | absent |
| 21 | 15:29:43Z | `r2_attempt1_duel2` | 123.7 | 7,720 | 62.4 | false | 6,413.2 | absent |
| **22** | **15:37:07Z** | **`r2_attempt2_duel3`** | 120.2 | 6,188 | 51.5 | **false** | **17,297.0** | absent |
| **23** | **15:40:36Z** | **`r2_attempt2_duel3`** | 120.1 | **1** | 0.0 | **false** | — | absent |
| — | 15:5xZ | `smoke_fix4` | 5.0 | 1 | 0.2 | — | — | present, `ok: false` |

Attempt 22's `raw_walk`: `raw_values: [29]`, `holds: [6188]`, `advance: false`, rule "no distinct change in
the window" — and its window `max_gap_ms` is 17.3 s, so "no change" is a statement about a window with a
17-second hole in it. Attempt 23 read the room **once** in 120.1 s. Neither is a null about the round; both
are nulls about the instrument.

## The four fixes, checked in code (all four are real, one has a residual defect)

1. **Fallback clock can no longer be measured** — `measured = bool(mw["measured"]) and bool(tk["ok"])`
   (`produced_win_probe.py:1279`), and `tick_ok` returns `ok: False, reason: "no tick address passed"` when
   `tick_addr == 0` (`:160-166`). Fixed. **Note:** `sampler == "state-file"` is still not required
   explicitly; the `Rooms` 20 ms fallback is excluded only because its synthesised tick is a constant, which
   is incidental. Make it explicit.
2. **Tick re-validated** — `tick_ok(..., quarters=4)` needs ≥2 distinct values in every quarter (`:160-186`).
   Fixed, though weak: a quarter of two samples 90 ticks apart passes. Require the quarter's tick span to be
   within 20% of its wall span.
3. **`biggest_hole` gets ticks** — `:1268` now passes a tick list. **Residual defect:** it passes
   `[tk for _t, _r, tk in raw]` — **all** raw samples — while `samples` is the *filtered* list, so as soon as
   one read is dropped, `len(ticks) != len(samples)` and `tick_delta` is silently omitted again (`:201-208`);
   and even when the lengths happen to match, `best` indexes the kept list while the ticks are indexed on the
   raw list. A hole is *made of* dropped reads, so the tick delta vanishes exactly when it is needed. Fix:
   `[tk for _t, r, tk in raw if r is not None]`.
4. **`None` no longer counts as an unchanged room** — `filter_reads` drops it and counts `dropped_reads`
   (`:145-158`, `:1270`). Fixed, and the planted case `[29, None, 29, None, 30] -> [29, 30]` is the right
   behaviour.

## Two more things the rows show, which the commit does not

- **The 5.7-17.3 s holes have a named cause (L115):** `tools/nid_state_bridge.py` had been running for 1 day
  7 h calling `track`/`untrack` on the one shared spy, so every sampler run in that period was overridden
  mid-window. That also explains, and closes, the **4.7 s hole I reported in
  `docs/reviews/R2-fix-verification-20261201.md` §2** as "unexplained": same class, same cause, and the row I
  measured then has the same status as these — not measured. After the kill the same rig read 478 Hz with a
  5.1 ms largest gap (L115), which is the instrument the pre-registration assumes.
- **Attempt 22 steered on a garbage coordinate:** `plan.x_max = 7.212844466726573e+22`. An `x` outside
  0..1943 is a failed read of a record, and it was taken as a maximum and used by the recipe. Any fighter
  `x` outside `[0, 1943]` must be treated as a failed read and dropped, in the recipes as well as in the
  accounting.

## Verdict

Attempt 2 is **not measured** and therefore **not evidence** about R2, on two independent grounds: it was
taken before the four fixes existed, and its gaps are 17,297 ms and one sample against a 100 ms bar. The
attempt budget is unspent: ten rows logged, zero measured, zero transitions. Attempt 3 will be the first
attempt the pre-registration can judge, and it should follow the relaunch the engineer already wrote down
(L117) so that the row is not another null about the instrument.
