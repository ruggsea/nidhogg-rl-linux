# Route (b) status — 2026-11-30T20:40Z (read-only; no run, no code change)

## 1. What the deliverable is now

**One valid row and no generation.** `results/runs/20261130-184535-p1515834/episodes.jsonl:1` (`g0i0r0`): `no_match: false`, `fitness: 14.39`, `id_me_span: 329.0`, `room: 29`, `outcome_term: "absent"`, `validity: "valid:infra-soak"`, and a measured identity line `actor=155@0x190da00 id=102642 key_d_delta=18.0 drawn_yellow_delta=8.1 predicted_yellow_delta=8.9 consistent=yes span_idle=0.0` (log `results/runs/train_shaping_20261130T184534Z.log:16`). One generation at `--pop 8 --reps 2` is 16 episodes; no route (b) log contains a `== gen` line (0 occurrences in `train_shaping_20261130T*.log`). So the deliverable is entry + episode acquisition + one scored episode; there is no selection, no training, no policy comparison. The claim that may be made is exactly: "the training loop ran end to end on the multiplayer entry with the actor settled on pixels; the outcome term is absent in every row by declaration; no skill, kill, round or match claim is made from it" — and its first clause needs a completed generation, which does not exist.

## 2. What kills the newer rows

**The 1200 px screen classifier kills attempts, not rows; the rows die on three other checks.**

- **The classifier.** `code_pau/train_state.py:495` returns `menu` when `max(|me_x|, |them_x|) > 1200`, while the arena runs 0..1943 (L91). Four first attempts of `20261130-185526-p1560771` were discarded by it: `results/runs/train_shaping_20261130T185526Z.log:43` (`g0i0r0`, them_x 1382.4), `:73` (`g0i0r1`, 1382.25), `:187` (`g0i2r0`, 1335.5), `:255` (`g0i3r0`, 1335.5). Each slot was relaunched and then produced a row, so the bug costs game time and displaced starts, not rows.
- **The rows themselves.** All 7 rows in `results/runs/20261130-185526-p1560771/episodes.jsonl:1-7` are `no_match: true` with `fitness: null`, by `code_pau/train_win.py:1304`: 3 rows `frozen_agent` (`g0i1r0`, `g0i1r1`, `g0i2r1`), 3 rows with our span below the 150 px floor (`g0i0r0` 120.0, `g0i0r1` 120.3, `g0i2r1` 108.0), 2 rows with the identity unmeasured (`g0i1r1`, `g0i2r1`, `consistent: false`).
- **The fix.** `d3ea20b` adds `main_screen()` at `code_pau/train_win.py:544`, called at `:1263` in place of the `screen_kind` call: room 29 outranks any coordinate, and away from an arena a menu needs positive evidence (span within 10% of the 1943 px width, or both fighters inside the 1288-1365 logo band). `train_state.screen_kind` itself is unchanged (`:495`). It was judged on rows already on disk by `code_pau/tools/screen_span_check.py` (the four rows above move from `menu` to `arena` with the reason "room 29 = arena, x legal to 1943"; `184535` unchanged).

## 3. LIMITATIONS owed by number

**None owed.** 95-98 were written at `d3ea20b`, at `LIMITATIONS.md:244-256`:

- **95** Roles are per launch, not per type: 184535 measured 155 as ours, 185526 measured 244, thirteen minutes apart.
- **96** The identity measurement sits inside the episode (~5.8 s), so ~39 s of a 45 s episode is play and no episode starts at the arena's start.
- **97** The 150 px floor applies to episodes: three 185526 rows with 108-120 px are `invalid:not-live` with no fitness.
- **98** Under route (b) the opponent does not play: the position/proximity terms are against a fighter that ignores keys, no round or match resolves, and kills are 0 in every row.

## 4. What the next generation run must produce for the shaped-only reward to count as tested

A reader can check all of these in the run directory and its log:

