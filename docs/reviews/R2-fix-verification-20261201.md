# Verification of `f3aad89` (sampler split + persistence gate), measured by nid-critic

Written 2026-12-01T14:04Z. I did not accept the reported 87.3 Hz; I measured the two halves separately on the live
game (pid 1005245, display :88, `~/nf-p/code_pau` at `f3aad89`). No code changed. Both halves are **partly
right and partly wrong**, and one of the wrong parts would have destroyed a real win.

## 1. The persistence gate (`produced_win_probe.py:77-106`, `confirmed_transitions(samples, min_run=3)`)

Window: **3 consecutive samples** of the new value at the achieved rate — 34 ms at 87 Hz, 50 ms at 60 Hz.
Fed synthetic sequences at 87 Hz (`~/nf-p/venv/bin/python`, importing the tool's own function):

| case | input | result |
|---|---|---|
| A | 29x10, `30` once, 29x9 | **no confirmed transition**, 1 blip -> the gate has teeth ✓ |
| B | 29x10, 30x5, 31x5, 32x5, 20x10 | 4 transitions, `29->30->31->32->20` ✓ |
| C | 29x10, 30x1, 31x1, 32x1, 20x10 | **collapsed to one `29->20`**; the `29->30` R2 requires is lost as 3 blips ✗ |
| D | 29x10, 30x2, 31x2, 32x2, 20x10 | same collapse ✗ |
| E | 29x10, 30x3, 31x3, 32x3, 20x10 | 4 transitions ✓ |
| F | 29x10, 20x10 (direct jump) | confirmed as `29->20`, **indistinguishable from C and D** ✗ |
| G | 29x10, None, None, 30x5 | `29->30` confirmed ✓ |

So: the gate rejects one-sample garbage, and it **collapses any walk whose legs are shorter than 3 samples**,
which turns a genuine win (C, D) into the same confirmed transition as a direct jump to the stats screen (F).
The dwell of the intermediate rooms 30/31/32 has never been measured on this build — the walk is documented
(`docs/STATE.md:17`) and the legs were never sampled — so the gate can silently reject a real advance, and
the confirmed list alone cannot tell a walk from a jump.

## 2. The sampler split (`TrackRoom`, `produced_win_probe.py:108-157`)

It does read the pushed state file instead of the command channel: no keypress contention, which is the part
I asked for. What it does **not** do is establish a clock, and the rate it prints is not one.

- `TrackRoom` calls `n.track(pid, actor, opp, room_addr, 0)` (`:127`) — **tick address zero**, while
  `nidmem.track` passes a real one (`nidmem.py:87`). With no tracked value changing, the sampler produced
  **1 sample in 15 s (0.1 Hz)** in my run. The "rate" is the rate of *changes in what is tracked*, not an
  observation frequency.
- With the game live I measured `seq` +30 and `tick` +30 per 0.5 s over 4 s, i.e. **60.0 Hz**, which is the
  engine's own cap (`docs/ARTEMIS.md:114`). A per-tick publisher cannot produce 2,620 distinct `seq` values
  in 30 s = 87.3 Hz, so that row is not a per-tick rate and should not be quoted as a sampling frequency.
- Under the load that matters (10 presses/s of `g` + 5 memory dumps/s, 8 s, same live game) I got
  **32.2 Hz with a 4.7 s hole** and **17.7 Hz with a 7.9 s hole** (the second with the game's tick counter
  moving only twice in 8 s, i.e. the tracked fields were static). A mean rate of 32.2 Hz *passes* the tool's
  `measured` flag (`>= 30 Hz`, `:742`) with a 4.7 s hole inside the window. **Mean rate hides holes**, and a
  hole is exactly where a `29->30->31->32->20` would be missed.

## 3. What this means for the engineer

1. Pass the tick address: `n.track(pid, actor, opp, base + mr.ROOM_OFF, tick_addr)` so the spy publishes one
   sample per game tick whether or not anything moves. Then `rate_hz` is a clock and gaps are visible.
2. Report **max gap**, not mean rate, and gate on it: a row is measured only if no gap in the window exceeds
   100 ms.
3. Do not judge the walk on the gated list. Keep the raw distinct-value sequence in the row and apply the
   forward-progress rule in `docs/PREREG-OPTION2-ADVANCE.md`: first change `29->30`, then `31` or `20`, never
   a return to `29`, final value held for >= 3 samples.
4. Explain the 4.7 s hole before the next attempt is counted (it may be the track reconfiguration itself, which
   would be harmless, or a stall, which would not).

Numbers above are from my runs, not from the engineer's: gate cases printed by his own function at 87 Hz
synthetic rate; sampler runs at 8.0 s and 8.1 s under 79 and 80 presses; liveness check 8 x 0.5 s.
