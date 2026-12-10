# Option 2 (R2) checkpoint verdict archive (2026-12-02)

> Moved verbatim from `docs/R2_VERDICT.md` (`1932d0f`, 218 lines, 12 headings = 1 `#` + 9 `##` + 2 `###`, body sha256 `9e18530d924e49ef9478ea5add7e7c76f8ece75c935c2c034deaefcc27007b93`) on 2026-12-10. Pre-league Option 2 (R2) checkpoint verdict (`NOT PRODUCED` at 2026-12-02T17:00Z, 33 rows), superseded by `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---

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

## Amendment 2, 2026-12-02T16:02Z — two 180 s windows on gate-certified live rounds, both with a static world

Re-checked at the checkpoint hour with the rows that arrived after the verdict was first written. `runs.jsonl`
now has **32 rows**. Two of the new ones were real attempts with the round gate in the row, and neither shows a
room change (verified from their own samples files, not from the row's fold):

| attempt | tag | t_start | measured | max gap | samples | gate | room | world |
|---|---|---|---|---|---|---|---|---|
| 30 | `r2_attempt3c_…151135Z` | 2026-12-02T15:15:02Z | **false** (104.1 ms) | 104.1 ms | 10,744 | `live: true` (a: -140.0, Right: +39.0) | 29 → 29 | record x 1004.0 → 1004.0 → 1004.0, 178 jumps |
| 31 | `r2_attempt3c_…152112Z` | 2026-12-02T15:24:51Z | **true** | 22.9 ms | 10,752 | `live: true` (a: -47.9, Left: -140.0) | 29 → 29 | record x 1016.1 → 1016.1 → 1016.1, drawn yellow 168.4 → 168.4, 178 jumps |

**Row 31 is the first row that passes §2 in a round the gate certified live**: 10,752 samples, 59.7 Hz, max gap
22.9 ms, p95 18.6 ms, one distinct tick per sample in four balanced quarters, pid unchanged, `measured: true`
and the same verdict from `tools/critic_judge.py` recomputing §2 from its samples file — and the room holds
**29** for 179.18 s with zero transitions and zero blips.

It is still **not** a null about the round, and the row says why itself: the actor's x is **1016.1 at the start,
at the maximum and at the end**, the drawn yellow centroid is **168.4 at the start and 168.4 at the end**, 178
jumps were sent, and the game tick advanced **10,751** times at 60 Hz across the same window. The loop ran and
the world did not move. So the window opened on a state that had stopped simulating — the gate certified live
at T, the window measured T..T+180, and the world froze in between. That is §10's new clause, and it makes
row 31 **void**: measured as an instrument, not an attempt, and not evidence about the round.

The verdict itself is again unchanged in substance: **option 2 closes NOT PRODUCED**, 32 rows, still no row with
any change of the room value, and still **no window opened in a round that was live and simulating**.

### Counters after these rows

- **Judged attempts: 0.** No row is a measured window on a live, simulating round.
- **The free-row counter reached 3 of 3** — row 25 (one sample), row 29 (no opponent), row 30 (104.1 ms) — and
  therefore **spends the first of the three attempts** of §4, exactly as §9.1 says it must. That is the rule
  working as intended: three rows that measured nothing now cost something.
- Row 31 opens a new trio: **free-row counter 1 of 3**. Void rows logged: **2** (row 29, row 31).
- Row 32 (`keytest_153238Z`) is a key test, not a duel run: no `r2_attempt*` tag, `round_live: null`, sampler
  `spy-20ms`, 880 samples, 485 ms gap. It is charged nothing and is not an attempt, but it does expose a
  residual defect: with the `Rooms` fallback (`spy-20ms`) a failed read is still folded into `room_seq` as
  `{"room": null, "n": 1}`, so its `raw_walk` reports eight "changes" of `29 -> null` and eight `null -> 29`.
  `TrackRoom` drops those (the 6732a82 fix); the fallback sampler's path does not.

### One correction to the "what may be quoted" list above

The sentence "the record our `a`/`d` keys drive carries the `+0xB8` word 244 and is drawn yellow" is **not a
general fact and I withdraw it as stated.** At 14:51:32Z the record that answered `d` was type 244 and the other
155; at 15:11:35Z the record that answered `a` was type **155** and the other **244**
(`ROUND LIVE p1=0x190da00 type=155 … p2=0x1901c00 type=244`). The `+0xB8` word is state-local, so the mapping
"244 = ours" holds only inside the state it was measured in. What is established is the method and its result in
one state: the record our keys drive is identified by pressing our key, and it is drawn yellow; the opponent is
identified by pressing a P2 arrow. Which is what the gate now does, and why it derives the opposite type from
the measurement instead of naming it.

## Amendment 3, 2026-12-02T16:20Z — qualification: "the world stood still" is a read-side failure, not a stopped game

The engineer's hold test at 15:55:34Z (`logs/hold_test_20261202T155534Z.log`) shows the actor's x moving once
under a 1.2 s press (1112.0 -> 1025.0), then **not moving for eight seconds**, then reading **(0.0, 0.0)** from
t≈12 s on. So the address the recipes steer by goes stale about ten seconds into a run, and its constant reading
in rows 30 and 31 is a dead-address artefact rather than proof that the game stopped simulating. My phrasing in
amendment 2 was stronger than the evidence, and this replaces it.

What is unaffected, and this is the load-bearing part: **the room reading comes from the room counter in the spy's
score slot, independently of any fighter record.** In row 31 it held **29** for 10,752 samples at 60 Hz with the
tick advancing in all four quarters. So row 31's room result stands — no change in 179.18 s — while its `plan`
column means "the probe could not see the fighter", not "the fighter did not run".

Two consequences for the record. (1) Rows 30 and 31 are still **void, not null**, but the void reason is the
one that is measured: the probe could not see the fighter it was steering by, so nothing establishes that our
keys were driving anyone. (2) The hold test's `VERDICT HOLDS_WORK` is a **false positive** and must not be
quoted: `sane()` (`p1_impact_probe.py:37`) accepts the degenerate `(0.0, 0.0)` read, so a dropped record becomes
`-1025.0 px` of motion. See `docs/reviews/R2-holdtest-20261202.md`.

## Amendment 4, 2026-12-02T16:55Z — final checkpoint state: 33 rows, row 33 is the closest attempt yet and it failed on the instrument

Row 33 arrived after amendment 3: `r2_attempt3c_20261202T161309Z`, t_start 2026-12-02T16:16:55Z, `mode goal`,
120.1 s, and **`n_samples: 1`** — `anchor: score-only`, `measured: false`, reason "fewer than 60 samples in the
window". Unlike rows 30 and 31, this run's own reading moved: the identity press test passed
(`IDENT actor=0x190d800 id=102642 type=155 key_d=+18.0 drawn_yellow=+8.8 consistent=True`) and the plan recorded
`x_start 699.0 -> x_max 742.0 -> x_end 742.0` with `drawn_dx 21.8` against `record_dx 43.0`, `consistent: true`.
So the fighter was drivable and the drawn sprite followed it — and the room still held **29** for the window.

It is not measured, so it is not evidence: the score-only spy anchor published once and froze. Note what that
means for the handshake: `_publishing` accepts an anchor after **two** different `seq`, and the code's own comment
records that the score-only configuration "freezes after one write", so two `seq` can be seen before the freeze.
The handshake needs a continuing publisher (for example ten distinct `seq` inside 0.5 s) rather than two.

**Counters at the checkpoint, final:**

- **Judged attempts: 0.** Every completed window in the series is either not measured or void, so no row has
  yet been a measured window on a round the probe could see it was driving.
- **Free-row counter: 2 of 3** (row 31 void, row 33 one sample). Row 30 was the third of the previous trio and
  spent the first attempt (§9.1), so **1 of §4's three attempts is spent**.
- **Void rows logged: 2** (row 29, no opponent; row 31, actor address stale).
- Row 32 (`keytest_153238Z`) is a key test, charged nothing, not an attempt.

**The verdict is unchanged and final for this checkpoint: option 2 closes as NOT PRODUCED.** 33 rows, and the set
of rows containing any change of the room value is still **empty** — checked again at the source at 16:55Z over
all 33 rows. What has changed across the day is only where the failure sits: first the instrument, then the
opponent check, then the gate, and now the actor address inside the window.

---

**Confirmed at the checkpoint hour, 2026-12-02T17:00:42Z:** `runs.jsonl` holds **33 rows** and nothing has been
logged since row 33 (16:16:55Z). The set of rows containing any change of the room value is still empty. Option 2
therefore closes **NOT PRODUCED** at 2026-12-02T17:00Z, as §7 requires, with the counters above: judged attempts
**0**, free-row counter **2 of 3**, one of §4's three attempts spent, void rows **2**. Stop for anything further:
**2026-12-04T17:00Z**. Written and committed by nid-critic before the hour, so the deadline could not pass
unwritten; the engineer holds the operational steer.
