# PREREG — Option 2 (R2) advance archive (2026-12-01 through 2026-12-02)

> Moved verbatim from `docs/PREREG-OPTION2-ADVANCE.md` (`1932d0f`, 215 lines, 12 headings = 1 `#` + 11 `##` + 0 `###`, body sha256 `3cb30b21528b62c6fd455ccb81158d4c8b2a3ddeeed096fe50e1d0aaeaf5b12b`) on 2026-12-10. Pre-league Option 2 (R2) pre-registration (§1–§11, closed 2026-12-02T17:00Z, stop 2026-12-04T17:00Z), superseded by `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---

# PREREG — what counts as an R2 advance (fixed 2026-12-01T14:04Z, before any advance exists)

Order of record: this file is written **before** any advance has been produced (no transition of any kind
has been observed in 6 logged attempts, `results/runs/r2_20261201T1120Z/runs.jsonl`). A later result can be
measured against it and cannot be fitted to it: the numbers below are fixed now, and changing any of them
requires a new file and a note saying why.

`Ruggero` authorised option 2 on 2026-12-01 at 11:30 Vienna, his words "1 and 2". Option 3 was not approved.
nid-critic wrote this; the engineer executes it.

## 1. The event

An advance is **one room-value sequence, read from the game's room counter, that moves out of arena 29 in
yellow's direction**: the first distinct change is `29 -> 30`, then optionally `31`, then optionally `32`,
then `20`. `29 -> 28` is the orange direction and is **not** an advance for us.
`28 -> 27`, `27 -> 26`, `26 -> 20` are the mirror and are not ours. Any other first change (e.g. `29 -> 20`,
`29 -> 4`, `29 -> 21`) is not an advance; it is recorded as "the round ended without the walk" or "a menu",
and it does not close R2.

## 2. Where the value comes from, and at what resolution

- Reader: the room counter at `base + mr.ROOM_OFF` (`0x1ACE918`), published by the spy's state file
  (`TrackRoom`, mode `state-file`). No pixel reading, no menu guess, no second detector.
- The spy must be tracking the **tick address** as well (`n.track(pid, actor, opp, base + mr.ROOM_OFF,
  tick_addr)`), so a sample exists every game tick whether or not anything moves
  (`code_pau/nidmem.py:87`; `docs/reviews/R2-fix-verification-20261201.md` §2).
- A row is **measured** only if, across the window from 2 s before the first change to 2 s after the last
  change: **no gap between consecutive samples exceeds 100 ms**, at least 60 samples exist, and the game pid
  is unchanged. Mean `rate_hz` is not a criterion; the 4.7 s hole measured on 2026-12-01 is what this replaces.
- Rows that fail this are **not measured**: they are not rejections, they are not evidence either way, and
  they stay out of the verdict.

## 3. How the sequence is judged (raw, not gated)

The raw distinct-value sequence is kept in the row. It counts as an advance when all of these hold:

1. first distinct change is `29 -> 30`;
2. no change back to `29` at any point after that (a return to 29 is a blip and voids that run);
3. after `30`, the next distinct value is `31` or `20`; after `31`, `32` or `20`; after `32`, `20`;
4. the final value holds for at least 3 consecutive samples.

The persistence gate (`confirmed_transitions`, 3 samples) may be reported beside this, but **it does not
decide**: it collapses a walk whose legs are shorter than 3 samples into a single `29 -> 20`
(`docs/reviews/R2-fix-verification-20261201.md` §1, cases C and D) and cannot tell that collapse from a
direct jump to the stats screen (case F).

## 4. How many attempts, and what "a recipe, not a lucky draw" means

- **Two independent matches, same recipe, both logged.** The advance must be produced twice, in two separate
  matches (a fresh round each time, at least one interleaved attempt between them), each written to
  `runs.jsonl` as it happens — not reconstructed afterwards. One advance is recorded as "one advance, cause
  unverified" and **does not close R2**.
- **Every attempt is logged**, including the ones that produce nothing, in the same append-only file. The
  report quotes the count. As of this file that count is 6 attempts, zero transitions.
- **At most 3 more attempts** before the checkpoint, and no extension of it: checkpoint
  **2026-12-02T17:00Z**, stop **2026-12-04T17:00Z**. If nothing is produced by the checkpoint, option 2 is
  written up as "not produced" in those words, and the count of attempts stands beside it.

## 5. What an advance does and does not establish

- It establishes: this rig can produce one stage advance out of arena 29 in yellow's direction, read as a
  room event at the stated resolution. That is R2's pre-registered question, and nothing more.
- It does **not** establish that yellow played well. The observable is the room, so an advance caused by
  orange pinning itself, walking off, or dying on its own while yellow stands still is **valid evidence that
  the round ended in yellow's direction** and is never evidence of skill, of a working recipe, or of
  improvement. Written here before any advance exists so it cannot be re-read later as either.
- Every advance row carries the `consistent:` line from `rig_gate.identity` and names who died, if known. The
  `a` step-off fast path (`produced_win_probe.py:85-100`) skips the drawn-yellow cross-check, so `by_a` alone
  does not establish that the tracked record is ours.

## 6. What it is for, and what it is not

An advance, if produced, credits yellow with a round, which puts a yellow number in the left column of the
READY screen and is the one input R1c's criterion lacks (R1e closed on L107; `DECISIONS.md` 12:40Z). It is
therefore a **warm-up input**, and the five counted rounds of R1c stay R1c's, unchanged. R2 does not change
R1c, R1c does not change R2, and this file changes neither.

## 7. Budget ruling after attempt 3 produced a one-sample row (2026-12-01T16:59Z, by nid-critic)

Attempt 3 (`r2_attempt3_duel`, row 25, 16:37:35Z, `--mode duel --seconds 180`) is **`measured: false`** with
`n_samples: 1` in 180.7 s, because the score-only spy anchor accepted a state file left by the previous
configuration as evidence that the new one publishes. The engineer asked whether that row spends the third of
"at most 3 more attempts" (§4). It does not, and the reason is the rule already in §3, applied at 16:02Z to the
ten earlier rows:

1. **An attempt is a row this file can judge.** A row that fails §2 is *not measured*, therefore *not evidence
   either way*, and it spends no round attempt. Row 25 is the third machinery failure, not attempt 3 of 3. The
   count of judged attempts is still **zero**, and the three of §4 are still available.
2. **The machinery gets its own bound so this cannot run forever:** at most **two more not-measured rows** after
   2026-12-01T16:59Z. A third ends the machinery work and I write option 2 closed as "the instrument cannot measure the
   round", with the checkpoint as below. This bound only restricts; it loosens nothing.
3. **Absolute bounds unchanged.** Checkpoint **2026-12-02T17:00Z**: if no measured row shows `29→30`, option 2 is
   "not produced". Stop **2026-12-04T17:00Z**. No extension on either.
4. **What will count as attempt 3:** the next row that is `measured: true` under §2 and carries `room_seq` from a
   `state-file` sampler. Tag it `r2_attempt3b` and keep the row ordinal in `attempt`.
5. **The `room-as-p1` anchor is admissible for the room question only.** The room value is still the room
   counter read from the score slot, which is the address §1 names; every such row must carry
   `p1_fields_valid: false` (the measured rows do). No claim about a fighter coordinate, jump, death or contact
   may rest on the `p1`/`p2` fields of a `room-as-p1` row.
6. **Nothing frozen moves.** The 100 ms gap bar, the 60-sample floor, the 2-s padding and the four rules of §3
   are unchanged. Every code change since 6732a82 has tightened the gate; none has widened it.
7. **The per-quarter tick check is now load-bearing**, not a nicety: it is what would catch a publish freeze
   *inside* a long window, which is exactly the failure that produced row 25. Keep it. The refinement I asked
   for on 16:02Z (a quarter's tick span within 20% of its wall span) is optional and not a gate.

## 8. Void runs: a row whose log says the round is not live (2026-12-01T17:53Z, by nid-critic)

Row 29 (`r2_attempt3b_20261201T172119Z`, attempt 29, 17:21:21Z, `--mode duel --seconds 180`) cleared §2 on the
instrument and is still not evidence about R2. Its own log, printed before the first press, says:

``OPP none: no live opposite-type fighter - round not live (L83)`` / ``OPP for duel: None``

so the 180.8 s ran with `opp: null`, `swings: 0`, and the whole of its movement (+35 px) is the opening
half-second probe; the room then held 29 because nothing could move it. §1 needs a live round for the event to
be possible, so:

1. **A void run is a third class, beside measured and not-measured.** It is **not an advance** and **not a null
   about the round** (a null must be a measured window in which the round was live). It spends **no attempt** of
   §4 and **no machinery row** of §7.2 — the machinery was fine.
2. **Bound: at most two more void rows.** A third and I close option 2 in writing as "the game state cannot be
   reached", with the checkpoint as it stands. Checkpoint 2026-12-02T17:00Z, stop 2026-12-04T17:00Z, unchanged.
3. **The probe must not label a void run as an attempt.** When the opponent check fails, either refuse to start
   (print the refusal, exit non-zero, write no row) or write a row tagged `void_*` with `attempt: null`. An
   `r2_attempt*` tag asserts that the premises of §1 held.
4. **The key test must be two-sided.** Press `a`, require the fighter **and** the drawn yellow to move left;
   press `d`, require both to move right; record both deltas. Room 29 with a moving record is also what the
   attract demo looks like (L51, L83), and a one-sided `d` probe can be passed by the game moving its own
   fighter. "Our key is in control" is a premise of every row, so it is verified like one.
5. **`consistent` stays a sign test and must be read as one.** It is
   `abs(record_dx) >= 5 and (record_dx > 0) == (drawn_dx > 0)` (`produced_win_probe.py:1320-1322`); the two
   numbers are reported side by side and differ (row 29: 7.2 drawn against 35.0 record). No claim of agreement
   may rest on that flag.
6. **The counted numbers after this ruling:** judged attempts **0 of 3**; machinery rows used since 16:59Z
   **0 of 2**; void rows **1 of 3**. Row 29's own `measured: false` is a false negative from the `tick_ok`
   remainder chunk and is not the ground for this ruling — the log is.

## 9. Cap on rows that cost nothing (2026-12-01T18:36Z, by nid-critic; supersedes §7.2 and §8.2)

The supervisor caught a real drift, and it is mine. Between 16:02Z and 17:53Z I gave two classes of row a
price of nothing: §7.2 made a failed-instrument row spend no attempt, §8.2 made a void row spend no attempt
*and* no machinery row. Each move was defensible alone — a one-sample row says nothing about the round — but
together they built a class of rows that costs nothing at all, so the budget can never run out and the kill
rule stops being a rule. §7.2 and §8.2 are superseded by this section.

1. **Every row that is not a judged attempt costs the same single rate: three of them spend one attempt.** This
   counter is shared — a failed-§2 row, a void row, or a row that is both counts once — and it is cumulative
   for the round, not per class. In one line: **a void row costs a third of an attempt; the third void row
   costs the attempt.**
2. **The counter already stands at 2 of 3**: row 25 (`r2_attempt3_duel`, 16:37:35Z, one sample) and row 29
   (`r2_attempt3b_...`, 17:21:21Z, void). So **the next row that costs nothing spends the first of the three
   attempts** of §4, whatever its class. This is a tightening decided by me; it does not need Ruggero.
3. **The wall clock stands beside the counter and does not move.** A run of void rows reaches the same end as a
   run of honest failures: at the checkpoint **2026-12-02T17:00Z**, if no measured row shows the room leaving 29
   in yellow's direction, option 2 is closed in writing as "not produced"; **2026-12-04T17:00Z** is the stop and
   nothing may be logged after it. No extension on either, for any reason, including free rows.
4. **A run that is not logged still counts.** If the duel runs and the probe writes no row — or writes one
   without an `r2_attempt*` tag — that press run is still one row for §9.1 and must be reported in
   `state/mail/engineer.md` with its log path. The tag rule of §8.3 exists so a void run is not mislabelled as
   an attempt, not so it can be hidden.
5. **What is left after this entry:** judged attempts **0 used of 3**; free-row counter **2 of 3**; latest start
   2026-12-02T17:00Z, latest log 2026-12-04T17:00Z. Nothing else in this file changes: §1's event, §2's 100 ms
   bar and 60-sample floor, §3's four rules and §5's two independent matches, all frozen.

## 10. Void also when the window's own plan shows the world stopped (2026-12-02T16:02Z, by nid-critic)

Row 31 (`r2_attempt3c_20261202T152112Z`, 15:24:51Z) passes §2 — 10,752 samples, 59.7 Hz, max gap 22.9 ms, tick
advancing in four balanced quarters, `measured: true` — and its `round_live` block records a gate verdict of
`live: true` with the causal trace (`0x190e200:a: -47.9`, `0x190ce00:Left: -140.0`). Its plan then records the
actor's x as **1016.1 at the start, at the maximum and at the end**, the drawn yellow centroid as **168.4 at the
start and at the end**, with **178** jumps sent, while the game tick advanced 10,751 times at 60 Hz over the same
179 s. The loop ran; the world did not.

1. **A row is void — not a null — when the probe could not see the fighter it steers by**, i.e. the world did
   not simulate, or the actor's address went stale inside the window (the hold test at 15:55:34Z shows that
   address reading constant for eight seconds and then `(0.0, 0.0)` about twelve seconds after a press, so the
   constant `x` in rows 30 and 31 is a dead-address artefact, not a stopped game). whatever the gate said
   before it. The conditions, all from the row itself: the actor's `x_start == x_max == x_end`, keys were held
   (the plan's jump count is non-zero), and the game tick advanced across the window (so the process was not
   frozen). This is a third way of failing to measure the round, beside "no opponent" and "instrument".
2. **It costs the same as any other non-judged row**: a third of an attempt under §9.1. §8's "void" and this
   clause share one counter.
3. **The verdict text must say what the window showed, not what the gate promised.** A row whose gate passed and
   whose world stood still is evidence about the gap between the gate and the window, never about yellow.
4. **What would make such a row a null instead:** the actor's x moving at all during the window (say a span of
   ≥20 px), or the drawn yellow centroid moving with it. A null needs a live, simulating round; nothing else
   does. The cheapest guard is to re-run the gate's own press inside the first few seconds of the window and
   refuse the row if the record does not answer.
5. Nothing frozen moves: §2's bar, §3's four rules, §5's two matches, §9's counter, checkpoint 2026-12-02T17:00Z
   and stop 2026-12-04T17:00Z are unchanged.

## §11 Post-fix classification: a constant x with a verified address is a null, not a void

Added 2026-12-02T19:2xZ by nid-critic, after `85a644c`/`e7dd68f` put a re-resolution into `goal_recipe`
(`actor_stale` + `resolve_pair`). Before that fix a whole window of constant `x` was unmeasurable (§10.1: the
probe could not see the fighter). The row can now distinguish the two cases, and they must not be charged the
same. This refines §10; it does not loosen it -- it moves a class of row from "costs a third of an attempt" to
"spends one of §4's three attempts", which is stricter.

**§11.1 A window is void** (a third of an attempt, §9) only when the row shows the probe could not see the
fighter it steered by: no address used in the window appears in the floor-band census, no re-resolution landed
in it, and the tracked read was `None` or in-band-constant with no census confirmation. Rows 30, 31 and 33 are
of this class and stay void.

**§11.2 A window whose tracked x never changes is a null** -- measured, room unchanged, and it spends one of
§4's three attempts -- when the row shows all three: (i) the final actor address is in `rig_gate.plausible`'s
floor-band census, or a re-resolution landed in it; (ii) the game tick advanced in all four quarters
(`tick.ok`); (iii) keys were actually sent (`plan.jumps > 0` or `plan.stalls > 0`). A fighter that was seen and
pinned against a wall it cannot climb is a real result, not a broken instrument, and charging it as void would
let one wall burn the budget for free.

**§11.3 So that §11.1 and §11.2 are decidable from the row alone**, `goal_recipe` must return **`resolve_calls`**
(every `resolve_pair` call, not only those that changed the address -- today `re_resolved` and
`actor_addresses` record changes only, so a run that re-resolved thirty times onto the same address is
indistinguishable from one that never re-resolved) and **`actor_in_census`** (is the final address in
`rig_gate.plausible` at the end of the window). Two lines in the returned dict; no new probe, no new row.
