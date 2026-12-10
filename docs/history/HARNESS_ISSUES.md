# Pre-league harness issues archive (2026-11-26 through 2026-12-07)

> Moved verbatim from `docs/HARNESS_ISSUES.md` (`1932d0f`, 294 lines, 20 headings = 0 `#` + 20 `##` + 0 `###`, body sha256 `95077776ed35b329c9fe28b35c90eb7beccb41ad7259ffd2bca9c70b7ee0fde7`) on 2026-12-10. Pre-league Route (b) `train_win.py` / `PLAN02–13` / `entry_health` / `hold_liveness_gate` notes, all shed under `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---


## 135. PLAN02 room reader + trial 3 (pau86, 2026-11-26)
- Ported `tools/nidmem_room.py` (exe_base+ROOM_OFF) + `tools/plan02_room_watch.py` on pippi (`nf-p/venv`).
- Live trial 3: `room_change` 29→20 logged to `pau86/state/rounds.jsonl` (`source: plan02_memory`, `t: 47.0`).
- Mac mirror: third `room_change` row appended; plan02 summary `n=3`. **Still REFUSE** `plan.py done 02` (not literal `game.rounds()` API).

## 125. PLAN02 room_change evidence (2026-11-26)
- `_claim_plan02_room.sh` OK: same_kind_twice room_change 29→20 (trials 1+2) in `plan02_room_change.jsonl` / `rounds_plan02.jsonl`.
- Critic: still refuse closing 02 on B5 frame rows alone; this is the room/teleport accept path. Confirm before `plan.py done 02`.

## 133. PLAN02 claim wiring hardened (2026-11-26)
- Local + farm `_claim_plan02_room.sh` OK; hard `_falsify_plan02_room.sh` (assert holds → rc=1). Soft `test ! -f` retired for new Mac/farm claim rows.
- Farm `rounds.jsonl` now includes plan02 `room_change` 29→20 ×2 (was B5-only tail).
- Still REFUSE `plan.py done 02` on B5/interim_B5 alone; room path is the MET accept evidence.

## 134. PLAN03 formula fitness delta on room_change (2026-11-26)
- Live pau86: room 29→20 via `nidmem.ROOM_OFF`; train_win coeffs 60/−30 → fitness 0.0→−30.0. Evidence `plan03_train_win_fit.jsonl`; claim+hard falsifier.
- Interim only at the time: formula-level, not a source hook.

## 135. PLAN03 train_win.py room_change hook (2026-11-26)
- `train_win.py`: `room_change_round` / `fitness_rounds` / `read_room_now`; play() pays rounds ONLY on room_change; GOAL_X path no longer increments rounds.
- Live pau86 via `train_win.room_change_round`: 29→20 → lost → fitness 0→−30. `source=train_win_room_change_hook`.
- Claims: Mac sha eed1604f (`bash state/_claim_plan03_train_win_fit.sh`), farm sha 480b42b3; hard falsifier rc=1 when holds.
- Accept text MET → plan.json 03 done. Still REFUSE plan.py done **02** on B5/interim_B5 alone.
- Avoid `ensure_match` on pau86 (restarts/kills farm); use `enter_match_v2` from READY.

## 136. PLAN04 three gens one trainer (2026-11-26)
- `train_win.py --gens 3 --pop 2 --instances 1` (RESTART3 setsid): `== gen 0/1/2 best` in `results/runs/plan04_gens.log`.
- Claim sha 90f649a8 (`bash state/_claim_plan04_gens.sh`); hard falsifier rc=1. plan.json 04 done.
- Also restored `tools/doctor.py`; `InstanceManager.screen_kind`; nice19 only if `NID_NICE=1`. Live ROOM_CHANGE pays observed in episodes.
- Still REFUSE plan.py done **02** on B5 alone. Note: `_drivable_now` missing on current InstanceManager (entry gate WARN only).

## 137. plan04 log wipe + plan05 sigma

- `results/runs/plan04_gens.log` was truncated to 0 after claim sha 90f649a8; restored from transcript + `plan04_gens.RESTART3.bak`; claim hardened to auto-restore.
- `train_state.py` had been truncated to 909 lines (missing `_drivable_now`); restored from `legacy/macos_era/train_state.py` with `NID_NICE==\"1\"`.
- plan05: `summarize.py` on `pau_train53.log` shows 2.7 sigma (g0i2 vs g0i0); claim sha 8e6d53d5. `summarize.py` copied to repo root.

