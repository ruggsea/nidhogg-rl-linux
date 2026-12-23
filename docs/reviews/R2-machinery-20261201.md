# Adversarial read of the R2 measurement machinery as of `9e39dfc`, by nid-critic

Written 2026-12-01T15:40Z against HEAD `9e39dfc`, covering `70dc710`, `ce56a9c` and `9e39dfc` — the machinery every
R2 attempt now passes through. Nothing rerun; the engineer's probe was live.

## The four questions, answered at the source

### 1. Is the raw sequence written as it happens, or rebuilt afterwards from the gated list?

**As it happens.** `TrackRoom.run` appends `(time, room)` to `self.samples` on every new `seq`, with no
reference to `confirmed_transitions`; `room_seq(sampler.samples)` (`:186`) only *folds* that live list at
row-write time, and `judge_forward` (`:150-182`) reads the fold. The gated list (`transitions`, `blips`)
stays in the row for comparison and decides nothing. So the collapse I found in
`docs/reviews/R2-fix-verification-20261201.md` is **not** re-imported, and the row would show the legs
`29(40)->30(2)->31(2)->32(2)->20(30)` that the gate would have destroyed. `judge_forward` on planted
sequences was run by the engineer and its six cases in `ce56a9c` match §3 exactly, including the ones that
must fail: `29->20`, `29->28`, a return to 29, a one-sample hold, and `30->32`.

One residual hole: a `None` reading is folded as its own value, so a run in which the room field was never
readable produces `room_seq: [{"room": null, "n": 5000}]`, and `judge_forward` reports "no distinct change
in the window" — **the same sentence as a real 29-hold**. The row's `room_start`/`room_end` come from a
separate memory read, so such a row reads like a clean null. It needs `room_nonnull_n`, and
`judge_forward` should refuse a sequence containing null rather than call it unchanged.

### 2. Is `max_gap` over the real window, including the moment the game is slowest?

**Over the real window, per §2.** `measure_window` (`:121-146`) takes `[first change - 2 s, last change +
2 s]`, or the whole run when nothing changed, then computes gaps inside that slice. A slow moment inside
the window is therefore caught, and a hole elsewhere does not silently pass. Three accounting gaps:

- **A screen grab is a hole in wall time and not in game time.** `9e39dfc` measured 0.24 s of missing
  publishing at a grab with **tick delta +0** — the game did not advance while the grab held it. Counting
  that as a hole "where a 29->30 could hide" is wrong in the safe direction (it marks a good attempt not
  measured), and `duel` no longer grabs inside its window. But `drawn_start`/`drawn_end` still grab in
  `goal`/`sprint`/`winrun`; they sit outside the window, so today this is only a cost, not a defect.
- **The tick delta across the biggest hole is claimed and not recorded.** `9e39dfc`'s message says rows
  record it; `biggest_hole(samples, ticks=None)` accepts `ticks` and the only call site passes
  `biggest_hole(sampler.samples)` (`:1207`). `tick_delta` therefore never appears in a row — and it is
  exactly the number that separates "the game stalled" from "the publisher starved".
- **The window is bounded by the first and last sample, not by `t0` and the stop**, so the anchor handshake
  before the first sample and the stop lag are outside every measurement. Small, and in the safe direction.

### 3. Can the achieved rate be inflated by counting the same `seq` twice?

**No.** `TrackRoom.run` appends only when `st.seq != self.last_seq` — the de-duplication is on the publisher's
own counter, not on time. `n_samples` is a count of distinct snapshots, and `rate_hz = n_samples / wall`
divides by the whole run (which includes the handshake), so it is **deflated, never inflated**.

What can still look good while the instrument is bad: the `Rooms` fallback (`round_tally_probe.py:92`, a
20 ms spy round-trip) produces regular, small gaps and can clear the bar, but a 20 ms poll cannot see a room
value held for one game tick. The row names the sampler (`sampler: "state-file"` vs `"spy-20ms"`) but
`measured` does not read it. `measured` must require `sampler == "state-file"`.

### 4. Does the tick address come from the instance, or from something that happens to be right today?

**From the instance, then cached and never re-validated.** `nidstate.find_tick(pid)` (`nidstate.py:634`)
scans the main heap in four dumps (~3 s) for a u32 advancing at 60 Hz, and the result is cached in
`$NIDFARM/tick_<pid>.txt` (`produced_win_probe.py:1074-1082`) and reused for every later run on that pid.
It is not a constant, which is right, but it is a **heap** address, and this project's own L112 is the story
of what a heap address does when the allocator moves the object: the publisher then sees `tick ==
last_tick` and publishes nothing, or sees a value that no longer advances, and the run silently degrades.

Worse, and this is the one that can let a bad attempt through: **when the tick is not found, the row is
still produced on the 125 Hz fallback clock and can be `measured: true`.** `measured` is computed purely
from gaps (`bool(mw["measured"])`), and `tick_addr` is not in the row at all. §2 of the pre-registration
requires a sample every game tick; a fallback-clock row satisfies the gap test without ever having met
that condition.

## What must be fixed before attempt 2 is logged

1. `measured` requires `tick_addr != 0` **and** `sampler == "state-file"` **and** the gap test. Put
   `tick_addr` in the row.
2. Validate the cached tick before use: read it twice 100 ms apart, require an advance of about six, else
   delete `tick_<pid>.txt` and re-find. A stale cache currently freezes or degrades the instrument silently.
3. Pass `ticks` to `biggest_hole` (from `sampler.frames`, which already holds `(seq, tick, ...)`), so the
   row really carries the tick delta across the biggest hole, as `9e39dfc` says it does.
4. `judge_forward` must not treat `None` as an unchanged room: refuse a sequence containing null, and add
   `room_nonnull_n`.

None of this loosens the pre-registration; 1-2 tighten it, 3-4 make the row say what it did.