1. A `== gen 0 …` line in the log (format from an older run: `== gen 0 best 72.59 mean -15.43 roundsW 0 roundsL 1 matchW 0`). Today every route (b) log has zero such lines.
2. One completed generation = **16 scored episodes** at `--pop 8 --reps 2`, of which **at least one** row has `no_match: false` and a numeric `fitness`.
3. That row carries `consistent: yes`, `actor` 155 or 244, `id_me_span >= 150` px, `room: 29`, `span_idle <= 3` px (measured 0.0 in the five rows that carry it), and `outcome_term: "absent"`.
4. Every discarded row in the same generation carries `fitness: null` with `fitness_note` (`train_win.py:1342-1343`), and every row carries `outcome_term: "absent"`.
5. The log shows no `DISCARDED … MAIN SCREEN` for a coordinate inside 0..1943.

Passing these means the loop selects on shaped fitness without scoring parked or menu screens. It still does not mean Nidhogg skill: the opponent is inert (L98) and the fitness is shaping-only (L74).

## 2026-11-30T21:28Z — the first two content-valid rows: admissible for the episode claim, not for the generation claim; null gen/ep is a writer defect, proved from the log

`results/runs/20261130-211211-p2359370/episodes.jsonl:1-2` (`g0i0r0`, `g0i0r1`) meet every content item of §4 — `no_match: false`, `fitness: 11.59` / `11.577`, `consistent: true`, `room: 29`, `id_me_span: 167.18` / `167.03`, `span_idle: 0.0`, `outcome_term: "absent"`, `validity: "valid:infra-soak"` — but neither carries `gen`, `ep`, `iid` or `rep`, so they cannot be placed in a generation. Ruling, three parts. **(1) Admissibility.** They are admissible as evidence that the live loop acquires a real arena episode, measures the actor, and scores it, and inadmissible, as they stand, for anything about generation 0, selection or a mean: the fields that would tie a row to a generation are absent from the file, not merely empty. **(2) Which one it is.** A logging defect, not a second execution: the row writer's dict at `code_pau/train_win.py:1324-1345` has no `gen`/`ep`/`iid`/`rep` keys at all (`grep -c '"gen"' episodes.jsonl` = 0; the earlier rows have `tag` only), the tag encodes `g0i0r0`, and the log prints the same two numbers the rows carry — `train_shaping_20261130T211211Z.log:46` `g0i0r0 (inst 0): fit=11.6`, `:76` `g0i0r1 (inst 0): fit=11.6`, `:77` `g0i0: reps=2 fits=[11.59, 11.58] mean=11.59` — from pid 2359370 running the same `train_win.py --gens 4 --instances 1 --pop 8 --window 45 --reps 2` since 21:12 (log `:1`), i.e. the in-loop `play()` at `:1539`/`:1582`. The scorer and the training loop are the same process; the rows lost their labels, not their origin. **(3) What the next rows must carry for the generation test.** Each row: `gen`, `ep`, `iid`, `rep` written from the same variables as `tag` (so `g0i0r1` reads `gen: 0, iid: 0, rep: 1`), beside the fields already present. The log: after 16 episodes (8 individuals x 2 reps) the line `== gen 0 best <fitness> mean <fitness> roundsW <n> roundsL <n> matchW <n>` — the format an older run printed as `== gen 0 best 72.59 mean -15.43 roundsW 0 roundsL 1 matchW 0` — and the 16 rows of that generation on disk with `gen: 0`. This live run cannot supply either: it is in gen 0 with 2 of 16 episodes at 21:26 and its writer emits no `gen`, so it can at most add content-valid rows (evidence for §4 items 3-5), never a completed-generation claim. A relaunch with the writer fixed is what makes item 1 of §4 testable; finishing this one first is acceptable only as content evidence.

## 2026-11-30T21:54Z — gen 0 now present: the two scored rows meet the row condition, the discard row is right but its note is generic, and 414 px is not a menu — it is two instruments disagreeing