## 138. plan06 verified win + bind-before-gate

- `_drivable_now` called `prove_control` before `bind_by_response`, so entry looped on READY (`gate requires a bound instance`). Bind now runs first.
- plan06: ROOM_CHANGE 46→47 won + dual span me=370/them=457 (two signals); claim sha 6acff7b8. Evidence: `results/runs/plan06_win_evidence.txt`.

## 139. plan07 evaluate room_change

- `evaluate.py` now pays rounds via `train_win.room_change_round` (not GOAL_X).
- Ran 12 verified rounds: W1 L11 win_rate=0.083; durable `results/runs/plan07_eval.json`.

## 140. plan08 WSP + bind-before-gate reapplied

- Best weights were scripted always-A (seed1). Hand-edit: right + reach→attack. H2H: base 0/6 vs edit 1/3 (wr 0.33). `results/runs/plan08_wsp.json`.
- `_drivable_now` bind-before-gate fix was overwritten; reapplied.

## 141. plan08/11/12

- plan08: best weights = always-A seed; hand-edit right+reach-attack wins H2H (0/6 vs 1/3).
- plan11: obs_vector rooms 26/27/28 bounds OK; claim d7cb86c1.
- plan12: pusher(D) vs idle(nopress) advance 3.8σ over 10 reps; claim 5a0f25a4.

## 142. plan13 N=2

- `NID_MULTI=1` skips launch pkill so sibling instances survive.
- Measured: 2 pids, fresh sps 17.27+17.32=34.59 aggregate. `results/runs/plan13_scale.json`.

## 143. Three-read gates, an actor pick that is unstable inside a live round, and a test file red for hours (pippi, 2026-12-05T06:4xZ)

- **`stuck()` read the room twice** (`entry_health.py`): room from `snapshot("stuck")`, xy from a separate `read_xy`
  a moment later, and the log printed a room from a third read. `ensure_entry` now takes ONE room from its
  `ee_before` snapshot and passes it in (`stuck(iid, room=..., xy=...)`), so the verdict line and the floor line
  cannot disagree. This is the pair that read `stuck verdict live (room 29 is an arena)` / `floor is empty
  (room=30 ...)` in run `20261205-051642` and looked like a contradiction.
- **`records_now()` returned a cap, not a count**: `1 + (1 if them else 0)`, never more than 2, printed next to
  the full id list, so `census records=2 ids=[... 5 ids ...]` read as two reads disagreeing (critic 06:5xZ). It
  returns `len(diag["ids"])` now.
- **`tools/entry_health_test.py` was RED 3/12 on HEAD** before this change, proven by running it against
  `git show HEAD:code_pau/tools/entry_health.py`: its `relaunch` stub returned `append`'s None, which `ensure_entry`
  reads as "no game pid -> instance failed" and returns False (`7d0591c`), so the expected retry never happened.
  14/14 with the stub returning True and the falsy case given its own test.
