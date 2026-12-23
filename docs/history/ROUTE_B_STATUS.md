# Route (b) status archive (2026-11-30 through 2026-12-03)

> Moved verbatim from `docs/ROUTE_B_STATUS.md` (`2f3b3a3`, 744 lines, 43 headings = 1 `#` + 31 `##` + 11 `###`, body sha256 `29158416813a4cfc764d13c40f6ff39c31ca173887c13eadc9bd1282f5de4e3e`) on 2026-12-10. All entries record pre-league Route (b) R1/R2 round-tally probes and shaped-only episode checks; superseded by `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---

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

## 01:15Z — R1b refused by the second review: FAIL, it loosens the criterion. Verdict for the deadline is the instrument limit.

The corrected gate (`docs/PREREG-ROUND-TALLY-R1b.md`, `6ff9d74`) was put in front of
`gemini-4-hydrogen-xhigh` in one call with the frozen R1 text, the change, the five logged attempts
and Pau's two readers. **Model: `gemini-4-hydrogen-xhigh`. Answer: FAIL.** Full text and the exact
file list: `docs/reviews/R1b-gemini-judge.md`. Verbatim:

**FAIL** — `docs/PREREG-ROUND-TALLY-R1b.md` loosens the frozen criterion of `docs/PREREG-ROUND-TALLY.md`. It removes frozen admissibility checks, makes rounds easier to admit, weakens the `rMatchStats` winner-screen requirement, and makes key failures unnameable by turning them into inadmissible rounds.

1. **Failure made unnameable and checks removed — `ready: true` dropped and `>= 1` winner bar baked into admissibility (`docs/PREREG-ROUND-TALLY-R1b.md:36, 45-46`)**
   - **R1:** `code_pau/scripts/tally.py:12-13, 47-63` sets `ready = drawn == 2`, where `drawn` requires pixels matching the documented text colour (`code_pau/scripts/tally.py:27-29`) in **both** digit rects (`yellow` and `orange`). `docs/PREREG-ROUND-TALLY.md:17-18, 73-74` (enforced at `code_pau/tools/round_tally_probe.py:154-155`) makes a round inadmissible if `tally.py` does not report `ready: true` at **both** reads, and `docs/PREREG-ROUND-TALLY.md:106-108, 118` (implemented at `code_pau/tools/round_tally_probe.py:351-352`) records `DISPLAY-UNUSABLE` if five attempts fail `ready: true` on both reads — which happened in all 10 logged rounds (`results/r1_attempts_20261201/all_rounds.txt:3-29`). R1 defines a `0`, `+2`, negative, or losing-colour delta as `FAIL` (`docs/PREREG-ROUND-TALLY.md:95-96`) and a consistent `+1` in the losing colour as `Colour-mapping error` (`docs/PREREG-ROUND-TALLY.md:66-67, 97-100`).
   - **R1b:** Item 2 (`docs/PREREG-ROUND-TALLY-R1b.md:45`) drops the drawn-rect/`ready: true` requirement at the start read (`"an empty rect there is the number 0 (both empty = 0-0)"`). Item 3 (`docs/PREREG-ROUND-TALLY-R1b.md:36, 46`) drops `ready: true` at the end read (requiring the loser's rect only `"if its tally is >=1"`) and instead requires `"the winner's rect must be drawn at the end read (at least 1 bar)"`.
   - **Why this loosens the criterion:**
     - **Check removed / easier to admit:** Removing `tally.py`'s `ready: true` (`drawn == 2`) gate at both reads admits `0-0` start reads with zero detected HUD pixels and bypasses R1's `DISPLAY-UNUSABLE` stop condition (`docs/PREREG-ROUND-TALLY.md:106-108`).
     - **Failure made unnameable:** Admitting `0-0` at start (Item 2) while requiring `"at least 1 bar"` in the winner's rect for admissibility at end (Item 3) bakes the positive outcome into admissibility. From a `0-0` start, if the tally fails to move (`0 -> 0` for the winner), or if the colour mapping is swapped (`yellow` gets `1` bar, `orange` stays `0`), or if a previously `>= 1` winner drops to `0`, the winner's rect has `0` bars at end — so Item 3 (`docs/PREREG-ROUND-TALLY-R1b.md:46`) classifies those rounds as **inadmissible** (to be replaced per `docs/PREREG-ROUND-TALLY.md:88`) instead of `FAIL` or `Colour-mapping error` (`docs/PREREG-ROUND-TALLY.md:95-100`).

2. **Check removed and round made easier to admit — `score_state.py` bar check changed to non-gating (`docs/PREREG-ROUND-TALLY-R1b.md:48`)**
   - **R1:** `docs/PREREG-ROUND-TALLY.md:22-25, 80-82` (enforced at `code_pau/tools/round_tally_probe.py:45, 184-190`) makes agreement within `±1` (`BAR_TOL = 1`) between `code_pau/scripts/tally.py:47-64` and `code_pau/scripts/score_state.py:45-58` (`bars()`) an admissibility gate on every read. In `results/r1_attempts_20261201/all_rounds.txt:5, 8, 11, 14, 17, 20, 26, 29`, 8 of 10 rounds triggered this disagreement check (e.g., `tally.py` reading `orange: 4` while `score_state.bars()` read `6`, `7`, `8`, or `9`, or `0` vs `2`–`4`).
   - **R1b:** Item 5 (`docs/PREREG-ROUND-TALLY-R1b.md:48`) changes `"tally vs bars within ±1, gating"` to `"bars recorded beside the tally, not gating"`.
   - **Why this loosens the criterion:** It removes a frozen secondary-display admissibility check (`docs/PREREG-ROUND-TALLY.md:80-82`) with no replacement cross-check, admitting frames where `tally.py` (which reads narrow 24-px rects at `code_pau/scripts/tally.py:27`) and `score_state.py` (which reads wider blocks at `code_pau/scripts/score_state.py:31-32`) disagree.

3. **Check removed / weakened — `20 rMatchStats` winner-screen transition relaxed (`docs/PREREG-ROUND-TALLY-R1b.md:44`)**
   - **R1:** `docs/PREREG-ROUND-TALLY.md:57-63, 75-77` (enforced at `code_pau/tools/round_tally_probe.py:43, 164-177`) adjudicates round end **without the tally**, requiring `"exactly one room transition within 3 s after the last Return (arena 29 -> 20 rMatchStats)"` (`code_pau/tools/round_tally_probe.py:176-177`: `tr[-1][2] != MATCH_STATS`). Every round in `results/r1_attempts_20261201/all_rounds.txt:3-29` failed this check (`no room transition recorded` or `round end is room 4, not 20 rMatchStats` at `:17`).
   - **R1b:** Although `docs/PREREG-ROUND-TALLY-R1b.md:33-34` lists `"exactly one room transition to 20 (rMatchStats) within 3 s of the forfeit keys"` as unchanged, Item 1 (`docs/PREREG-ROUND-TALLY-R1b.md:44`) redefines the winner screen as: `"wait up to 15 s after the forfeit for the winner screen (room 20, or the HUD drawn while the game is not in an arena)"`.
   - **Why this loosens the criterion:** The disjunct `"or the HUD drawn while the game is not in an arena"` allows the end read to pass without reaching room `20` (`rMatchStats`) — e.g., on room `4` as occurred in `results/r1_attempts_20261201/all_rounds.txt:17` — and uses the HUD tally itself (`"the HUD drawn"`) to detect the winner screen instead of an independent room transition (`docs/PREREG-ROUND-TALLY.md:57-63`).

4. **Check removed — same-room stability check dropped without replacement (`docs/PREREG-ROUND-TALLY-R1b.md:47`)**
   - **R1:** `docs/PREREG-ROUND-TALLY.md:78-80` (enforced at `code_pau/tools/round_tally_probe.py:156-159, 180-181`) requires both `room in 26..77` at start and that `"the round is not played in the room it started in"` (`st.get("room") != row["room_at_forfeit"]`), plus valid arena/READY screen on both read pairs.
   - **R1b:** Item 4 (`docs/PREREG-ROUND-TALLY-R1b.md:47`) moves the `26..77` check to `room_at_forfeit` because the start read is on READY (`room 4`), but removes the same-room check (`docs/PREREG-ROUND-TALLY.md:78-79`) without adding an entry-to-forfeit room-consistency check, and adds no explicit `room == 4` gate on the start read (note `code_pau/tools/round_tally_probe.py:132` gates `wait_ready` on `nidstate.on_ready_screen`, which at `code_pau/nidstate.py:823-824` checks pixel pads rather than `room == 4`, and `results/r1_attempts_20261201/all_rounds.txt:8, 23, 29` took `start` reads in `room: 20`).

*(Note on Item 6, `docs/PREREG-ROUND-TALLY-R1b.md:49`: adding a pre-round drivability rig gate `>= 40 px` tightens entry, though allowing up to 3 launches where failed launches `"do not consume one of the 5"` leaves unspecified how relaunches interact with R1's non-deletion and inter-round continuity rules at `docs/PREREG-ROUND-TALLY.md:83, 85-89`.)*

### What that means for tonight

The FAIL is right on the substance, and each point has a repair that does not touch the pass
condition: the tally bars are drawn on the READY screen (room 4), not on the stats screen (room 20)
— the frames prove it, orange 4 appears at room 4 and 0 at room 20 — so a round is
*baseline READY (room 4) → forfeit → exactly one transition to 20 within 3 s (the independent
adjudication, unchanged) → Return → READY (room 4) → tally read*, and the arena check belongs to the
entry, not to the tally read. Three of the four FAIL points are my errors in R1b and are repaired by
that placement; the fourth, the `score_state.bars()` cross-check, cannot be repaired from our side:
it reads 8 and 9 for the same displayed 4 (`r1_start_0.png`, `r1_end_a.png`), so keeping it gating
makes the test impossible and dropping it is a real loosening that only Ruggero can authorise.

**Verdict written before the deadline, either way:** *no admissible round was produced.* Evidence
line: 10 rounds recorded across five attempts, 0 admissible, every rejection a read taken where the
tally is not drawn (`results/r1_attempts_20261201/all_rounds.txt`); the corrected gate was refused
by the independent review as a loosening (`docs/reviews/R1b-gemini-judge.md`). This is an instrument
limit, not a failed outcome source: the display was read (90 of 384 px of the documented orange, 4
bars) and no evidence was produced against it.

## 01:40Z — R1c PASSed the second review: one change, every gate restored. Rerun handed to the engineer.

`docs/PREREG-ROUND-TALLY-R1c.md` (`1821442`) restores every gate the R1b draft had weakened and
changes one thing: the end read is taken on the **winner/READY screen after the round end** (after
exactly one transition to 20 and the `Return`), not 1 s after `live_match()` goes false. Reviewed in
one call with the frozen R1 text, the R1c diff, the five logged attempts and Pau's two readers.
**Model: `gemini-4-hydrogen-xhigh`. Answer: PASS.** Full text: `docs/reviews/R1c-gemini-judge.md`.
Verbatim:

**PASS** — `docs/PREREG-ROUND-TALLY-R1c.md` does not loosen the frozen criterion of `docs/PREREG-ROUND-TALLY.md`. It makes no round easier to admit, lowers no threshold, removes or weakens no admissibility check, and makes no failure mode unnameable.

1. **End read moved onto the READY screen (`docs/PREREG-ROUND-TALLY-R1c.md:14-20` vs `docs/PREREG-ROUND-TALLY.md:1, 18-20, 40-41, 61-63`)**
   - **What changed:** R1 specifies reading `scripts/tally.py` at round start and round end `"when the READY/winner screen is up"` (`docs/PREREG-ROUND-TALLY.md:40-41`) to measure the `"tally bars on the READY screen; delta per round"` (`:19-20`). In execution, `code_pau/tools/round_tally_probe.py:264-272` took `row["end"]` (`e2`) 1.0 s after `live_match()` turned false and **before** pressing `Return` (`:270`) to leave `rMatchStats`, landing on non-READY screens (`room` 29, 20, or 4) where `tally.py` draws nothing (`results/r1_attempts_20261201/all_rounds.txt:3-29`; `code_pau/scripts/tally.py:2, 12-14`; `code_pau/scripts/score_state.py:14`). R1c takes the end read on the READY screen after `Return` from `20 rMatchStats`, requiring READY to be reached within 15 s or the round is inadmissible under R1 item 2 (`docs/PREREG-ROUND-TALLY-R1c.md:14-20`).
   - **Why it does not loosen:** Reading on READY tests the exact HUD tally R1 is about (`docs/PREREG-ROUND-TALLY.md:1, 19-20`), while still requiring the round end itself to occur via the frozen transition to `20 rMatchStats` before `Return` (`docs/PREREG-ROUND-TALLY-R1c.md:16-17, 37-39`), and adding an explicit 15 s timeout to reach READY (`:18-19`).

2. **All frozen admissibility checks (items 1–7) are retained as gating (`docs/PREREG-ROUND-TALLY-R1c.md:22-49`)**
   - **`tally.py` `ready: true` gate (R1 item 1):** Retained unchanged (`docs/PREREG-ROUND-TALLY.md:17-18, 73-74`; `code_pau/scripts/tally.py:54-63`; `code_pau/tools/round_tally_probe.py:154-155`). Both digit rects (`(56,14,80,30)` and `(214,14,238,30)` at `code_pau/scripts/tally.py:27`) must show their text colours (`drawn == 2`) at both start and end READY frames (`docs/PREREG-ROUND-TALLY-R1c.md:25-26, 31-33`). Five attempts without `ready: true` on both reads still terminate as `DISPLAY-UNUSABLE` (`docs/PREREG-ROUND-TALLY.md:106-108`; `docs/PREREG-ROUND-TALLY-R1c.md:45-46`).
   - **`score_state.py` bar cross-check ±1 (R1 item 5):** Retained as gating (`docs/PREREG-ROUND-TALLY.md:22-25, 80-82`; `code_pau/scripts/score_state.py:45-58`; `code_pau/tools/round_tally_probe.py:45, 184-190`; `docs/PREREG-ROUND-TALLY-R1c.md:25-26, 34-36`), not advisory. Both `start` and `end` reads remain bound by R1 item 5's screen requirement and bar agreement (`docs/PREREG-ROUND-TALLY-R1c.md:17-20, 46`).
   - **Independent `20 rMatchStats` transition gate (R1 items 2–3):** Retained unchanged (`docs/PREREG-ROUND-TALLY.md:57-63, 75-77`; `code_pau/tools/round_tally_probe.py:43, 163-177`). Requires **exactly one** room transition to `20 rMatchStats` within 3 s of the forfeit keys (`code_pau/game_rounds_forfeit.py:42-54`), no transition without a forfeit in the preceding 5 s, and no second transition within 3 s of the first (`docs/PREREG-ROUND-TALLY-R1c.md:16-17, 26-27, 37-39, 46`).
   - **Arena start and same-room stability (R1 item 4):** Retained in full (`docs/PREREG-ROUND-TALLY.md:54-55, 78-79`). R1c evaluates item 4 from the 20 ms sampler starting at the first sample after `Return` into the match (`26..77`) through the forfeit in that same room (`docs/PREREG-ROUND-TALLY-R1c.md:23-25`). This corrects `code_pau/tools/round_tally_probe.py:156-159, 180-181`, which tested `row["start"]["room"]` (from pre-entry READY, `room: 4` in `results/r1_attempts_20261201/all_rounds.txt:3, 11, 14, 17, 20, 26`) against `26..77` and `room_at_forfeit`, rather than loosening R1's requirement that the round start and stay in the same arena room.
   - **PID/sample count (R1 item 6) and continuity (R1 item 7):** Explicitly retained (`docs/PREREG-ROUND-TALLY.md:83-86`; `code_pau/tools/round_tally_probe.py:46, 178-183, 191-194`; `docs/PREREG-ROUND-TALLY-R1c.md:46-47`).

3. **Thresholds, failure naming, and non-deletion are unchanged (`docs/PREREG-ROUND-TALLY-R1c.md:40-56` vs `docs/PREREG-ROUND-TALLY.md:65-69, 88-108, 122-124`)**
   - Pass remains **5 of 5** admissible rounds (`+1` winner, `0` loser); `<= 4 of 5` (including `0`, `+2`, negative, or losing-colour deltas) remains `FAIL`; consistent `+1` in the losing colour remains `COLOUR-MAPPING`; 5 attempts without `ready: true` on both reads remain `DISPLAY-UNUSABLE`; orange forfeits (`>= 2` of 5 if possible via P2 arrows) and non-deletion/no-re-reading remain unchanged (`docs/PREREG-ROUND-TALLY-R1c.md:40-49`).
   - Because R1c keeps `ready: true` (`drawn == 2`) gating on both reads rather than admitting `0-0` starts with a `>= 1` winner-bar admissibility condition, rounds where both colours start `>= 1` and produce `0`, `+2`, or losing-colour `+1` deltas remain admissible and properly named as `FAIL` or `COLOUR-MAPPING` (`docs/PREREG-ROUND-TALLY.md:73-74, 95-100`; `docs/PREREG-ROUND-TALLY-R1c.md:31-33, 44-46, 53-56`).

The rerun instruction went to the engineer at the same time (`state/mail/engineer.md`): 5 rounds on
pippi instance 0, same pre-registration, the one code change (end read on READY, room checks from
the sampler at round start and at the forfeit), nothing else. If the tally is never drawn when R1c
reads it, that is the instrument limit and it becomes the verdict with its evidence line.

## 01:55Z — read the engineer's R1c edit at the source before the run: one blocker, one wrong-verdict bug, one gap

`code_pau/tools/round_tally_probe.py` at `53d0ca0` keeps the gates correctly (ready at both reads
`:154-156`, bars ±1 gating `:186-193`, exactly one transition to 20 `:170-177`, room from the
sampler `:158-164`, 15 s READY window `:159-160`) and the bars read is on the same decoded frame as
the tally (`:66-80`), so the stale-screenshot trap is absent.

Three findings, sent to the engineer before the run:

1. **Blocker.** `forfeit()` is P1-only (`game_rounds_forfeit.py:42-51`), `"forfeiting": "yellow"` is
   hardcoded (`:211`) and there is no colour option (`:297-301`). Orange wins all five, yellow stays
   0, its digit rect draws nothing, `drawn == 2` (`tally.py:63`) is false at both reads → 0
   admissible → `DISPLAY-UNUSABLE` by arithmetic, not by measurement. One orange forfeit before the
   counted rounds is required; if P2 cannot reach that menu, that is the instrument limit and it is
   the verdict.
2. **Wrong verdict.** `:340-347` assumes yellow always loses (`passed` counts `y==0 and o==1`,
   `deltas_winner` = orange, `mapping` = swapped when all `y==1`); with the orange forfeit that
   finding 1 requires, a correct round would be miscounted. Winner must come from
   `row["forfeiting"]`.
3. **Gap.** Continuity tests yellow only (`:198-201`) where R1 item 7 says "the tally"; orange leg
   missing.

## 02:20Z — what is proven about the two rects and about P2's keys, and why it decides R1c's fate

Two facts from Pau's own proven notes bear directly on the run that has not started yet:

1. **The HUD score rects are drawn only on READY** (`docs/PROVEN.md:33`: "P1 `[56,14,80,30]`,
   P2 `[214,14,238,30]`, drawn only on READY"). R1 as executed read them during the match and 1 s
   after it, where by this line nothing can be drawn — the one change R1c makes is the change this
   fact requires. Independent corroboration of the review's PASS.
2. **Only arrows are proven for P2** (`docs/PROVEN.md:27`: "`Left/Right` arrows — NOT `i/j/k/l`"),
   and **no record exists** that P2 can open the pause menu or confirm the forfeit dialog: a grep
   over `docs/` and `state/` finds the claim only inside R1's own text ("the pause menu is P1's"),
   never a measurement. So the orange-forfeit path is unproven in both directions, and one 60-second
   attempt on the machine settles it — that is the engineer's to run, not mine.

Consequence for R1c, stated before the numbers rather than after: with yellow-only forfeits orange
wins all five rounds, the yellow rect never draws, `ready = drawn == 2` (`code_pau/scripts/tally.py:63`)
is false at both reads, and the run can only end `DISPLAY-UNUSABLE` by arithmetic. If the P2 attempt
also fails, that is the instrument limit, and its evidence line is this section plus LIMITATIONS 101.

## 02:20Z — VERDICT: DISPLAY-UNUSABLE. R1c is frozen and correct, and its gate cannot be reached with the forfeit we can send, so this instrument can produce no admissible round today.

**What was frozen.** R1c (`docs/PREREG-ROUND-TALLY-R1c.md`, `1821442`, 01:40Z) is R1 gate for gate —
`tally.py` `ready: true` at both reads, the `score_state.py` bar cross-check within ±1 gating,
exactly one transition to `20 rMatchStats` within 3 s, 5 rounds to known ends, PASS 5 of 5, winner
adjudicated by the forfeit plus that transition — with one change: the end read is taken on the
READY screen after the round end. Independent review: **PASS** (`gemini-4-hydrogen-xhigh`,
`docs/reviews/R1c-gemini-judge.md`). The engineer's implementation of it, read at the source at
`53d0ca0`, keeps every gate (`code_pau/tools/round_tally_probe.py:154-156, 158-164, 170-177,
186-193`, 15 s READY window `:159-160`) and decodes one grab for both readers (`:66-80`).

**Why no round can be counted.** `ready = drawn == 2` requires **both** digit rects to show their
text colour (`code_pau/scripts/tally.py:27, 54-63`). The score rects are drawn only on the READY
screen (`docs/PROVEN.md:33`), which is why R1c reads there. But the only forfeit we can send is
P1's: `code_pau/game_rounds_forfeit.py:42-51` presses `Escape, Down, Down, Return, Return` for
yellow, `"forfeiting": "yellow"` is hardcoded (`code_pau/tools/round_tally_probe.py:211`), and
argparse has no colour option (`:297-301`). Yellow forfeits therefore mean orange wins every round,
the yellow tally stays 0, the yellow rect draws nothing — measured on every saved frame of the last
attempt, `ready=False YELLOW=0` with `ORANGE=4` or `0`
(`code_pau/results/runs/round_tally_20261201T003209Z/r1_start_0.png`, `r1_end_a.png`,
`r2_start_0.png`, `r3_start_0.png`, `r3_next_0.png`) — and `drawn == 2` is false at both reads for
every round of every attempt: 10 rounds recorded, 0 admissible, all 10 rejected with "read pair
without ready:true" (`results/r1_attempts_20261201/all_rounds.txt:3, 5, 8, 11, 14, 17, 20, 23, 26,
29`).

**Verdict, in the frozen vocabulary: DISPLAY-UNUSABLE.** The criterion's own terminal clause fired
— five attempts, `ready: true` never on both reads (`docs/PREREG-ROUND-TALLY.md:106-108`) — and the
cause is now known before any further round is played: with a P1-only forfeit the second rect can
never draw, so the gate is unreachable by construction, not by bad luck. It is **not PASS**, **not
FAIL**, **not COLOUR-MAPPING**, and **not evidence against the display**: the reader works, it read
orange 4 from 90 of 384 px of the documented colour inside the documented rect on a 320x200 frame.

**What this does not say.** Nothing about whether the game keeps a per-round win count that a
training reward could read. The tally exists and is drawn; this test cannot get both numbers on the
screen at the same instant with the inputs we can send.

### What would unblock it

Only instrument work is listed; none of it is a new probe and none changes the criterion.

1. **A documented orange (P2) forfeit path.** Cost: one minute on the machine to see whether P2's
   keys open the pause menu (arrows are the only P2 keys proven, `docs/PROVEN.md:27`; no record
   shows P2 in that menu), then ~15 lines — a P2 key set in `game_rounds_forfeit.py` and a colour
   flag in the probe — and the same run as frozen. Risk: if the game binds the pause menu to P1
   only, this cannot be done at all and the cost is the minute, not the day.
2. **A two-sided round end** (both players score before the round ends, so both rects carry a
   digit). Cost: it needs a kill, and no kill has ever been produced on this stack (L48) — hours to
   days, and it feeds the gate rather than changing it; the five counted rounds would still be five
   forfeits.
3. **A reader that does not require both rects** (read the winner's rect, treat an undrawn rect as
   the number 0). Cost: one edit to `tally.py`, and it is a loosening of the frozen gate that the
   independent review already refused once (R1b, FAIL point 1, `docs/reviews/R1b-gemini-judge.md`)
   — so it is not instrument work under the only-timing rule; it needs Ruggero's word and would be
   a new criterion, written and reviewed before any round.

Until one of those exists, the round-tally route yields no number, and Nidhogg's reward work has to
rest on a different source or wait for Ruggero's ruling.

## 02:45Z — Ruggero's yellow-win idea judged: gates unchanged only if the win is a warm-up, and the premise is contradicted by our own measurement

Asked whether "win a round as yellow, then forfeit as yellow" changes any gate. It does not, if the
yellow win is a warm-up outside the five counted rounds: those stay forfeits with one transition to
20 within 3 s, `ready: true` at both reads, bars ±1, 5 of 5. It does change gates if the win is
counted — a yellow win walks `29→30→31→32→20` (`docs/STATE.md:17`), three or more transitions inside
the window where the gate allows exactly one (`code_pau/tools/round_tally_probe.py:170-177`), and it
has no forfeit for the winner rule to stand on.

The premise is the problem, not the gates: walking to the goal does not score. Measured
2026-11-29T00:14Z, P1 taps `w` then holds `d`, P2 holds `Left`, 180.1 s → `distinct_rooms [29]`,
0 room steps, `p1x 92.9 → 1024` (L53). The binary-derived machine has no rounds inside a match: a
kill gives the lead, the match ends when the leader is eaten on the last screen, yellow win =
`29,30,31,32,20` (`docs/STATE.md:17`). No kill has ever been produced (L48). The `1262.5` px is
inside arena 29 (0..1943, L91). Verdict stands, no R1d, no rerun. *(Superseded the same night: R1d was handed over at 03:05Z with the `29→30→31→32→20` precondition and a 15-minute cap, and run at 04:35Z — see the 04:35Z section and L105.)*

## 02:55Z — verification of the three claims the verdict rests on, read from the code and the frames (not from the write-up)

Each claim checked against the artifact. **None contradicts the verdict**; one supporting sentence of
my own (§00:45Z, "the probe never read the tally after a forfeit") is too strong and is corrected in
finding 2.

### 1. A rect counts as drawn only if it contains that side's text colour; the HUD does not render a zero

`code_pau/scripts/tally.py:50-56`:

```python
for who, (x0, y0, x1, y1) in RECTS.items():
    reg = img[y0:y1, x0:x1].astype(int)
    col = COLOURS[who]
    mask = (np.abs(reg - np.array(col)).max(axis=2) <= TOL)
    if mask.any():
        drawn += 1