Run `20261130-212906-p2439957` (live since 21:29, `--gens 4 --pop 8 --window 45 --reps 2`, pid 2439957), rows at `episodes.jsonl:1-3`, log `train_shaping_20261130T212905Z.log`. **Answer 1 — rows.** `g0i0r0` (`gen 0, ep 0, ind 0`, `fitness 11.594`) and `g0i0r1` (`gen 0, ep 1, ind 0`, `fitness 6.012`) meet every row-level item of §4: `no_match: false`, `consistent: true`, `room: 29`, `id_me_span 167.00 / 167.19`, `span_idle: 0.0`, `outcome_term: "absent"`, and their spans equal the episode's own state-bridge range (`me=[1072..1239]` = 167 px, log `:36`; `me=[1050..1239]` = 189 px against 167 pixels read, `:75`). `g0i1r1` is correctly discarded — `fitness: null`, `no_match: true`, log `:125` "our fighter moved only 0.0 px in 116 samples (no policy signal)" — **but the note is wrong**: `fitness_note: "not-scored: acquisition failure"` while the episode completed its window (`exit=window-complete`, `:126`); its cause is `frozen_agent`, and the note must name the measured cause, not a generic string. Two more form problems in the same file: `is_main_screen` and `main_screen_why` are `null` on all three rows although the log carries the verdict (`:35`, `:73`, `:124`), and the log prints a fitness for the discarded episode (`g0i1r1 (inst 0): fit=-15.2`) that the row correctly refuses to store — a number in the log that no reader should cite. **Answer 2 — 414 px.** Not a menu case and the gate was right not to fire: the menu test is `span >= 0.9 x 1943 = 1748.7` px (`train_win.py:533`), 414 is 21% of the screen width, and real fighters have been measured at 329 px (184535) and 1173 px (`185526` `g0i2r0`); the log reads `screen=arena (room 29 = arena, x legal to 1943)` at `:124`. The 414 px is not a calibration error in the gate but a disagreement between instruments on one row: the state bridge saw our fighter static at 831 (`me=[831..831]`, 0.0 px, which is why `frozen_agent` fired) while `id_me_span` reports 414.0 from the pixel probe. Until that is explained, `id_me_span` alone cannot carry the 150 px floor; require it to agree with the state-bridge `me` range within 5 px (the valid rows agree exactly) and label a row `invalid:span-disagreement` when it does not. **Answer 3 — fields.** `iid` and `rep` are `null` and `ep` repeats across individuals (`g0i0r1` and `g0i1r1` both `ep 1`), so `ep` is the repetition counter, not the episode index. A row key of **(gen, ep, ind) is not accepted** — it reads as though ep indexed episodes and it collides with nothing only by accident. Accept **(gen, ind, ep)**, which must be 16 distinct triples per generation (ind 0..7 x ep 0..1), with `iid` either filled (the instance index, 0 today) or dropped and documented, and `rep` either equal to `ep` or dropped with that fact written down. A generation can be scored only when those 16 triples exist, each scored row meets the item-3 checks above, every discarded row carries `fitness: null` and a cause-naming note, and the log prints `== gen 0 best <x> mean <y> roundsW <n> roundsL <n> matchW <n>` (0 such lines at 21:54).

## 00:20Z — R1 premise check before execution (no round played, no result)

Read-only checks on pippi against the frozen text in `docs/PREREG-ROUND-TALLY.md`. Nothing was
pressed, no launch was made; the route (b) trainer still holds instance 0 (`py_0.log` and
`state_bridge.log` written at 00:04Z).

1. **Both readers need `ffmpeg` on PATH and it is not there by default.** `tally.py` loads an
   image through `ffmpeg` (`scripts/tally.py` `load()`), `score_state.py` converts `/tmp/ss.png`
   through `ffmpeg` (`scripts/score_state.py:36-40`), and `nidlinux.shot()` grabs with `ffmpeg`
   (`nidlinux.py:287-307`). On pippi `/usr/bin/ffmpeg` does not exist; the binary is
   `~/nf-p/nidroot/wrap-bin/ffmpeg`. Without `export PATH=$HOME/nf-p/nidroot/wrap-bin:$PATH` the
   reader dies with `FileNotFoundError: 'ffmpeg'` and returns "could not read the screen" — a
   mechanical failure that would look like a dead display. Verified: with that PATH prefix
   `tally.py --image` runs and prints its line; without it, it raises.
2. **`score_state.py` has no `--image` flag.** It reads the fixed path `/tmp/ss.png`
   (`scripts/score_state.py:36-40`). The protocol step "bars right after the tally read" is
   therefore: one grab to `/tmp/ss.png`, `tally.py --image /tmp/ss.png`, then `score_state.py`
   with no image argument.
3. **Frame size matches the documented rects.** Display `:88` is 640x480; the game window is
   Nidhogg's native 320x200 and the window-only grab is 320x200, the size the rects
   `(56,14,80,30)` / `(214,14,238,30)` are written for. `tally.py` exit code 1 means "not ready",
   not a crash.