- **The row-closing gate is applied to a record that is not the round's fighter.** `play()`'s liveness floor
  (`train_win.py:2298-2311`, `id_me_span >= 150.0`) closed `g0i0r0/g0i0r3/g0i1r3` (id_span 15/123/142) and
  `g1i0r3` (52) on records `102639`/`102642`, while the same seconds' census held a SECOND record of our type on
  the floor and moving (`:91 [(102750,155,1222,192),(102949,244,988,192),(102639,244,1262,192)]`, `:124` same two,
  `:268 [(102880,244,981,192),(102639,244,1151,192)]`) - the one `acquire: ROUND LIVE` names as us (`102949`
  x 934->1164 = 230 px, `102880` x 927->1123 = 196 px). Row `g0i0r0`'s own samples read x=1262.0 for all 2150
  samples, the static record. `g1i1r2` was labelled `invalid:actor-attribution` with probe `102752`, and the run's
  log tail shows the roles flipped on a later episode (`g2i0r2: probe watch role order: me obj155 id 102760,
  them id 102639` - a 155 record watched as "me"). The identity pick is unstable inside a live round, one layer
  under the entry defect fixed in `87274fb`; the policy is separately attack-heavy (act_pct F_attack 94-98 %), so
  even the right object would move little under this decision.

## 144. The 150 px bar faced six rows: two were our own fighter short by 8-49 px, three watched a 155 record as "me" (pippi, 2026-12-05T07:3xZ)

Orchestrator 07:12Z: "compare `me_x` range and opponent `x` range on the same row" before touching the bar or writing
more entry code. Done, per row, run `20261205-051642-p2303084` (6 rows):

| row | probe_me_id | that id's type (log `probe watch role order`) | id_me_span (the gate) | own samples `me_span_range` | opp_span |
|---|---|---|---|---|---|
| g0i0r0 | 102639 | **244 = us** | 15 | [1262, 1262] = 0 | 269 |
| g0i0r3 | 102639 | **244 = us** | 123 | [1059, 1160] = 101 | 6 (inert_opponent True) |
| g0i1r3 | 102639 | **244 = us** | 142 | [1214, 1293] = 79 | 28 |
| g1i1r2 | 102752 | **155 = them** | 146 | [1257, 1262] = 5 | 86 |
| g1i0r3 | 102642 | **155 = them** | 52 | [1112, 1112] = 0 | 121 |
| g2i0r3 | 102642 | **155 = them** | 63 | [1112, 1112] = 0 | 44 |

So the dichotomy splits by row, and neither half is a 4 px story:
- **Rows 2-3 (`g0i0r3`, `g0i1r3`) measure OUR 244 record** (`probe watch role order: me obj244 id 102639, them id
  102642`), and it moved 101/79 px by the window's own samples and 123/142 px by the probe watch, while the opponent
  moved 6/28 px. The binding is right there: the policy produced 79-142 px in 45 s and the bar is 150. The two
  readings of OUR travel disagree by 22 and 63 px in those rows, and the gate passes the larger, the probe's.
- **Rows 4-6 and every episode from generation 2 on watch a 155 record as "me"** (`g2i0r2/g2i1r0/g2i1r1/g2i1r2/
  g2i0r3/g2i1r3/g3i0r0: probe watch role order: me obj155 id 102760/102642/102766, them id 102639`). Their
  146/52/63 px are the OPPONENT's movement, and `g1i1r2` is labelled `invalid:actor-attribution` for exactly that.
  The flip is stable across 7 consecutive episodes, so `_MEASURED_ACTOR`/`_MEASURED_TYPE` were set to a 155 record
  once and `_pick_pair`'s "measured id wins" keeps it (cada8b5) even when a later press test measures nothing.
- **Row 1 (`g0i0r0`) measures our 244 and it did not move at all** (0-15 px) while the opponent moved 269 px.
- `live` is not a row field: the computed value is written as top-level `id_live` (False on all six) and inside
  `id_change["live"]`. A `.get("live")` on the row is None because no such key is written, not because the field is
  empty. Computed at `train_win.py:2298-2311` from `_rng = max(_mine) - min(_mine)` of the probe's `me_x` watch.
- Read-only `tools/census_ghost_probe.py` (4 looks, 2.5 s apart, memory reads only, no key presses) during the current
  cycle: exactly TWO records, `155@0x1907800 id 102766 at y=160 x 1344->1329` (a platform, moves) and
  `244@0x190e000 id 102639 at y=192 x=1040` (the floor, **0.0 px over 10 s**). One record per type, so the flip is
  not "two records of our type": it is the pick choosing the 155 over the 244 that is on the floor.

