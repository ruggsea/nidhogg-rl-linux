# Outcome source: inputs for the critic's pre-registration (engineer, 2026-11-30T22:35Z)

Ruggero, 23:35Z: one bounded test, the critic writes the pre-registration and the engineer
executes it. Deadline **2026-12-01T12:00 Europe/Vienna**. Nothing below is a result; every number
is either read off Pau's tree (file:line) or measured passively tonight with no writes.

## 1. What is read, and why these four slots

| address | width | what the record says about it |
|---|---|---|
| `0xf3c6368` | u32 LE | documented "score copy", 0x80 stride (TMP_CURRENT_STATE.md:52); the array is **DISPROVEN** as the score table (:157: tally 3–2, no entry reads 3) |
| `0xf3c63e8` | u32 LE | same array; its value equalled the displayed tally once (:82) |
| `0xf3c6468` | u32 LE | same array |
| `0xd5f57c8` | u32 LE | Pau's documented ORANGE wins global; **writing** it is refuted here (docs/PROVEN.md:78-90). This test only reads it |

Two context slots from the same sample: the **room index** (the spy's `score` slot wired to
`ROOM_OFF`, `tools/nid_state_bridge.py:108,145`) and the **game tick** (`spy/nidspy.zig:406`).

Prior values, recorded before the test (passive reads, no writes, live game of the route (b) run):

- `22:26Z`, mid-episode, spy tick 2821, flags 15: `2, 2, 2`
- `22:32:28Z`, room slot 4, spy tick 1525: `2, 2, 2`, and `0xd5f57c8 = 0x6C6C6572` (the ASCII
  bytes "rell"), i.e. not a small integer on this instance.

These are a baseline, not a control that has already passed. A slot that does not move while the
tally is static is what a constant looks like, and that is the point of the test.

## 2. Read width and the tick interval we can sustain (measured tonight)

- Read width: **4 bytes, u32 little-endian**, per slot (`spy/nidspy.zig:364 loadU32`, one address
  per sample). All four plus room and tick come back in **one** spy round trip:
  `n.memory_many`, median **2.2 ms** over 10 reads (range 1.4-4.2 ms).
- The spy's state stream publishes **one sample per game tick**: measured **121 distinct ticks in
  2.00 s = 60.5 Hz** on the live instance.
- Sustainable loop: **60 Hz**, one sample = `(t_wall, tick, v0..v3, room)`, ~2.2 ms of work in a
  16.7 ms slot. Each sample stores the tick, so a skipped tick is visible; **a round in which any
  sample step exceeds one tick is void** rather than silently under-sampled.
- Alternative if the critic wants hardware-rate sampling of 16 slots: the injected spy already has
  the watch path (`spy/nidspy.zig:318,385`), and upstream ships its Python wrapper
  (`nidlinux.py:577-620` on `origin/main`: `watch`, `watched`, `wait_watch`, `WATCH_FMT` 96 bytes,
  one sample per tick). **Our checkout does not have that wrapper** (no `watch` in
  `code_pau/nidlinux.py`), so using it means porting ~40 lines; it also carries a recorded defect —
  a re-watch issued while tracking was already active failed to take effect in ~1/3 of one selftest
  ordering (commit `ae15b88`). Recommendation: `memory_many` + tick, one instrument, no new code.

## 3. How the round end is forced

Yellow forfeits through the pause menu, using Pau's own sequence (`game_rounds_forfeit.py:37-46`):

```
Escape 150 ms, 0.8 s, Down 120 ms, 0.35 s, Down 120 ms, 0.35 s, Return 120 ms, 0.8 s, Return 120 ms
```

- Documented direction: **yellow forfeit → ORANGE +1** (docs/PROVEN.md:90; TMP_CURRENT_STATE.md:84:
  after a forfeit round win the display showed one ORANGE bar while `0xd5f57c8` read 0).
- A forfeit from an arena ends the **match**, not only the round: `outcome_events.py:23`
  `MATCH_STATS_ROOM = 20` "rMatchStats: the match is over (a forfeit from an arena is a loss)".
  So one known end = one fresh entry: `nidstate.enter_match_v2(0)` (~58 s per README quickstart),
  identity probe (~6 s), sample until the room slot is an arena (26..77 minus 69, 78), forfeit,
  then keep sampling 30 s.

## 4. Controls that must fire before any round counts

1. **Loop alive:** ticks advance 55-65/s and the room slot reads an arena at the moment the forfeit
   keys are sent.
2. **The detector can fire on a field we know changes:** the room slot must leave the arena (to 20,
   rMatchStats) inside the same sample stream within 10 s of the keys. If it does not, that round is
   void and the fault is the instrument, not the counters.
3. **Silent control:** one u32 that no document names and that cannot change during a round — the
   critic picks it (e.g. a slot in the same 0x80 run, or 4 bytes of the game's own code) — must
   never step. If it does, sampling is aliasing and the round is void.

## 5. Pass criterion, in Ruggero's words ("it holds in 5 of 5 rounds")

For each of five forced ends: **exactly one** of the four slots steps by exactly **+1** within 30 s
after the keys, **the same slot in all five**, no slot stepping by more than 1, control 2 fired and
control 3 did not. PASS = 5/5 on one slot. FAIL = any round where zero slots moved, or two slots
moved. A FAIL is written up as the fourth failed outcome source (after the HUD write refutation, the
69 yellow candidates and the absolute-value shortlist) and Ruggero decides whether Nidhogg pauses.

Raw samples go to one file per round and the verdict is computed from those files; there is no
re-run to rescue a round and no post-hoc change to the criterion.

## 6. Cost and preconditions

- Five entries × (~58 s entry + 6 s probe + ~10 s arena wait + forfeit + 30 s sampling) ≈ **10-12
  min of game time**, plus relaunch overhead between matches.
- Instance 0 is the only instance. The route (b) trainer `20261130-215527-p2560482` must be
  **stopped first** (gen 0 of the four-generation schedule, not a result). The critic should say
  when, and this test then owns the game until it ends.
- The test writes nothing: no poke, no `track(score=...)`, no keys except the six forfeit presses.

## 7. What would make the result unreadable — decide before, not after

- The tally is painted on READY only ("the tally being painted only on READY", commit `54b1b8d`), so
  a per-run colour measurement needs a READY frame and a screenshot per round
  (`scripts/tally.py:31-36`, verified at 3–1, 4–3, 5–3, 5–4). Without that, colour attribution rests
  on the documented direction only — say which one the criterion requires.
- Pau's own last word on this field is that the addresses are "per-room instance copies, not a
  persistent counter" and that the tally is "probably instances or a cached index" (`54b1b8d`,
  `96b38e6`). A FAIL is a plausible outcome; the test is worth running because nobody has yet
  sampled these four slots at tick rate across a known end.