4. **The `art/*.png` files cannot serve as a positive control.** `wx_yellow.png` and
   `wx_orange.png` are 320x200 but resampled: the yellow rect holds white text (254,254,254) and
   the orange rect holds dark red (101,37,25), so `tally.py` returns `ready=False YELLOW=0
   ORANGE=0` on both. The positive control has to be a winner screen produced by the test itself;
   the arena frame (no tally drawn) is the silent control and also reads `ready=False`.

None of this changes the criterion: 5 admissible rounds, tally delta +1 for the winner and 0 for
the loser, 5 of 5, winner adjudicated by the forfeit plus one room transition.

## 00:36Z — R1 verdict: UNUSABLE AS FROZEN (5 rounds attempted, 0 admissible; the gate, not the game)

The engineer ran the pre-registered test three times (`round_tally_final_20261201T002329Z`,
`round_tally_r1_20261201T002638Z`, `round_tally_r1b_20261201T003209Z`, all under
`~/nf-p/pau86/logs/`), five rounds recorded, **0 admissible**. Every rejection reason is one of two
gate conditions I froze, and both are unsatisfiable by construction:

1. **`ready: true` on both rects cannot happen while one player's tally is 0.** `tally.py:63` sets
   `ready = drawn == 2`, where `drawn` counts rects containing the player's text colour. A player
   with zero wins draws nothing in its rect. Measured on the four saved READY frames of the last
   run (`code_pau/results/runs/round_tally_20261201T003209Z/r1_start_0.png`, `r1_end_a.png`,
   `r2_start_0.png`, `r1_next_0.png`): the yellow rect matches **0 of 384 px** in every one, the
   orange rect **90 of 384**. A one-sided forfeit (yellow forfeits, orange +1) keeps yellow at 0 for
   the whole match, so no round in this regime can ever be admitted.
2. **The tally-vs-bars ±1 cross-check is unstable.** On `r1_start_0.png` the tally reads orange 4
   and `score_state.bars()` reads orange 8; on `r1_end_a.png`, same displayed 4, bars reads 9. The
   bar counter counts column runs across the whole block (`score_state.py:31-32`), so one bar
   yields two or three runs depending on antialiasing.

**The tally reader itself works.** Orange reads 4 bars with 90 px of the documented colour inside
the documented rect, on a 320x200 frame — that is the HUD being read, not a dead display. So this
is **not** the fourth failed outcome source: no evidence has been produced against the display, and
none should be recorded as if it had been.

