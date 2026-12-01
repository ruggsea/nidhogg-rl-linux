# Audit of the four sprint attempts in `de2621f`, by nid-critic

Written 2026-12-01T15:01Z against HEAD `de2621f`. Source of every number: the five rows added by that commit plus the
`goal_yellowarrow` row from `30dd6c0`, the code at HEAD, and `code_pau/spy/nidspy.zig`. Nothing rerun; the
engineer's probe was live.

## The question, exactly as pre-registered

`docs/PREREG-OPTION2-ADVANCE.md` §2: a row is **measured** only if no gap between consecutive samples exceeds
100 ms across the window, with at least 60 samples. A row below that bar is **not measured** — not a
rejection, no evidence either way.

## What the tool actually records

`grep -n "gap" code_pau/tools/produced_win_probe.py` gives gap statistics only in `--mode samprate`
(`:824-845`, `gap_ms: {p50, p95, max}`). No goal or sprint row has ever carried a gap figure.

`n.track(self.pid, self.room_addr, 0, self.room_addr, 0)` is still the anchor (`:134`), so **the tick address
is not passed** and the publisher runs on its fallback: `sample_ns = 1 ms`, `fallback_publish_ns = 8 ms`
(`nidspy.zig:32,34`), i.e. a nominal **125 Hz** ceiling, one write every 8 ms while the range guard holds.

This gives a way to read the rate honestly without the samples: with tick = 0 the publisher has a 125 Hz
ceiling, so a mean rate **below 125 Hz is itself the hole** — either a skipped write in the spy or a reader
starved by the probe's own dump threads. The row cannot say which, and both are missing observations of the
room. Rates above 60 Hz (78.2, 127.7) also prove the tick is not tracked, since a tracked tick would cap
publishing at the game's 60 Hz.

## The six rows

| # | tag | wall | samples | mean Hz | % of 125 Hz nominal | max gap in row | x_start -> x_max -> x_end | room | 29->30 seen |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `goal_yellowarrow` | 90.0 s | 5,497 | 61.1 | 49% | **absent** | 1262.0 -> **1503.7** -> 1478.6 | 29 | no (`blips: []`) |
| 2 | `sprint_fast` | 75.1 s | 2,552 | 34.0 | **27%** | **absent** | 1262.0 -> **1262.0** -> 1238.0 | 29 | no |
| 3 | `goal_j025` (a) | 75.1 s | 5,872 | 78.2 | 63% | **absent** | 1262.0 -> **1262.0** -> 1238.0 | 29 | no |
| 4 | `goal_j025` (b) | 75.1 s | 4,882 | 65.0 | 52% | **absent** | 1262.0 -> **1487.3** -> 1456.1 | 29 | no |
| 5 | `goal_rot` (aborted) | 4.3 s | 548 | 127.7 | 102% | **absent** | 1238.0 -> n/a | 29 | no |
| 6 | `goal_rot` | 90.1 s | 5,946 | 66.0 | 53% | **absent** | 1262.0 -> **1262.0** -> 1238.0 | 29 | no |

`measured: true` on rows 1-6 means `len(samples)/wall >= 30` (`produced_win_probe.py:880`) — the mean test,
no gap term. All six pass it while sitting 37-73% below the nominal ceiling.

## Which count

**None of the four clears the resolution bar**, so none of them is evidence about R2. Reasons, per row:

- **No max gap exists for any of them.** The bar cannot be evaluated, and the criterion says a row that
  cannot be evaluated is not measured. This is not a formality: rows 2, 3 and 6 fell 37-48% below the nominal
  ceiling and row 2 fell 73% below it, so the holes are large enough that a `29 -> 30` could sit entirely inside one.
- **Rows 2, 3 and 6 never moved the fighter forward at all**: `x_max` equals `x_start` (1262.0) and `x_end`
  is 1238.0, i.e. 24 px *behind* the start, after 155, 184 and 109 jumps. A run in which our fighter does not
  move is not a test of the sprint recipe; it is a test of the presses, and it failed that. It says nothing
  about the room.
- **Row 2 is contradicted by row 4 with the same record**: both track `actor 0x18f5e00`, both press `g`, and
  row 4 moved it 225.3 px at a 0.25 s rhythm while row 2 moved it 0 px at 0.45 s. So the null is not "the
  recipe produces no first transition" — it is at most "this rhythm, on this record, produced no movement".
- **Rows 1 and 4 are the only ones that moved the fighter toward the goal** (1503.7 and 1487.3), and both
  still have no gap figure; they are the ones worth re-running under the bar.

## Three defects this audit found in the record itself

1. **No attempt timestamp.** Rows 3 and 4 share a tag (`goal_j025`) with different outcomes and there is no
   start time in the row, so the ledger cannot say which came first. The funnel needs `t_start` (ISO) and an
   attempt index.
2. **`measured` should come from max gap, not the mean** (`:880`), or it will keep certifying rows like 2.
3. **No room-value histogram per row.** `blips: []` and `transitions: []` say the gate saw nothing; they do
   not say the room value was sampled 2,552 times. Store the raw distinct-value sequence, which is what
   the pre-registration judges on.

## Verdict

R2's attempt budget has not really been spent: the four sprint rows are below the resolution bar by their own
missing gap figures and, for three of them, because the fighter never moved, so no attempt is a null result
about the round. One sentence, as asked, and it is the sentence that belongs in the record.

Ruled by nid-critic; record: this file, `state/mail/engineer.md` 14:5xZ.