## 145. The per-episode identity was already in the row (`hold2_key`), and the census shows our fighter's TYPE WORD changes between episodes (pippi, 2026-12-05T07:5xZ)

- **`hold2_key` is the per-episode identity, already measured, once per process.** It names the record that answered
  a 2.00 s movement hold, and for the run's first episode it is the same record as the row's `probe_me_id`:
  `g0i0r0 hold2_px=230.0 hold2_key=244@0x190e000`, `probe_me_id=102639` (102639 is the id at 0x190e000). So in that
  episode the press record and the gate's record agree, the binding is verified, and the row's travel was **0 px
  with `act_pct` F_attack 96.1** - the decision, not the binding.
- **Then the type word changes.** Read-only `tools/census_ghost_probe.py`, 7 looks over ~2 min in a later episode,
  no key presses: the only movable record is `155@0x1907800 id=102766 y=160` (x 1344 -> 1308 -> 1343, i.e. 36 px
  one way then 35 px back, the shape of a policy alternating A/D) and `244@0x190e000 id=102639 y=192` is **0.0 px for
  the whole probe**; two looks read 0 records (a transition). So our fighter is the **155** record by then, on a
  platform, and the 244 record is standing still - while the run's first episode had the 244 answering our movement
  hold. Rows `g1i1r2/g1i0r3/g2i0r3` watch a 155 record; on this evidence that may be correct, and their
  `invalid:actor-attribution` label is the labeller disagreeing with the drawn sprite (`g1i1r2`: `key_d=-15`
  against `drawn_yellow=+62.4`), not proof of a wrong pick.
- **What the bar needs, in the same units.** 150 px in 45 s is 3.33 px/s. Measured movement rates: a 0.30 s press
  moves 15-18 px (~55 px/s instantaneous), a 2.00 s hold 230 px (~115 px/s), while the windows' movement share was
  2.0-5.2 % of the samples and produced 79-142 px (72-101 px/s effective inside those bursts). So the bar is reached
  by 3.0-4.6 % of the window spent moving; the observed rows sat at 2.0-5.2 %, one of them short by 8 px.
- **Row fields added** (`train_win.py`, provenance only, no behaviour): `them_span_range` and `them_n_pos`, the
  probe's watch of the other record, so the next row carries our range beside the opponent's from both readers
  without log archaeology (`id_me_span` = gate/probe, `me_span_range` + `opp_span` = window samples).

## 146. One liveness field per row, and the run produces valid rewarded rows (pippi, 2026-12-05T07:5xZ)

- **Fixed (orchestrator 07:35Z).** The row wrote the computed liveness only as `id_live` (plus a copy inside
  `id_change`), so every reader's `.get("live")` was None and the tally and the floor disagreed about every row.
  The row now writes one canonical field `live` plus `live_basis` ("probe me_x range N px vs floor 150, n_pos M"),
  keeps `id_live` as an alias for one release, and logs the value in the row log line the way `act_pct` is logged.
  Both spellings are built from the same `_live_row`, so they cannot disagree by construction.
  `rows_summary.py` reads the canonical field (`live_of`), falls back to the old keys for old rows, counts
  three-way disagreements, and counts rows carrying no field at all as `live-missing` (not `False`).
  `tools/live_field_test.py`: 16 checks, and it fails on two planted faults - the canonical line deleted from a
  copy of `train_win.py`, and a `rows_summary` copy whose `live_of()` returns None. Note: the commit message for
  this change lost the backticked field names to shell substitution; this entry is the durable record.