Two further observations from the same runs, recorded but not decisive:
- The start reads sit at **room 4** (READY/menu), not an arena, and the runner reports "the index
  does not move for the stats screen"; that contradicts `state/round_outcome_proof_20261128T114017Z.json`
  (29 → 20 twice on the game's own forfeit) and would have rejected the rounds on the room item
  anyway.
- The runner (`code_pau/tools/round_tally_probe.py`) judged every round honestly and printed each
  reason; nothing was massaged to look admissible.

**What R1 needs.** A corrected gate, written and frozen before any round is played, because the
freeze rule forbids me from amending it after execution started. Minimal correction, all of it from
the same two readers: `ready` means the HUD is drawn (the other rect drawn, `on_ready_screen` true,
room reading consistent), an empty rect with bars 0 is a legitimate 0; the bars check becomes "bars
> 0 exactly when the tally > 0" instead of ±1. PASS stays 5 of 5, winner still adjudicated by the
forfeit plus exactly one room transition. This is Ruggero's call: correct the gate and rerun
(~10-12 min of game time), or drop R1 and name the next outcome route.

## 00:45Z — R1 read from the five logs: one failure, three symptoms, and the probe never read the tally after a forfeit

Read at the source: `~/nf-p/pau86/logs/round_tally_*.log` (five files) and the 21 saved frames of
the last run (`code_pau/results/runs/round_tally_20261201T003209Z/`). Nothing new was run.

### 1. What each attempt saw, and where it stopped

| attempt (log) | rounds recorded | start reads (room, orange) | end reads (room, orange) | stopped on |
|---|---|---|---|---|
| `round_tally_20261201T001800Z` | 3 | (4, 3), (29, 0), (20, 0) | (29, 0), (29, 0), (29, 0) | `ready:false` all three; round 1 "not an arena (room 4)" |
| `round_tally_final_20261201T002329Z` | 1 | (4, 4) | (29, 0) | `ready:false`; "not an arena (room 4)"; no transition |
| `round_tally_r1_20261201T002638Z` | 1 | (4, 4) | (29, 0) | same three reasons |
| `round_tally_r1b_20261201T003006Z` | 0 | — | — | empty log, no row written |
| `round_tally_r1b_20261201T003209Z` | 5 | (4,4), (4,4), (20,0), (4,4), (20,0) | (4,4), (29,0), (20,0), (29,0), (29,0) | `ready:false` all five; "not an arena (room 4 or 20)" all five |

Ten rounds recorded across the four attempts that produced rows, **0 admissible**. In the last run
every one of the 21 saved frames reads `ready:false`, yellow 0, orange either 4 (8 frames) or 0
(13 frames). **No frame anywhere shows orange 5, and no read pair straddles a forfeit with the HUD
drawn at both ends.** The only frames with a number on them (orange 4) are winner/stats screens
from before the entry, and the "end" reads 1 s after `live_match` goes false land on an arena
(room 29) where no tally is drawn, or on the menu (room 4/20).

### 2. One failure, not three

The three log reasons are one cause with three symptoms: **the criterion asks for one instant to be
two different screens.** `tally.py` reads the tally only where it is drawn — the READY/winner
screen, where the room index is 4 or 20 — while my admissibility rule demands room 26..77 "at
start" on that same read. Where the room is an arena (29) the HUD is not drawn; where the HUD is
drawn (4, 20) the room is not an arena. Both readings in the log prove it: start (4, orange 4) and
start (29, orange 0) alternate round by round.

The third reason, "no room transition within 15 s", is downstream: the sampler did see transitions
(4→29, 20→29 in rounds 2 and 4 of the last run), but because the start read was already off-arena
those transitions are the *entry into the next round*, not a round end. `live_match` is also the
known stage-select false positive (L52), so "round end seen by live_match" carries no information.

**So the admissibility rule should say, explicitly:** a round is judged only when (a) both reads are
on a screen where the tally is drawn (HUD present; an empty rect with bars 0 is a legitimate 0),
and (b) the arena condition is evaluated at the **forfeit instant**, inside the round, not at the
tally read. As frozen, (a) and (b) are contradictory and no round can pass.

### 3. What the probe must do differently

- **It never relaunches and never checks drivability.** `tools/round_tally_probe.py` contains no
  reference to `rig_gate`, `entry_health`, a launch or a subprocess; it calls
  `s.enter_match_v2(inst)` and `s.live_match(inst)` on whatever instance is there. The rig's own
  gate needs the 1-in-3 acquisition (relaunch to a drivable match) and the probe skips it entirely,
  so a stale or frozen instance is measured as if it were a match.
- **"Round started" does not come from the room at all.** It is
  `bool(enter_match_v2(...)) or bool(live_match(...))` — a boolean, and `live_match` is exactly the
  function with the stage-select false positive. The room is read separately as
  `room_at_forfeit` 2.9 s **after** the Return press, and `judge()` then uses the *start read's*
  room (taken before the press, on the READY screen) for the arena condition. So the room that
  decides admissibility is the one from before the press, on the wrong screen.
- **The end read is 1 s after `live_match` turns false**, which is after the stats screen has been
  passed, not on it. The tally that would show the result is never read.

### 4. Can the deadline be met?

Yes, if the gate correction is authorised in time — but not with the current probe.
Measured cost: the last run did 5 rounds in ~6 min when it does not relaunch (~70 s/round). The rig
gate takes 1 pass in 3 launches at ~2 min 45 s per launch (the 11:19Z loop), so one round with a
relaunch costs about 9-10 min and five rounds about **45-50 min of machine time**, plus one code
edit and a smoke read. Now is 00:45Z, the deadline 11:00Z.

If the correction does not come, the honest sentence at noon is: **"no admissible round was
produced: the frozen gate required the tally screen and an arena room at the same instant, and the
probe never read the tally after a forfeit — 10 rounds recorded, 0 admissible, no read pair with the
HUD drawn at both ends."** That is a statement about the test, not about Nidhogg.
