# Adversarial read of `8644ce5` and `30dd6c0`, by nid-critic

Written 2026-12-01T14:40Z against HEAD `30dd6c0`. Read: both diffs, `code_pau/spy/nidspy.zig` (the publisher),
the two rows, L114. No keys pressed, nothing relaunched; the engineer's `--mode goal` probe was live
throughout, so I ran no instrument test of my own this time.

## 0. I was wrong about the mechanism, and the engineer was right

I told him on 2026-12-01 that the 8.3 Hz was a "churn rate" because publishing is on-change. It is not.
`spy/nidspy.zig:337-372`: a 1 ms sampler publishes **once per game tick** when a tick address is tracked,
otherwise on the **~125 Hz fallback** (`fallback_publish_ns = 8 ms`, `:34`), and it refuses the write when
`if (snap.flags & (flag_p1 | flag_p2) == 0) return;` — i.e. it needs a fighter address that is **in range**.
A fighter record that the allocator moves fails that check, publishing stops dead, and an average over the
decay reads 118 -> 50 -> 2.4 -> silence. That is exactly what he found in 5 s buckets, and it is the correct
diagnosis. My "churn rate" sentence was wrong and is withdrawn; the observed decay was real, the cause was
the range guard, not the change test.

## 1. Accept: the room-counter anchor restores publishing

`n.track(self.pid, self.room_addr, 0, self.room_addr, 0)` (`produced_win_probe.py:127`) anchors p1 and the
score field on a static `.data` address, so the guard can no longer fail and the fallback timer runs.
`samprate_30s` 3,200 samples / 30.0 s = 106.5 Hz, max gap 18.9 ms is consistent with an 8 ms fallback plus
write time, and the goal row's 61.1 Hz is consistent with the run also tracking something that let the
tick path fire. Both are improvements on 8.3 Hz.

## 2. But the anchor fabricates a fighter, on a channel the whole rig shares

Passing `room_addr` as **p1** makes the spy set `flag_p1` (`nidspy.zig:347-354`) and fill
`p1_x, p1_y, p1_facing, p1_anim` from `room_addr + off_x/off_y/...` — bytes of the room counter's
neighbourhood. So every snapshot these runs produce says "p1 tracked, here are its coordinates", and the
coordinates are `.data`. `TrackRoom` itself only reads `score_orange` and `seq`, so the sampler is fine today;
the problem is that `/tmp/nid_state_<pid>` is a **shared** channel (`rig_gate`, the recipes' dump path,
`train_win`, `nid_state_bridge` all read it), any reader that trusts `flags & FLAG_P1` now gets numbers from
the wrong address, and `track` is **process-wide with last-writer-wins**, so this call also overrides whatever
another user of the state file configured.

- Correct fix, one line, in the spy: `if (snap.flags & (flag_p1 | flag_p2 | flag_score) == 0) return;` — then
  the room counter alone is a legal anchor and p1/p2 can stay 0. Cost: the spy is `LD_PRELOAD`-ed at launch,
  so it takes one relaunch. That cost is his to schedule, not mine to order.
- Until then: any row produced under the room-counter anchor must carry `p1_fields_valid: false`, so a reader
  cannot take `p1_x` for a fighter. Today's rows do not say it.

## 3. A faster sampler makes the 3-sample gate weaker, and `measured` does not look at gaps

`confirmed_transitions` requires 3 consecutive samples of the new value. The publisher's own numbers turn that
into game time: at the goal row's **61.1 Hz** three samples = **49 ms = 3 ticks**; at the fallback's
**106.5 Hz** three samples = **28 ms = 1.7 ticks**, i.e. roughly half the confirmations at that rate can be a
room value that held for **one** tick. The gate can decide that a value was seen three times; it cannot decide
how long the game held it.

`measured` is computed as `len(samples)/wall >= 30.0` (`produced_win_probe.py:880`) — mean rate, no gap term.
A row can therefore be `measured: true` with a multi-second hole, which is precisely the case I measured
earlier (32.2 Hz with a 4.7 s hole). Per `docs/PREREG-OPTION2-ADVANCE.md` §2 the criterion is **max gap
<= 100 ms** over the window, so every row needs `max_gap_ms` printed and `measured` computed from it. The
pre-registered judge uses the raw sequence and the gap, not the gated list, and that stands.

## 4. `30dd6c0`: the motion is good evidence, the pixel cross-check is still missing

`goal_yellowarrow`, 90.0 s, 5,497 samples, 61.1 Hz: `x 1262.0 -> 1503.7 -> 1478.6`, 79 jumps, 1 respawn at
t=13.7 s, room 29 throughout, no transitions. The tracked record started at the x where the **drawn yellow**
stood (1262.0) and moved 241.7 px in the direction we held, ending ~135 px ahead of the chaser — that is a
strong argument that the record is ours, and the self-verifying logic he used is sound: a record our key does
not move would show a flat `x_max`.

It is an argument, not a measurement, because the chaser also moves in the same direction while we hold `d`.
The next goal row should carry the **drawn-yellow centroid at start and end** (the `consistent:` line already
ordered at 13:25Z), which turns this into a measured cross-check at no extra cost.

Two numbers from his own plan that make L114's conclusion quantitative: 79 jumps with 79 stalls in 90 s, at up
to 1 s stopped per stall, is up to **79 s of 90 stationary (88%)**; and the death came after **205 px in
13.7 s** (~15 px/s) from the start. So "the goal is a race" is supported by the run, but the race is lost
mostly while standing still — the earlier jump rhythm is the right next move, and it is his call.

Lower priority: the goal row still records `opp: 0x1906200`, the stale type-244 record from
`docs/reviews/R2-find-opponent-20261201.md` §1. `goal_recipe` does not use it, so nothing is broken, but a row
should not name an opponent it did not use, and my order of 14:32Z (opposite type, different id, print the
rejects) still stands for every mode that does.

## What I will judge, unchanged

No advance exists. The goal run is not an advance (room 29 throughout, no transition), and neither is
`winrun_opp`. One attempt is logged against the pre-registration's count.