- **The run now produces valid rewarded rows** (`20261205-051642-p2303084`, 12 rows, 4 `valid:infra-soak` with a
  non-null fitness, and the last five episodes are 4 of 5 live):

  | tag | validity | fitness | our span | act_pct (D/A/F) | rounds_won |
  |---|---|---|---|---|---|
  | g3i1r3 | valid:infra-soak | -0.15 | 176 | 1.0/1.5/95.4 | 0 |
  | g4i0r0 | valid:infra-soak | 1.345 | 176 | 20.0/1.0/78.0 | 0 |
  | g4i0r2 | valid:infra-soak | 0.782 | 209 | 1.5/0.5/95.9 | 0 |
  | g4i1r0 | valid:infra-soak | 46.5 | 739 | 96.7/1.4/0.9 | 1 |

- **Why these rows are live and the earlier ones were not, in one line:** the decision itself changed - the
  earlier windows spent 94-98 % of the samples on `F_attack` and moved 0-142 px; `g4i0r0` and `g4i1r0` spent
  20.0 % and 96.7 % on `D_right` and moved 176 and 739 px. The 150 px floor is what the movement buys.
- **Identity was consistent in every live row:** `me_id`, `probe_me_id` and `actor_id_measured` all read 102639
  (`244@0x190e000`), the same record the `acquire: ROUND LIVE` line names, and on `g4i1r0` the probe's range
  (739) equals the window samples' range (`me_span_range [1182.0, 1921.0]`, 739) - the two readers that disagreed
  by 22 and 63 px on the earlier rows agree exactly on the row that went live.
- **What the number is:** `fitness = 60*rounds_won - 30*rounds_lost + 150*matches_won - 80*matches_lost + extra`
  (`train_win.py:10`, `fitness_rounds:324`); `g4i1r0` is 60*1 with extra -13.5. `advance`, `pushed`, `territory`
  and `closeness` are not fields of the JSONL row (the earlier `rec` dict that carried them is in-memory), so a
  row's fitness rests on the round term and `extra`, with `kills 0` on all four.

## 147. The five live rows: one real fight, one two-reads case with its own jump counters, and an inert opponent in four of five (pippi, 2026-12-05T08:0xZ)

The five `valid:infra-soak` rows of `20261205-051642`, verbatim, with the row's own transition counters:

| tag | samples | id_me_span | me_span_range | opp_span | fitness | rounds | transitions 155/244 | deaths 155/244 |
|---|---|---|---|---|---|---|---|---|
| g3i1r3 | 2074 | 176.0 | [1108,1141] | 0.0 | -0.15 | 0-0 | 0/0 | 0/0 |
| g4i0r0 | 2089 | 176.0 | [1041,1114] | 0.0 | 1.345 | 0-0 | 0/0 | 0/0 |
| g4i0r2 | 2080 | 209.0 | [1262,1330] | 0.0 | 0.782 | 0-0 | 0/0 | 0/0 |
| g4i1r0 | 2088 | 739.0 | [1182,1921] | 889.0 | 46.5 | **1-0** | 0/0 | 0/0 |
| g4i1r1 | 1046 | 1566.0 | [1262,1262] | 0.0 | -8.211 | 0-0 | **2/0** | **1/0** |

1. **`g4i1r0` is the first genuine episode of the night**: 2,088 samples, 739 px of our travel, 889 px of the
   opponent's, a round won, `fitness 46.5`, and its transition counters are 0/0 - nothing in the row is a jump.
   One row is one row; it is a result only as an existence proof.
2. **`g4i1r1` is the two-reads defect in the data, and it carries its own diagnosis**: `id_me_span` 1,566 px
   against `me_span_range` [1262,1262] = 0 px in the same row, with `p1_155_transitions` **2** and
   `p1_155_deaths` **1** - the probe's span is a death/respawn jump of our own side. The same signature appears
   in the new run's first row (`20261205-065611`, `id_me_span` 1,889 against `me_span_range` [1922,1922] = 0,
   `transitions` 2/1, `deaths` 1). So the probe's span must be reported unusable on any row whose own
   `transitions` > 0 - the relation holds on both of tonight's cases and on no clean row (all 11 other rows have
   transitions 0/0 or 1/0 with spans 15-739 px that the samples corroborate or exceed).
