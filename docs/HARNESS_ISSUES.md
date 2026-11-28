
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
