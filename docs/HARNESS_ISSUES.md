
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