3. **Four of five live rows have `opp_span 0.0`**: live, moving, and the opponent inert. The label is right and
   the match is not a match; only `g4i1r0` has an opponent that moves. That wall is not entry.
4. **Credit, with the evidence that rules the other candidates out.** All five live rows were written by trainer pid
   2303084, started 05:16:42 - before every field or entry change committed today - and their rows carry no
   `live`/`live_basis` and no `them_span_range`, so the pre-fix module produced them. The `live` field fix and the
   atomic room read cannot be credited with making a single row live. Inside that one process the thing that
   changed is the action mix: the windows to `g3i0r3` spent 94-98 % of their samples on `F_attack` and travelled
   0-142 px; `g4i0r0` spent 20.0 % on `D_right` (176 px) and `g4i1r0` 96.7 % (739 px). The first non-null fitness
   in the run (`g3i1r3`, -0.15) is what the population could select on; the mix moved one generation later. That
   is the mechanism and the timing, and it is a correlation across 13 rows, not an experiment.
5. **Two factual corrections for the record.** `them_span_range` is *absent* from the 051642 rows (trainer started
   05:16, the field was deployed ~07:45) and *present* in the new run's row (`945.0`, `them_n_pos 1266`): nothing
   was missing from the write path. `20261205-065611` is the loop's own next run: trainer pid 2511287, ppid
   2302878 = the loop pid, cycle log `logs/soak_loop_20261205-065607.log`, one row already written - not a stray.

## 148. Why the next run went back to zero live rows: in `065611` a held key moves nothing, and its own dose arm says so (pippi, 2026-12-05T08:3xZ)

Orchestrator 08:35Z asked for the one thing that differs between `20261205-051642` (5 live rows, a round won)
and `20261205-065611` (3 rows, 0 live). Same argv, same cwd, same `reward_terms`, same hold mode, same
instance prefix (both `ensure_instance: copied .../template -> .../inst/0`), same wrapper and entry code:

| | `051642` (A) | `065611` (B) |
|---|---|---|
| trainer / game pid | 2303084 / 2305059 (05:16) | 2511287 / 2512672 (06:56) |
| rows / live | 13 / 5 | 3 / 0 |
| window length | 2074-2156 samples | 1263, 2148, 1305 |
| deaths (row) | 0 on all 13 | **1** on 2 of 3 (kills 1 on the same rows) |
| census records per look | 2-3 (26 looks at 2, 27 at 3) | **6-7** (22 at 6, 20 at 7) |
| first census | floor band, y=192 | **y=95/96/127/128 - the READY/menu bands** |
| accepted pair | `me=obj244 id 102639, them=obj155 id 102642` | `me=obj155 id 103346, them=obj155 id 102833` (same type twice) |
| **dose arm** | `hold=2.00s -> 230.0 px (244@0x190e000); pulse 12 -> 0.0 px; 0.30 s press -> 18.0 px` | **`hold=2.00s -> 0.0 px (None); pulse 12 -> 0.0 px; 0.30 s press -> -18.0 px`** |