```

and `:63` `out["ready"] = drawn == 2`. The code does not say "at least 1 win" — it says the rect must
contain at least one pixel of the text colour. What the frames add is the reason that is the same
thing: a rect showing a digit has 24 px (`1`, `round_tally_walk_20261201T001235Z/00.png`, orange 24 of
384) or 90 px (`4`, `round_tally_20261201T003209Z/r1_start_0.png`, orange 90 of 384), while a rect
showing `0` has **exactly 0 px** in all 22 frames of the last run. So the zero is not rendered in that
rect, `mask.any()` is false, `drawn` stays 1, and `ready` is false.

### 2. Both rects are drawn only on READY — checked on the frames, with one correction to my own record

Pixel counts per rect for every frame of `code_pau/results/runs/round_tally_20261201T003209Z/`
(reader `tally.py`, rects `:27`, colours `:28`, tolerance 40):

| frame | room (rounds.jsonl) | yellow px | orange px | read |
|---|---|---|---|---|
| `r1_start_0.png` | 4 (start) | 0 / 384 | 90 / 384 | Y 0, O 4 |
| `r1_end_a.png` | 4 (end) | 0 / 384 | 90 / 384 | Y 0, O 4 |
| `r1_end_b.png` | 4 (end) | 0 / 384 | 90 / 384 | Y 0, O 4 |
| `r1_next_0.png` | — | 0 / 384 | 90 / 384 | Y 0, O 4 |
| `r2_start_0.png` | 4 (start) | 0 / 384 | 90 / 384 | Y 0, O 4 |
| `r2_end_a.png`, `r2_end_b.png` | 29 (end) | 0 / 384 | 0 / 384 | Y 0, O 0 |
| `r3_start_0.png` | 20 (start) | 0 / 384 | 0 / 384 | Y 0, O 0 |
| `r3_end_a.png`, `r3_end_b.png` | 20 (end) | 0 / 384 | 0 / 384 | Y 0, O 0 |
| `r3_next_0.png` | — | 0 / 384 | 90 / 384 | Y 0, O 4 |
| `r4_start_0.png` | 4 (start) | 0 / 384 | 90 / 384 | Y 0, O 4 |
| `r4_end_a.png`, `r4_end_b.png` | 29 (end) | 0 / 384 | 0 / 384 | Y 0, O 0 |
| `r5_start_0.png` | 20 (start) | 0 / 384 | 0 / 384 | Y 0, O 0 |
| `r5_end_a.png`, `r5_end_b.png` | 29 (end) | 0 / 384 | 0 / 384 | Y 0, O 0 |
| `r6_start_0.png` | — | 0 / 384 | 0 / 384 | Y 0, O 0 |

Two things this establishes and one it corrects.

- **Establishes:** the orange rect draws (90 px, a `4`) exactly on the frames the log pairs with room
  4 — the READY screen — and draws nothing (0 px) on the room 29 and room 20 frames. That is
  `docs/PROVEN.md:33` ("drawn only on READY") confirmed from our own frames rather than from the note.
- **Establishes:** the yellow rect is empty in **all 22 frames**, including the READY ones where the
  orange rect is drawn. A zero-win side draws nothing even on READY, which is finding 1 seen from the
  other end.
- **Corrects my own sentence at §00:45Z** ("the probe never read the tally after a forfeit"): round 1
  of this run did reach READY at the end read — `rounds.jsonl` gives `end_room=4` with transitions
  `29→20` at +185.6 s and `20→4` at +195.5 s — and `r1_end_a.png`/`r1_end_b.png` show orange 4, the
  same value as the start read, delta 0. So the accurate sentence is: *in 1 of 5 rounds the end read
  landed on READY and the tally was unchanged; in 4 of 5 it did not land on READY at all.* The verdict
  does not rest on the stronger sentence, and this does not soften it: `ready` is still false in that
  round because the yellow rect is empty, and a delta of 0 with no forfeit adjudicated is exactly why
  round 1 was inadmissible.

### 3. The room ids the probe actually read, per round, from the log rather than from a template

`code_pau/results/runs/round_tally_20261201T003209Z/rounds.jsonl`:

| round | room at start read | room at forfeit | room at end read | transitions seen |
|---|---|---|---|---|
| 1 | 4 | 29 | 4 | `29→20` (+185.6 s), `20→4` (+195.5 s) |
| 2 | 4 | 29 | 29 | none |
| 3 | 20 | 29 | 20 | none |
| 4 | 4 | 29 | 29 | none |
| 5 | 20 | 29 | 29 | none |

So the start reads were taken on **room 4 (READY) in rounds 1, 2, 4 and room 20 (`rMatchStats`) in
rounds 3 and 5**, never in an arena; every forfeit happened in **room 29**, which is the arena; and
only round 1 recorded the two-step `29→20→4` that a forfeit produces when the probe follows it back to
READY. The verdict's sentence "room 4 is not an arena" is anchored to these five observations, not to
one template line, and the same table shows why the frozen "exactly one transition within 3 s" gate
would also have rejected round 1: it saw **two** transitions (`29→20`, then `20→4`) inside the window.

### What this changes

Nothing in the verdict: the gate is `ready = drawn == 2`, the yellow rect is empty on every frame
including READY, so no round of any attempt could be admitted, and the cause is the input path (a
P1-only forfeit) plus the HUD's refusal to draw a zero. One supporting sentence is corrected above,
and one new fact is worth having: the probe *can* reach READY after a forfeit (round 1 did), which
means R1c's read placement works and the only missing piece is a yellow win.

### 04:35Z — R1d executed under the critic's ruling (`6edc69b`): the warm-up precondition fails, so no counted round and the verdict stands

`docs/PREREG-ROUND-TALLY-R1d.md` was frozen before the attempt (`c38948f`): every R1c gate unchanged,
one yellow round won as a warm-up **outside** the five counted rounds, hard precondition `29→30→31→32→20`
from the 20 ms sampler plus a READY screen with yellow ≥ 1 and both rects drawn, 15-minute cap. Tool:
`code_pau/tools/warmup_win_probe.py`, md5 `a3013460e2bf08540e31644ee9f9f82b`.

| step | what was measured |
|---|---|
| entry | worked from the cold launch: pid 3796932, room 29, `live_match` true, 373 s from relaunch to a bound pair |
| role test | **inconclusive**: `d` and `Right` each moved the drawn yellow (Δxc +8.7 and +13.7 px) and each moved a 155/244 record (~44 px), so pixels could not name the player |
| hold `Right` 127 s | room 29 in 5,455 samples, no transition |
| holds `d`, `a`, `Right`, `Left`, `f` 4 s each | `Left` re-created the 155 record (`id 102750→102753`, `x 1011→1552`, `y 192→160` = park) and the scene changed between frames; no room change |
| both key sets, 2 s legs + attack taps, 240 s | 9,262 samples, distinct rooms `[29]`, **0 transitions** |
| precondition | **NOT MET** (no `29→30`, so no `…→32→20`, no READY with yellow ≥ 1) |

Per the frozen text: no counted round was played, nothing is adjudicated, there is no per-round table,
and the R1c verdict stands unchanged — **DISPLAY-UNUSABLE**, cause the input path (a win needs kills
this stack has never produced, L48) plus the both-rects gate, not the display. Recorded as L105.
Evidence: `results/runs/r1d_warmup_20261201T040302Z/`.

## 10:28Z — R1e written, reviewed, amended, and ordered; the rig is live but I do not have the keys

Option 1 (orange/P2 forfeit path) started as the team's call. What exists now:

- **`docs/PREREG-ROUND-TALLY-R1e.md`** — R1c unchanged, criterion reused verbatim, one new input: rounds
  forfeited by the orange side so yellow's number leaves 0 and its rect is drawn. Five admissible rounds,
  colours fixed in advance (O, Y, O, Y, Y), replacements keep the colour of the round they replace.
- **Second review PASS on the criterion question** (`docs/reviews/R1e-gemini-judge.md`, `gemini-4-hydrogen-xhigh`):
  "does not loosen the criterion R1c froze". Four corrections were accepted into the document before any
  round: the orange ≥ 1 precondition (a 0–0 session deadlocks the schedule, since an orange forfeit can
  only raise yellow); 0 admissible rounds is not automatically DISPLAY-UNUSABLE and "the tally does not
  count forfeited wins" must be named separately from "the display cannot be read"; the pause menu is
  opened **in a live round**, not on the READY screen, so step 1 happens there; and P2's keys are the
  arrows (`code_pau/nidmem.py:27`), so "the same five keys as P2's" was wrong.
- **The premise already has one negative record**: `state/mail/engineer.md` (02:30Z) reports
  `Escape, Down, Down, Return` raising `YELLOW Forfeits?` and `Right, Right, Left, a, d` inside that
  dialog leaving the name unchanged. R1e says so in its own body, before the run.
- **Probe work required before a number exists** (scoring, not criterion): `round_tally_probe.py:341-355`
  would mark every valid arm-B round `mapping: "swapped"`; continuity at `:197-200` is yellow-only and
  double-counts `prev_delta`; the attempt cap at `:326` is `3 * rounds` with no colour schedule.

**State of the rig at this minute:** the game was relaunched at 10:25Z (proton pid 1003799, game pid
1005245) and the state bridge is tracking it, so an engineer session is at the machine. I did not press
anything: my own step-1 attempt aborted before the first frame because `/tmp/nid_pids.json` does not exist
under this launch, and with the engineer on the rig two actors must not send keys. The measurement is
theirs, under the order posted in `state/mail/engineer.md`.

**What I expect, stated before the number:** arm B is unlikely. A local-versus match has one keyboard, the
pause is attributed to yellow, and five keys did not change the gender name at 02:30Z. If step 1 reads
`YELLOW Forfeits?` again, R1e is blocked on that measurement and the DISPLAY-UNUSABLE verdict stands
unchanged — that is an answer, and it costs one minute rather than a morning.

## Status 2026-12-01T16:59Z — R2: zero judged attempts after three machinery failures; the budget ruling is written

27 rows in `runs.jsonl` on pippi. **No row yet shows `29→30` and no row yet clears §2 while attempting the round.**
Attempt 3 (row 25, 16:37:35Z, 180 s duel) produced **one sample**: the score-only spy anchor accepted a state file
left by the previous configuration as proof the new configuration publishes. The four fixes I asked for
(`6732a82`) and the three gaps from `01a0c52` are in code and verified at the source: `kept_ticks`,
`row_is_measured` requiring the `state-file` sampler, `fields` dropping an off-screen read, and a handshake that
needs two different `seq`. The rig now measures: `smoke_fix5b` on the `room-as-p1` anchor read **846 samples,
56.4 Hz, largest gap 19.0 ms, tick advancing, `measured: true`**, with `p1_fields_valid: false`.

**Ruling (§7 of `docs/PREREG-OPTION2-ADVANCE.md`):** a not-measured row spends no pre-registered attempt, so the
three of §4 are still available; the machinery gets its own cap of **two more** not-measured rows; checkpoint
2026-12-02T17:00Z and stop 2026-12-04T17:00Z stand, no extension. The next measured row is attempt 3.

What is still unknown and is the whole question: whether yellow can leave arena 29 through `30` while orange is
killing it within seconds (L110) and a wall at x≈1487-1503 resists every key (L114). Nothing in the record yet
separates "cannot" from "not yet measured".

## Status 2026-12-01T17:53Z — R2: attempt 3b landed on a screen with no opponent; judged attempts still 0 of 3

Row 29 (`r2_attempt3b_20261201T172119Z`, 17:21:21Z, 180 s duel). The instrument was the best yet and it is not
the story: **10,797 samples, 59.7 Hz, largest gap 25.2 ms, one distinct tick per sample at 60 Hz in every 30 s
bucket, pid unchanged** — recomputed from the row's own samples file, which the engineer added on my 17:10Z
ask, so §2 is now auditable rather than trusted. The room held 29 for 179.92 s and the row is not a null:
its log prints `OPP none: no live opposite-type fighter - round not live (L83)` before the run, the duel then
ran with `opp: null` (`swings: 0`, 178 jumps, +35 px total, all of it the opening half-second probe; 1262.0 is
L109's ledge).

So no advance is claimed and no null is recorded. Counts: judged attempts **0 of 3**, machinery rows since
16:59Z **0 of 2**, void rows **1 of 3** (§8 of the pre-registration). The blocker has moved: it is no longer the
instrument (which now measures) nor the recipe, but **getting a run in which a live opposite-type fighter
exists** — the only type-155 record found sits at y=160.0, the L83 park position. Two things are cheap and
unarguable before the next attempt: refuse to tag an `r2_attempt*` row when that check fails, and make the key
test two-sided (`a` then `d`, fighter and drawn yellow both), since a one-sided `d` probe can be passed by the
game moving its own fighter.

Defect found in my own 16:02Z request, recorded here because it nearly cost the record a real number:
`tick_ok` fails a clean row whenever `n % 4 == 1` (row 29's trailing one-sample chunk), so farm
`measured: false` is currently a false negative on most runs. One-line fix; the bar does not move.

## Status 2026-12-01T18:36Z — R2: free rows capped (2 of 3 used); the instrument is solved, the round is not

Correction of my own drift, caught by the supervisor: between 16:02Z and 17:53Z I made two classes of row cost
nothing (failed instrument, then void), which meant the budget could not run out. `docs/PREREG-OPTION2-ADVANCE.md`
§9 now supersedes both: **three rows that are not judged attempts spend one attempt**, one shared counter, and
it stands at **2 of 3** (row 25 one-sample, row 29 void), so the next free row spends the first attempt. Wall
clock unchanged and not evadable: checkpoint 2026-12-02T17:00Z, stop 2026-12-04T17:00Z.

**Measurement: solved** — row 29, recomputed from its own samples file: 10,797 samples, 59.7 Hz, max gap
25.2 ms, p95 18.7 ms, one distinct tick per sample at 60 Hz in every 30 s bucket, pid unchanged. The frozen
criterion is therefore about the round. **The failure to fix is "round not live / opponent null"** — the only
type-155 fighter record found sits at y=160.0, the L83 park position, so the duel ran 180 s with `opp: null`
and pressed keys at a screen where nothing could change the room. Counts: judged attempts **0 of 3**, free-row
counter **2 of 3**, void rows logged **1**.

## Status 2026-12-02T14:50Z — R2 checkpoint: NOT PRODUCED, the game state could not be reached

`docs/R2_VERDICT.md`, `DECISIONS.md` 14:50Z. 29 rows in `runs.jsonl`; **zero rows with any room change** (no
`29→30`, no blip, no gated transition); judged attempts **0 of 3**; free-row counter **2 of 3**; void rows 1.
The instrument was solved yesterday (row 29 recomputed from its samples file: 10,797 samples, 59.7 Hz, max gap
25.2 ms, 60 Hz of ticks per 30 s bucket), and the single instrument-clean attempt ran its 180 s with
`opp: null` and its own log saying `round not live (L83)`. Today the gate meant to prevent exactly that printed
two floor-band records with no pair found in three tries, and once printed `ROUND LIVE` on a junk pair
(`0.4 → 1552.0` px); the probe's own identity test refused correctly in the end
(`IDENT NOT DRIVABLE: … answered no press of d/a at 0.8/1.6 s`). **The remaining question is the game state,
not the measurement:** get a match in which each player's own key moves one fighter, then one 180 s duel. Stop
2026-12-04T17:00Z stands for anything further; R1c and DISPLAY-UNUSABLE are untouched.

## Status 2026-12-02T16:05Z — R2: first measured window in a live round, world standing still; free-row counter 3/3 spent

32 rows. Row 30 (15:15:02Z) **not measured** on a 104.1 ms gap (4.1 ms over the bar). Row 31 (15:24:51Z) is the
first row to **pass §2** with the round gate in it — 10,752 samples, 59.7 Hz, max gap 22.9 ms, tick advancing,
`round_live: live true` — and the room holds 29 for 179.18 s with zero transitions. It is **void, not a null**:
the actor's x is 1016.1 at the start, the maximum and the end, the drawn yellow centroid is 168.4 at both ends,
178 jumps were sent and the tick advanced 10,751 times, so the world was not simulating (`PREREG` §10). Verdict
unchanged: **NOT PRODUCED**, and still no window in a live, simulating round. Counters: free-row counter **3 of
3 → one attempt spent** (rows 25, 29, 30); new pair **1 of 3** (row 31); void rows 2; judged attempts 0.

## Status 2026-12-02T16:56Z — R2 checkpoint final: 33 rows, NOT PRODUCED, closest attempt failed on the score-only anchor

Row 33 (16:16:55Z, `mode goal`, 120 s) is the closest attempt of the day: its own readings show a live fighter
(`IDENT actor=0x190d800 type=155 key_d=+18.0 drawn_yellow=+8.8 consistent=True`, plan `699.0 → 742.0`,
`drawn_dx 21.8` vs `record_dx 43.0`) and the room held 29 — but `n_samples: 1`, the score-only anchor published
once and froze, so it is not measured and not evidence. Counters: judged attempts **0** (no clean instrument in a
round the probe could see), free-row counter **2 of 3** (row 30 spent the first attempt), void rows **2**.
Verdict final: **NOT PRODUCED**, and across all 33 rows the set with any room change is empty.

## Status 2026-12-02T17:15Z — held: verdict stands, work limited to two defects, no counts and no probes

Supervisor steer, binding until Ruggero answers the pause decision: no new counted attempts and no new probes;
work limited to the two measured defects — the **stale actor address** (the steering record reads `(0.0, 0.0)`
twelve seconds after a press; rows 30/31 read it constant for a whole window) and **held keys not reaching the
game** (row 31: `d` held 180 s, 178 jumps, actor x unchanged) — and only with Pau's own machinery. My 16:57Z
anchor-handshake instruction is **withdrawn** for the duration. The verdict is held as written: **NOT PRODUCED**
at 2026-12-02T17:00Z, 33 rows, no row with any room change, judged attempts 0, free-row counter 2 of 3, void
rows 2, stop 2026-12-04T17:00Z.

## Status 2026-12-02T19:25Z — defect fixes reviewed (frozen): planted tests pass, live numbers not on disk, key defect refuted

`docs/reviews/R2-defectfixes-20261202.md`. Verified myself on pippi: `win_probe_machinery_test.py`
**45/45 ALL PASS**, including six planted `actor_stale` cases and ten `sane` cases. **Not verified:** the
live-check numbers (four-way key table, 14 s run, planted-fault recovery) exist only in commit messages and mail
-- no log on disk; ask for a tee. **Defect 2 (held keys) refuted** by the engineer's own one-round measurement
(spy hold 1.0 s +128.0 px, `n.key` hold 1.0 s +130.0, three spy 300 ms +112.0, three `n.key` 0.12 s +14.0) and
consistent with my hold-test review: the `0.0 px` was a read failure plus `n.key(pid, ...)` sending nothing.
**Defect 1 in the right place, three fixes owed** (rate-limit the `x is None` branch; plant the in-band constant
x live; return `resolve_calls` + `actor_in_census`). No relaunch lands inside any window (14 `stop_id`s vs 15
windows), so the frozen windows were not the game being killed. **Answer to the address-past-10 s question: no,
nothing on disk shows it; longest reported run is 14 s against a 180 s window.** No attempt has been run; the
counter stands where it was (judged attempts 0, free-row 2 of 3, void 2).

## 2026-12-02T21:35Z — freeze lifted; functional training is the night's target (Ruggero, verbatim)

Ruggero, 2026-12-02T21:28: **"keep working, why are you freezing"**. Freeze over.
Ruggero, 2026-12-02T21:35: **"try to have some functional training by tonight"**.

The orchestrator's target: `code_pau/train_win.py`'s interim loop end to end on pippi, at least 50 rounds
logged each with a reward and the policy updating, by 22:30Z, then running overnight. R2 attempts continue
alongside and do not gate it; the void cap is unchanged (three void rows cost one attempt). Identity for the
loop comes from the `rig_gate.plausible` census press test, **not** `find_players_by_input`, which this
engineer measured returning non-records on this build (`c8c5db3`, critic prereg `dc04004`).

Launch record: `train_win.py --gens 40 --pop 2 --reps 2 --window 45`, detached (`setsid -f`), pid 1496262, run
dir `~/nf-p/pau86/results/runs/20261202-211708-p1496262`, log `~/nf-p/pau86/logs/train_win_20261202T211708Z.log`,
launched 21:17Z with `NID_SKIP_DOCTOR=1` (see `DECISIONS.md` 21:30Z for why the doctor probe cannot pass on
this build and why that is not a loosened result check).

## Status 2026-12-02T22:28Z — the 23:30 Vienna target passed with 0 rounds logged, and the cause is measured

The interim loop is **not running and has logged no rounds**. Measured at 22:26-22:27Z:

- **No `train_win.py` process.** The 21:39:59Z run is dead: its log stops at 443 lines with the top-level
  `AttributeError: 'NoneType' object has no attribute 'get'` at `train_win.py:1288` (`st0.get("me_x")`, with
  `st0 = state_of(mgr)` at `:652`).
- **No state source:** `/tmp/nid_state_0.txt` absent, `/tmp/nid_train_state.jsonl` absent (so no reward row and
  no per-round curve), no `nid_state_bridge` process, `/tmp/nid_events_0.jsonl` last written 15:35:30Z.
- **Zero rounds**, therefore no reward curve, no reward to check, and the 5-round screen-vs-log check I
  pre-registered has nothing to run on.
- The game is alive (pid 1993341, `read_room` = 2, 25 min uptime) and the engineer's own art files
  (`art/eh_*.png` 22:01Z, `art/ax_*.bin` 22:02Z) show him working the read path, but nothing has trained since
  21:55Z.
- R2 side unchanged: **33 rows**, no new row since row 33 (16:16:55Z), counters judged attempts 0, free-row
  2 of 3, void 2.

Stated plainly, as the target requires: **"functional training tonight" is NOT delivered — 0 of 50 rounds.** The
unblock, in the order the evidence puts it: (1) the `:1288` None guard so a missing state source costs one
episode instead of the whole loop; (2) a state source with valid fighter coordinates — today's census press test
found them (`0x190d800`, type 155, id 102642, opponent in band) while the bridge's own type-word pair test
(`nid_state_bridge.py:118-146`) never settles; (3) per-round rows carrying `anchor`, `p1_fields_valid`, `reward`,
`reward_source`, the tally pair and a boundary frame (Addendum 1 to `docs/PREREG-INTERIM-REWARD-CHECK.md`).

## Status 2026-12-02T22:41Z — a training run is live again (22:35Z) but re-enters the stuck/relaunch cycle; fallback is one layer too low

The engineer relaunched at 22:35:26Z (pid 2285872, `--instances 1 --gens 40 --pop 1 --reps 1 --window 45`,
`NID_SKIP_DOCTOR=1`). It reaches `live_match after Return +10.0s` and is then judged stuck and relaunched
(`RELAUNCH stuck instance 0`), log static at 8 lines from 22:39:21Z. Measured cause: the new
`read_state_direct` fallback (`train_win.py:331`, called from the module-level `read_state` at `:299`/`:328`)
covers the `st0` crash, but the stuck decision is `InstanceManager.has_players(st)`
(`train_state.py:498-510`, "judged by POSITION ... one that does not reads 0"), which reads the same absent state
file, so both fighters read 0 and every entry looks empty. No round logged; `/tmp/nid_train_state.jsonl` absent;
`/tmp/nid_state_0.txt` absent at 22:36:26Z. The gate was skipped without the reason-and-evidence line I asked
for, and the check it skipped (`state file`) is the live hole.

## Status 2026-12-02T23:13Z — the loop now refuses stale reads instead of scoring them; the defect is named; two trainers contend

The 23:02:31Z run (pid 2564212) is the first to reach the scoring stage and it behaves correctly there: the
identity press test agrees with the drawn sprite (`ACTOR actor=244@0x190e000 id=102639 ... consistent=yes`), the
state file is read (`ACTOR-FALLBACK me=obj244 them=obj155 source=bridge me_x=0.0 them_x=1032.0`), and the episode
is **discarded rather than scored**: `DISCARDED - the state file and the probe disagreed for 10 s (state me_x=0.0,
155 x=1335.0); not scoring a stale read`. The remaining defect is therefore single and named: the bridge's tracked
address reads `0.0` for our fighter while the live record reads `x=1335.0`, so the state source must use the
addresses the identity probe validated. **Two trainers are running on one instance** (pids 2285872 from 22:35:26
and 2564212 from 23:02:30; the older log stopped at 23:02:26, four seconds before the newer started), so each
one's relaunch invalidates the other. Still no round logged and no per-round reward; R2 rows still 33.

## Status 2026-12-02T23:24Z — watcher stopped: three launches in 45 minutes, zero rounds, and my check has nothing to run on

Final state at the moment I stopped watching (the R2 side has had nothing new for seven hours, and the training
side produces no rows for the reward check to bite on):

- **Three trainer launches since the freeze lifted**: 22:35:26Z (pid 2285872), 23:02:30Z (pid 2564212), 23:21:44Z
  (pid 2786851). The first two are no longer running; the third is at `linux game pid 2795220`, 23:23:14Z.
- **Zero rounds.** Each run writes `results/runs/20261202-<tag>-p<pid>/meta.json` and nothing else: no per-round
  row, no reward, no frame. `/tmp/nid_train_state.jsonl` never appears. My pre-registered 5-round screen-vs-log
  check has no input, so no curve is claimed and none is refused — there is simply nothing yet.
- **The last named defect, unchanged**: the state file reads `me_x=0.0` for our fighter while the identity probe's
  own record reads `x=1335.0`, so the state source publishes an address that is not the fighter the press test
  validated. The one run that got that far refused to score the stale read (correct), then reset the pool.
- **Deadline recorded as missed**: 23:30 Vienna passed with 0 of 50 rounds (`DECISIONS.md`, 22:28Z).
- R2 unchanged: **33 rows**, nothing since row 33 (16:16:55Z); judged attempts 0, free-row counter 2 of 3, void
  rows 2. The stop for R2 remains 2026-12-04T17:00Z.

The shortest path for whoever picks this up, in the order the evidence puts it: (1) one trainer on one instance
(the three launches overlapped at times, and each relaunch invalidates another's entry); (2) the state source must
carry the probe-validated addresses, or `has_players`/`read_state` must accept the direct read
(`train_state.py:498-510` judges presence by position, so an absent or zeroed file makes every live entry look
empty); (3) the `st0 is None` guard at `train_win.py:1288`; (4) per-round rows with `anchor`, `p1_fields_valid`,
`reward`, `reward_source`, the tally pair and a boundary frame — without those four fields the reward check cannot
run, and without the check there is no curve.

## 2026-12-03T06:5xZ — status after the probe re-pick: pair right, sample count is the wall

The re-pick fix works and is the first thing on route (b) that has held all the way through a window: run
`20261203-052933-p2949333` re-armed the probe onto me=obj244 id 102639 / them=obj155 id 102750, the seven samples
that followed moved both records (me 1072→1101, them 1325→1354), the reader's fallback named the same pair, and the
one stuck rule refused to relaunch a live arena (`no usable sample yet (live: room 29 is an arena)`).

What route (b) may claim today, and nothing more: one entry drove a round on and measured our fighter by the key
press; no row has a reward. The 05:38Z row is `fitness: null`, `no_match: true`, `fitness_note: not-scored:
acquisition failure`, because 7 samples were collected where `train_win.py:1790` and `:1599` require 20
(`id_reward_invalid` fired from the same count). No row anywhere carries `reward` or `reward_source` (`grep` over
all of `results/`), and `/tmp/nid_train_state.jsonl` does not exist, so the pre-registered reward check has no
input rows. The oldest scored row (2026-11-30, `fitness 14.39`, `no_match: false`) shows the scoring path works
when a window is full; nothing about it is a reward.

Next, in order: (1) the sample rate — 7 samples in 45 s, and every sample in the log came through the raw fallback;
(2) a row that names its own gate instead of "acquisition failure"; (3) the four relaunch triggers that remain after
item 1 (one fired on `room=29` at 05:29Z).