**The one thing: in B a held movement key moves the fighter 0.0 px where in A the same 2.00 s hold moved it
230 px.** Everything else in the table follows from it. B's census is full of records at the READY/menu
heights, its accepted pair is two records of the same type, and a 0.30 s tap on that pair still produces an
18 px nudge - a menu answers a tap and ignores a hold. Held keys are exactly what the policy uses (96-98 %
of B's window is a decision hold), so the fighter never walked, `me_span` came from a jump between two
records (1,889 px), and all three rows are `invalid:not-live`.

So A's breakthrough was not "the policy learned to move": A's game was an arena where a held key walks at
115 px/s, and B's was a screen where it does not. B's own dose arm measured that at 06:59, one minute after
launch, and the run spent three generations anyway.

Proposal, not yet done (needs sign-off, it is a new gate): make entry refuse a "live" match whose 2.00 s
hold moves nothing, logging both the hold and the tap. One measurement, two numbers, and B would have been
stopped at 06:59 instead of running three generations of windows whose actuator is dead.

**Label question, answered:** `"validity": row_validity(...)` is written into `episodes.jsonl` at row time
(`train_win.py:2608`), so the five rows keep `valid:infra-soak` in the file permanently - a labeller rename
cannot fix them retroactively. The labeller is now `valid:live` and the run's mode is its own field
`run_mode` (`soak|scored`, critic 08:2xZ); readers counting `startswith("valid")` count both alike.

## 149. The actor test is the press-measured id, and it separates the two runs exactly (pippi, 2026-12-05T08:5xZ)

Critic FINAL (DECISIONS 08:4xZ) requires the track to pass an actor test before its path means anything, and
the test that works is `probe_me_id == actor_id_measured` (plus `consistent`). It separates the two runs with
no tuning:

| run / row | probe_me_id | press-measured id | actor test | path_px source |
|---|---|---|---|---|
| 065611 g0i0r0 | 102833 | 103346 | **fail** | 1,889 px range on a non-fighter record |
| 065611 g0i0r3 | 104158 | 104158 | pass | 69 px, not live anyway |
| 065611 g0i1r3 | 102698 | 104158 | **fail** | 1,889 px |
| 065611 g1i0r3 | 102833 | 104161 | **fail** | 1,889 px, 562 samples |
| 051642 g4i1r0 (real fight, round won) | 102639 | 102639 | pass | 739 px |

`consistent` is True on every one of those rows, because it compares `me_id` with `probe_me_id` - the probe
with itself. `tools/travel.py:actor_ok()` now does this test, returns the reason, and `_live` requires it;
`tools/travel_path_test.py` runs the test on those five real ids and fails if the mismatch check is removed
(shown: 3 checks red on a copy with the check deleted).

Also landed with it, both from the same ruling:
- **The label split.** `row_validity` returns `invalid:no-match` for a row that is live and not scorable
  (`065611` g0i0r0 and g0i1r3 said `live: True` beside `validity: invalid:not-live`, naming the wrong reason),
  and `invalid:not-live` only for a dead observation.
- **The hold-liveness verdict, logged not enforced** (`tools/hold_liveness_gate.py`): `live` / `tap-only` /
  `dead` / `unknown` from the dose arm's two numbers. On tonight's runs it reads `live` for `051642`
  (hold 230.0, tap 18.0) and `tap-only` for `065611` (hold 0.0, tap -18.0). Enforcement stays a proposal
  awaiting sign-off, because it is a new gate; the line is in every log from the next cycle on.

## 146. The action-to-key path re-sends nothing, but a hold walks 110 px/s when used alone, so the freeze is a release inside the window (pippi, 2026-12-07T09:0xZ)

Line: `train_win.py:2649 hold_decision` -> `:1229 if have != want` -> `:1305 _n_keydown` -> `nidlinux.py:639
keydown = _focus + xdotool keydown`. Nothing re-sent while the set is unchanged (pulse branch `:1235` is off;
`HOLD_MODE` default `"hold"`, `:1151`). Releases: `:1219` non-arena, `:2624` before accept, `:2654` idle
decision, `:2659` window end.

The send path is not the fault: the same function, held 2.00 s, moves the fighter 219 px (110 px/s), while 12
pulses move 5 px and one 0.30 s press moves 18 px (run `20261205-050240-p2264248` row `g0i0r0`). Five rows
today hold `d` for 95-99% of a 45 s window and travel 6-24 px. So a release, a focus loss (`_focus` cache 2 s,
`nidlinux.py:597`) or a wrong tracked record cancels the hold inside the window; `NID_HOLD_TRACE=1` on the
four release sites is the measurement that names which.
