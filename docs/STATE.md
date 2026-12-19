# State — nid-league (updated 2026-12-19T04:19Z)

* **Goal:** Train one policy on real Nidhogg (`pippi` `:88`, `inst/0`) via the `nid-league` self-play loop (`PLAN_SELFPLAY.md`) — 50/50 P1/P2 learner slot against scripted baseline + frozen pool (`25%` anchors, PFSP floor `>= 0.05`, Double-DQN 1-step, `gamma=0.999`, `r_room +-0.15` or PBRS (`Phi(terminal)=0`), `r_kill +-0.05` on `+0xB4` `idchange`, `r_T +1.0/-1.0/-0.5`, `T_max = 90 s`, dynamic `dir_of[slot]`, `episode_id` mask, `t_remaining` obs). Old `train_win.py` loop stopped (`fb8f31d`).
* **Current stage — S3 (self-play league; S-1, S0, S1, S2 PASSED):** **S2 PASSED (`DECISIONS.md` `2026-12-16T23:23Z`, `e54dd99`):** `s2_v8` (`pippi`/Mac `~/nf-p/pau86/results/s2_v8/`, run `2026-12-16T22:02:53Z -> 23:14:43Z`, pid `3491638`, `exit.log rc=0`): **50/50** matches (`15 win, 1 loss, 34 timeout`), all 7 gates true / `PASS=true`, blind/event `50/50` (`decided_n=16`, `timeout_n=34`, `bad_details=[]`), `false_live=0` (start_live `50/50`, end_live `16/16`, steps `57582`, paused_steps `16`), forfeit control aborted (`rm_end=20`), slots `22/28`, action streams `57532` each/`identical=0`, anchors `12` (`0.24`; `scripted_anchor 8`, `s2_anchor 4`, `s2_frozen 38`), loop `14.584 Hz`/`1150.64` steps mean/`read_drops 1150`/`rebind_ms max 6931.351`; adapter `scripted_learner_v1`; artifact sha256: `exit.log` `ebe01014...`, `s2_summary.json` `060adfed...`, `s2_raw.json` `99fdd43f...`, `matches.jsonl` `fa555eb0...`; independent `--reuse` `rc=0`, `6/6 --reuse --fault` `rc=2`, `100/100` tests, `14/14` health; `probes2_v2` valid. **S3 six pre-code rulings are written (`DECISIONS.md` `2026-12-16T23:44Z`): S3 code MAY START (`league/train.py <=300 L` approved as eighth module; `ScriptedLearner` frozen baseline block `N_baseline=50` balanced 25/25 anchors + 25/25 slots in fresh `results/s3_baseline/` with `baseline.json`; gate uses last 100 anchor matches, both bootstrap CI 2.5% >0, first 500 valid matches alarm-free, `kills_theirs==0` fails explicitly, Alarm #3 wired to baseline, atomic versioned resume, `train_skip_rate<=0.20`). No live S3 gradient step / 1,000-match run until S3 code audited and `baseline.json` graded; S2 v8's 12 anchor rows remain historical only (`win_rate 0.3333`, `kill_ratio 0.8537`).** S2 history: S1 verified S1 verified (`DECISIONS.md` `2026-12-11T20:28Z`, `pippi:~/nf-p/pau86/results/s1_reset/`): **`50/50`** resets (`10/10` each across `match_stats [20]`, `castle_center [29]`, `off_center [30]`, `pause_menu [29, box]`, `lobby [4]`), **`median = 9.322 s <= 10 s`**, **`p90 = 13.860 s <= 20 s`**, `0` manual interventions, `50/50` exact untouched `{897.0, 1023.0}` spawns, `5/5` live faults + `2`-consecutive `ResetFailStop` + `7/7` `--reuse --fault` `rc=2`, `52/52` unit tests OK (`pippi` & Mac). **Pre-S2 code audit is complete (`2c12eda`/`11ff957` -> `fa50f95`/`3cc27e3` -> `1f47ef9`/`8207018` -> `8cf7a36`/`a34439c` -> `08e6309`/`27ab318` -> `cf45815`/`d2f0f70` -> `7afe353`/`9ab7a6c` -> `bbff2a9`/`3e81f64`; `DECISIONS.md` `2026-12-15T18:44Z`): `89/89` unit tests OK (incl. title/attract reset recovery, failure artifacts, vectorized rebind fallback, scripted learner, arrow >=400 + old/new probe counts; `s2_measure_probe_test` 5, `s2_measure_test` 17), `14/14` claim-health test OK, `s2_summary.json` carries action_streams/anchor counts/explicit gates/live_checks_ok, `false_live` detector fixed and firing-tested, dead fsm helpers removed and `which_room` wired (`fsm 284` L), league testkit cleanup (`testkit.py` 18 L) and stale-docs sweep accepted, all deferred notes closed. **S2 live run 2026-12-15T19:58:04Z-21:22:07Z FAILED (`rc=1`, `s2_raw.json` sha256 `e6208bed...`): `50/50` valid matches all `timeout` (`decided_n=0`), `false_live=37` (matches 2/34/40/41/42 paused=true at rm29; `paused_steps=71`), `blind_event_agreement_50_of_50=false` (needs `decided_n>=1`), `control_forfeit_ok=true`, slot/action/anchor/50-match gates true. Corrected probe `probes2` pre-S2 check 2 also FAILS (`rm27 false_flips=2`, `rm31 false_flips=3`, `rm28` loser-side jumps `0`; repin check 1 passes `n=1`, `7.39 ms`). DECISIONS `2026-12-15T21:30Z` (FAIL verdict) and `2026-12-15T21:50Z` (fix rulings: pause_menu_open bug fix approved; scripted learner = registered S2 harness amendment with conditions + loop-rate/rebind fix required; probe per-side jump timer approved; live arrow >=150->>=400/shape = post-hoc criterion change allowed only as registered measurement correction with old+new reporting; rerun only after accepted fixes audited, fresh `s2_v2` output, all reports listed there). Fixes `675ecb2` (`pause_menu_open`, debug PNG, failure summary, probe independent jump timers; 73/73 tests) audited/accepted `2026-12-15T22:09Z`; scripted learner, rebind throttle, arrow >=400/shape with old+new counts audited/accepted `2026-12-15T22:30Z` (80/80 tests); S2 rerun stopped at 12/50 matches (`s2_v2`, pid `1610868`): paused debug frames m01/m06 prove `pause_menu_open` still false-positives (`false_live>=1` guaranteed); fresh `probes2` passes check 2 under amended >=400 criterion (old `>=150` rm31 false_flips=2 reported, new 0, both-side jumps all rooms, owner mismatch 0, repin 7.14ms); partial run also shows `rebind_ms` 6.6–34.7 s/match and 3.4–10 Hz stalls despite cache; scripted learner works (3 wins/12, rooms 32/26). Pause false-positive fix `e0041ee` audited/accepted `2026-12-15T23:31Z` (dialog geometry rejects real m01/m06; 80/80 tests); loop/rebind fix `a80bd81` audited/accepted `2026-12-16T01:32Z` (local ±2MB scan + cached fallback; 82/82 tests); room pid-cache fix `9a5d9bf` + rollover `0ba9bc9` audited/accepted `2026-12-16T02:06Z` (84/84 tests; `which_room 122.7->14.0 ms`); fresh `s2_v3` ran 17/50 (5 win,1 loss,11 timeout; mean 14.43 Hz; 0 paused PNGs) then crashed on match-18 reset `ResetError fighter_presence_not_1_1` (rc=1, no summary; fallback census spikes ep14/16/17 up to 13.6s). `5a83ee7`/`828ee0d` audited `2026-12-16T05:45Z`: failure raw+summary wrapper accepted; vectorized `find_type_anywhere` replaces census fallback (no census on rebind path; 86/86 tests); match-18 diagnosed as title/attract screen with room=29 and 0 census records; reset-FSM title/attract recovery proposal APPROVED with conditions (grace ~2s + frame evidence, evidence-certified menu path only, no D/A outside arena, preserve Escape-once/fail-stop, bounded retries, tests + S1 regression). reset title/attract recovery `6c91fba` audited/accepted `2026-12-16T10:09Z` (89/89 tests; detector actual-title positive, arena/wipe/pause negatives; bounded Return via send_checked; debug PNG); `s2_v4` may start after pippi S1 50-reset regression + 7/7 faults pass (must show live TITLE_RECOVER success); probes2_v2 valid; preserve prior dirs; early-check first 3 matches; no S3 advance until graded PASS. **2026-12-16 retry series (`6c8c0d6`..`70085a1` address critic reset review; S1 regress29 PASS `50/50`, median 9.109 s, p90 14.906 s, 5/5 faults+failstop, rc=0; s2_v4 aborted 30/50 at room-4 park `ResetError timeout`, partial summary written, false_live=0, 8 win/22 timeout; `156912e` median `fighter_screen_x` fix + `915667d` report audited/accepted 17:23Z, 98/98 tests, live lobby resets 4.2-8.9 s) -> `s2_v5` (`results/s2_v5/`, fresh, `--learner scripted`, preserve s2/s2_v2/s2_v3*/s2_v4) MAY START; probes2_v2 valid; early-check first 3; no S3 advance until PASS graded. **2026-12-16T19:03Z: `9a816a8` end-live counter fix audited as BUG FIX (old `end_live_n==match_idx` never counted after a timeout match; `_end_idx` counts one non-arena frame per match; all gates/predicates unchanged; 99/99 tests) and `caaf3e5` `s2_v5` verified: 50 matches (13 win/3 loss/34 timeout), blind 50/50 (decided 16), false_live 0, streams 56360 each, control aborted/passed, 6/7 gates true, only end_live_n/ok=0 vs decided_n=16 -> PASS=false; v5 cannot be retro-passed) -> `s2_v6` (`results/s2_v6/`, fresh, `--learner scripted`, preserve all prior dirs) MAY START; probes2_v2 valid; early-check first 3; no S3 advance until PASS graded. **2026-12-16T20:43Z: `cda7626` fighter ID cap widened 200000->1_000_000 shared by fsm.sane + identity census/find_type (`sane`/identity mismatch closed; 99/99 tests, identity_test 31/31; live IDs reached 200996/200993 after 47 matches, live reset 10.31 s with 201139/201136) audited/accepted; `c22b9b2` `s2_v6` verified 47 matches (12 win/3 loss/32 timeout, 47 blind/47 event, 0 paused PNGs, partial=true, PASS=false, `end_live 15/15`, `false_live=0`, `RESET_FAIL` room29 recs_n=0 title=true -> `TITLE_RECOVER 1`, exit rc=1 20:29:50Z; cap bug, not safety regression) -> `s2_v7` (`results/s2_v7/`, fresh, `--learner scripted`, preserve all prior dirs) MAY START; probes2_v2 valid; early-check first 3; no S3 advance until PASS graded.**  **2026-12-16T21:43Z: `1dc947e` `_confirm_yes` arena-floor false positive fixed (requires >=10 bright pixels rows120:135; saved s2_v7 paused_m20 frames rows137-144 now False; real confirm state18/14/15 still True; 100/100 tests, 14/14 health, live clean pid 3491638 pause False, census 2 IDs 102642/102639; `6911b5e` `s2_v7` verified 22 matches 6 win/16 timeout, 3 paused PNGs at match20, stopped manually 22/50 no s2_raw/s2_summary diagnostic-only) -> `s2_v8` (`results/s2_v8/`, fresh) MAY START; preserve all prior dirs; no S3 advance until PASS graded.**
* **S3-v8 `valid=49` failure audit & ruling (2026-12-19T04:19Z, `0fd5cdb`):** **Diagnosis ACCEPTED; fix `reset.py` black-wipe guard/unpause (`<= 300` L) + Protocol tests; restart `Nidhogg.exe` cleanly; preserve `s3_v8/` (`valid=49`) untouched; launch fresh `results/s3_v9/` from `0` (NO `--resume`).** `s3_v8` (`180ca87`, config `c11df765...`) exited `2026-12-19T03:01:14Z` (`rc=1`, `ResetError: ['no_progress_4s']`, `elapsed_s=4.406`, `room=30 rCastleRightA`, `escape_used=true`) at `valid_n=49` (`1W/2L/46T`, `25 scripted_anchor / 24 s2_anchor`, slots `25/24`, `kill_ratio=1.2716`, `rooms=1.3469`, `net=+0.4898`, `disc_room_sum=0.0`, `train_steps=61116`, `skips=3.53%`, `alarms=[]`, `fsm.ID_MAX=1e8` clean past `1M` at `id=1_042_335`). Cause: `Escape` paused Nidhogg on the `29 -> 30` black transition wipe (`min=0, max=0, mean=0.0`), leaving zero pixels until `no_progress_4s` tripped. Engineer implements pre-`Escape` `max <= 5` hold (no `0.8 s` fallthrough) + single bounded post-`Escape` `unpause_black=True` toggle (`>= 1.2 s`, `black_unpauses < 1`, `ResetViolation` on `max > 5` / `wrong_menu_key`) + Protocol tests (FAIL on `677221a4...`), restarts `Nidhogg.exe` cleanly (resolve PID, never `pkill`; sheds `5.53 GB` RSS / `16.26 GB` VM before 1,000 matches), registers `S3-v9` (`L1 + C2` unchanged), and awaits critic audit before launching fresh `s3_v9/`.
* **S3-v8 audit & launch sign-off (2026-12-19T01:20Z, `180ca87`/`c9061c5`):** **ACCEPTED — `S3-v8` MAY LAUNCH fresh `~/nf-p/pau86/results/s3_v8/` from 0** via `python3 -u -m league.train run --out ~/nf-p/pau86/results/s3_v8 --matches 1000 --seed 0 --git-commit 180ca87` (exit log outside `--out`; preserve `s3..s3_v7` + `s3_baseline_v2`). Verified `fsm.ID_MAX = 100_000_000` (`d8c6acf4...`, `296` L) + `reset.py:233` `and not (rm == 29 and log_seen)` (`677221a4...`, `294` L): pre-fix `f5d133e` fails both new tests (`37 tests, failures=2`); after `180ca87`, explicit suite passes `154/154` OK (Mac `14.031 s + 0.009 s`, `pippi` `29.617 s + 0.079 s`), `S2 --reuse rc=0` (`PASS=true`), all `8` `league/*.py <= 300` L, Mac == `pippi` `40` SHA-256s match, `config_hash=c11df765cf917d23deb1420a549aaa94310efeb62e2edb3c4e6c3f557a7a202e`, `initial_learner_sha256=6fb66f0133a6d73a900375a2d4148d073739f9ec8a2eae317b9b607492c34f45`, `s3_v7/` preserved untouched (`valid=42`), `s3_v8` absent, game pid `19895` clean at `room=29` (`rCastleCenter`, `fighters` `1000425/1000422`, `max=255, pause=False`).
* **S3-v7 `valid=42` failure audit & ruling (2026-12-19T00:39Z, `a46c9c3`):** **Diagnosis ACCEPTED; widen `fsm.ID_MAX=100_000_000` + guard `reset.py:233` (`<= 300` L each) + Protocol tests; preserve `s3_v7/` (`valid=42`) untouched; launch fresh `results/s3_v8/` from `0` (NO `--resume`).** `s3_v7` (`f5d133e`, config `8501750e...`) exited `2026-12-19T00:09:17Z` (`rc=1`, `ResetError: reset_round unverified: ['escape_used_but_not_paused_6s']`) at `valid_n=42` (`0W/0L/42T`, `21 scripted_anchor / 21 s2_anchor`, slots `22/20`, `kill_ratio=1.4795`, `rooms=1.4048`, `net=+0.4524`, `disc_room_sum=0.0`, `q_mean -0.0781..-0.0136`, `loss 0.003852->0.000459`, `q_t20 -0.3464..-0.9521`, `train_steps=54236`, `alarms=0`). Cause: menu reset succeeded into clean `rCastleCenter` (`room=29`, `online_log` `5814..5817`), but continuous `pid 19895` crossed `fsm.ID_MAX = 1_000_000` (`id=1000282, 1000279`), causing `census` / `read_fighters` to drop the live fighters (`4` stale `<1M` records left), while `reset.py:233` kept `nopause_since` running after `rm == 29 and log_seen` and fired `escape_used_but_not_paused_6s` (`> 6.0 s`) before `fighter_presence_not_1_1` (`4.0 s`). Engineer implements `ID_MAX = 100_000_000` + `reset.py:233` guard + planted-fault tests (updating `fsm_test.py:84` to float-as-u32 `1_061_486_592`), verifies live `reset_round` on `pid 19895` at `id=1000282/1000279`, and registers `S3-v8` (`L1 + C2` unchanged) for critic audit before launching fresh `s3_v8/`.
* **S3-v7 audit & launch sign-off (2026-12-18T22:42Z, `f5d133e`/`46cc69d`):** **ACCEPTED — `S3-v7` MAY LAUNCH fresh `~/nf-p/pau86/results/s3_v7/` from 0** via `python3 -u -m league.train run --out ~/nf-p/pau86/results/s3_v7 --matches 1000 --seed 0 --git-commit f5d133e` (exit log outside `--out`; preserve `s3..s3_v6` + `s3_baseline_v2`). Verified `reset.py` (`28d81444...`, `294` L): `_norm_dim`, box-relative `pause_highlight_y` + `<= 12`-row bar filter, and `<= 0.8 s` `fade_since` settle detect `reset_fail_s3v6_52.png` (`ym=93.5`) + `reset_fail_confirm_dim.png` (`confirm=True`), keep `q2_down4.png` (`133.5`) and `0.05x..0.50x` unpaused negatives `False`, and recover `10` pause fixtures across `0.05x..0.50x`. Pre-fix `a905902c...` fails all `3` new fade tests (`28 tests, failures=3`); after `f5d133e`, explicit suite passes `153/153` OK (Mac `12.322 s + 0.010 s`, `pippi` `26.169 s + 0.061 s`), `S2 --reuse rc=0` (`PASS=true`), all `8` `league/*.py <= 300` L, Mac == `pippi` `23` SHA-256s match, `config_hash=8501750e64fb59243e3d6c2306198746aace15c6cfd60c8bdb8647df393a2fe1`, `initial_learner_sha256=6fb66f0133a6d73a900375a2d4148d073739f9ec8a2eae317b9b607492c34f45`, `s3_v6/` preserved untouched (`valid=51`), `s3_v7` absent, game pid `19895` clean at `room=29` (`rCastleCenter`, `max=255, pause=False`).
* **S3-v6 `valid=51` failure audit & ruling (2026-12-18T22:00Z, `98a99df`):** **Diagnosis ACCEPTED; fix `reset.py` + Protocol fade tests; preserve `s3_v6/` (`valid=51`) untouched; launch fresh `results/s3_v7/` from `0` (NO `--resume`).** `s3_v6` (`98f229a`, config `175430f1...`) exited `21:19:43Z` (`rc=1`, `ResetError: reset_round unverified: ['no_progress_4s']`) at `valid_n=51` (`0` aborted, `0` eval, `alarms=0`, `freeze_promotion=false`, `train_steps=62907`, `train_skip_rate=4.35%`): `0W/4L/47T`, `50/50` anchors (`26/25`), `kill_ratio=1.3604`, `rooms=1.6863`, `disc_room_sum=0.0`, `q_mean` flat (`-0.0297..-0.0138`), `loss 0.00428->0.000438`, `q_t20` timeout `-0.7026` (`-1.0698` last 15). Cause: `m51` ended `21:19:39Z` at `me_pos=0.998`, entered `rCastleLeftA` (`room 28`), and `reset_round` pressed `Escape` during the black fade-in (`max=41`, box `<=31`), causing `menu_box=None` and `pause_highlight_y=134.5` (semi-transparent floor `[15.4, 17.0]` out-voted dimmed `CHANGE COLOR` `[6.2, 6.0] < 9`). Engineer fixes `reset.py` (`<=300` L, keeping `q2_down4` `133.5` and `0.15x` unpaused negatives `False`) + real/synthetic fade tests + recovers pid `19895` + registers `S3-v7` (`L1 + C2` unchanged) for critic audit before launching fresh `s3_v7/`.
* **S3-v6 audit & launch sign-off (2026-12-18T19:43Z, `98f229a`/`18d9676`):** **ACCEPTED — `S3-v6` MAY LAUNCH fresh `~/nf-p/pau86/results/s3_v6/` from 0** via `python3 -u -m league.train run --out ~/nf-p/pau86/results/s3_v6 --matches 1000 --seed 0 --git-commit 98f229a` (exit log outside `--out`; preserve `s3..s3_v5` + `s3_baseline_v2`). Verified: `150/150` explicit tests OK (Mac `12.051 s`, `pippi` `32.583 s`), `14/14` health, `S2 --reuse rc=0` (`PASS=true`), all 8 `league/*.py <=300` L (`agent 290, fsm 296, league 236, metrics 293, reset 300, roll 299, slots 268, train 293`), all 21 `league/*.py` Mac==`pippi` SHA-256 match, `config_hash=175430f1cbf20402864784b0d4f0d3006dc950d8a0f4b09a0bd69d7331f07b99`, `initial_learner_sha256=6fb66f0133a6d73a900375a2d4148d073739f9ec8a2eae317b9b607492c34f45`, `n=15` `train_step=2.839 ms` on `133,682` `s3_v5` frames, `s3_v6` absent, game pid `19895` alive `:88`.
* **S3-v6 ruling (2026-12-18T19:16Z, Carbon autonomous ruling):** **APPROVE `L1` + `C2` for `S3-v6` implementation (`s3_v5/` preserved diagnostic FAIL).** `L1`: `n_step=15`, `gamma=0.995`, `uniform 64` (pass `gamma=self.cfg["gamma"]` into `roll.run_match` so PBRS telescopes; keep `agent.DEFAULT_GAMMA=0.999` for `S2 --reuse`), exact `episode_id`/`done` `n=15` masking. `C2`: `0.85` timeouts + log-only Alarm #3 in windows `1..2` (`valid_n<=200`, leaving `freeze_promotion=False` at match 200 when `<=0.85` before `snapshot_every=250`), strict `<=0.30` timeouts + all 4 alarms from window `3+` (`201..1000`), deterministic `50/50` anchor alternation across `1..1000`; `90 s`, `s3_baseline_v2` (`666aa9aa...`), and 1,000-match CIs unchanged. Persist `early_check_done=True` before raising; keep all 8 `league/*.py` `<=300` L. Engineer implements + tests + fills registration; launch waits on critic code/registration audit.
* **S3-v5 valid-100 verdict (2026-12-18T15:41Z):** **`s3_v5` graded FAIL (`PASS=False`, `partial=True`, diagnostic only; do NOT resume).** `pippi:~/nf-p/pau86/results/s3_v5/` (`25eb0d6`, config `1fe754ed...`, locked baseline `666aa9aa...`) exited `15:20:50Z` (`rc=1`, `TrainError: early_check_fail: ['first_500_alarm']`) at `valid_n=100` (`0` aborted, `100` anchor matches: `58 s2_anchor`, `42 scripted_anchor`, slots `43/57`): **`91 timeout / 8 win / 1 loss`**, `win_rate=0.08` (CI diff `[-0.05, 0.06]`), `kill_ratio=1.2606` (`2.37/1.88`, CI diff `[0.1259, 0.6112]`), `rooms_per_match=1.57` (`-38.2%` vs baseline `2.54`), `net_rooms=+0.69`, `train_steps=126427`, `train_skip_rate=4.46%`. Window 1 fired `timeouts` (`0.91 > 0.30`) and `kills_or_rooms_collapse` (`1.57 < 1.778`), persisted in `alarm_tracker`. Q/loss stabilized (`early_check q_mean=0.2652`, `loss 0.00416->0.00157`; `s000100.npz` on `133,682` frames `q_mean=0.5255`, `q_std=0.3221`), yet `action_spread_mean=0.0908` / `greedy_entropy=3.0397 bits` (`18/100` stuck in room 29). Locked `s3_baseline_v2` (`ScriptedLearner`, 50/50) itself times out `39/50 = 0.78`. Preserve `s3_v5/` diagnostic; diagnose low action spread / room rate and obtain explicit approval before any fresh `S3-v6` registration.
* **S3-v5 code/registration audit (2026-12-18T12:14Z):** `25eb0d6` + `8f11bdb` + `3574552` **ACCEPTED** (129/129 local+pippi, 14/14 health, all 8 module hashes Mac==pippi, config recomputed `1fe754ed...`, initial learner `0f1c2d37...`, locked baseline `666aa9aa...`; lr1e-4/sync5000 config-derived, stratified 48+8+8, R_TIMEOUT=-1.0, Q/grad/entropy diagnostics, valid100 early check; tracker persistence included; no warmup/threshold change; v4 stopped/preserved 649 rows, no `s3_v5` dir, game alive :88). **S3-v5 MAY START fresh `results/s3_v5/` from 0** with `--git-commit 25eb0d6`; preserve prior dirs; early-check first 3; early-check stop is diagnostic FAIL (no same-dir resume bypass); monitor valid100/alarms, report artifacts/hashes for S3 grade.
* **s3_v5 registration verdict (2026-12-18T11:33Z):** `e8a4df7` tracker fix **accepted** (124/124 tests, 14/14 health; sync after v4 stops); v4 rebaseline **verified** 50/50 (9W/5L/36T, win .18, kr .9224, 25/25 anchors/slots, segments[1] complete, rebaseline_pending=false, locked baseline `666aa9aa...`); v4 still running diagnostic valid635 and must stop before fresh launch. Diagnosis accepted (Q divergence/flat values; simulation). `2a09f5f` s3_v5 plan **approved as implementation basis** with pre-registered changes lr1e-4, target_sync5000, stratified 48+8+8 sampling, R_TIMEOUT=-1.0, Q diagnostics/early check; **warmup 10-match and timeout threshold 0.83 NOT approved/dropped**; alarms/gates/baseline unchanged. **s3_v5 may NOT start yet:** implementation commits/tests/sync/audit + filled commit/config hash + v4 stopped required; fresh `s3_v5/` from 0 then.
* **Fresh S3 ruling (2026-12-18T10:15Z):** v4 remains diagnostic/FAIL; fresh attempt needs (1) tracker persistence fix + resume test audited, (2) v4 rebaseline segment finished/verified (33/50 at 10:13Z, process alive), (3) v4 96% timeout/1% win diagnosis recorded with evidence; alarm thresholds/consequences/first-500 gate/locked baseline are contract, not bugs (no threshold/base tuning). Required fresh-registration wording is in `DECISIONS.md` `2026-12-18T10:15Z`: fresh dir from 0, new config/code hashes, locked baseline `666aa9aa...`, locked env/league params unless explicit pre-registered+approved change, all gates/alarms unchanged, preconditions/tests/hashes/early-check, verdict rule. Engineer records diagnosis + completed registration; critic audits tracker fix and registration before launch.
* **S3 v4 addendum (2026-12-18T09:58Z):** timeout inspection received in `8572f97` and verified against `matches.jsonl` (600: 586 timeout/8 loss/6 win; per100 96/97/99/97/99/98; last100 98 timeout; durations ~90s; timeout kills 4.15/2.41, rooms 1.36, net +0.53; mean_loss .00208 -> .32648; no threshold/reward change) — timeouts consequence satisfied. Still owed: finish live 50-valid rebaseline segment -> verify local baseline.json segments[1] complete preserving locked baseline `666aa9aa...`, `rebaseline_pending=false`, commit, gm601 resumes; no second process. `alarm_tracker` stale-empty persistence bug and `s3_v4` first-500 alarm S3 FAIL remain.
* **S3 live status (2026-12-18T09:54Z):** `s3_v4` **ran to 600 valid and is still alive** (pid `562976/562979`) in the pool-collapse rebaseline segment (**20/50** eval rows at 09:53Z; `run.log` silent until segment completion; do not start a second process). `alarms.jsonl` has timeouts fire w1 valid100 (rate .96, freeze promotion) and pool_collapse fire w6 valid600 (s2_anchor .61, anchor_share .50 + rebaseline); state flags/`pool_s000600` match; no clears; no candidate promotion. **Owed:** finish 50-valid anchor-only segment -> local `baseline.json` segments + `rebaseline_pending=false`, preserve locked baseline; timeout vs loss/T_max inspection, no tuning. **Findings:** `runner_state.alarm_tracker` is stale empty (not written from tracker; resume would lose fires/active/clears; fix + test needed); first-500 timeout alarm at valid_n=100 permanently fails `alarms_first_500_zero` -> **`s3_v4` already FAILS S3 (diagnostic only)**; new attempt needs fresh registration/run. Old `s3_v3/` (101), `s3_v2/` (80), `s3/` (55) preserved.
* **S3 live status (2026-12-17T17:11Z):** `s3_v3` crashed at 101 (`ResetError spawn_x_out_of_band:[50,1023]` / `fighters_not_settled_y:(192,128)`) because near cache returned momentarily-alive stale end-room type244; `7ee71bc` accepted (near-cache pair accepted only if alive+rec and spawn geometry `x` within `SPAWN_LEFT/RIGHT ± TOL`, `y>=186`, else census; `123/123` tests, `14/14` health, `reset.py a905902c...`). `s3_v3/` preserved partial 101, old `s3/` 55, `s3_v2/` 80. Fresh `s3_v4/` launched from 0 at `2026-12-17T16:53:23Z` pid `562976/562979`, config `1874abad...`, reset `a905902c...`, locked baseline `666aa9aa...`, git `7ee71bc`; at 17:10Z `commit_seq=10`, `valid=10`, `train_steps=11446`, `replay=13500`, training active, no failure — **sound, do NOT stop**; monitor at 100/250 and report completion artifacts for S3 grade.
* **S3 live status (2026-12-17T13:31Z):** `s3_v2` crashed at 80 valid (`partial=true`, `PASS=false`, `ResetError no_progress_4s`) because `menu_box` missed the pause menu in dark room26; `937fa83` accepted (`menu_box` first candidate only if `_menu_geo`, dark-interior fallback; fixture `pause_castle_left_end.png`, **123/123** local tests, `14/14` health, pippi `reset_test 25/25`, `reset.py f058382d...`). `s3_v2/` preserved partial (80 rows, state 80 intact); same-dir resume correctly blocked by config/code hash change. **Ruling: (a) fresh `s3_v3` from 0** with fixed code (`git_commit 937fa83`) and locked baseline `666aa9aa...`; no seq-80 warm-start migration (would violate immutable config/code/no-mixing and confound gate); preserve `s3_v2/` as diagnostic. **`s3_v3` may start now**; early-check first 3, report at 100/250 and completion artifacts for S3 grade.
* **S3 live status (2026-12-17T10:30Z):** old `results/s3/` preserved partial (`valid=55`, `PASS=false`, `fighter_presence_not_1_1` at reset: near-cache stale type244 record while live pair >2MB apart); `2e7d858` accepted (near-path result accepted only if both slots alive, else census fallback; `122/122` tests, `14/14` health, `reset.py e1714a24...`). Fresh `results/s3_v2/` started `2026-12-17T10:12:53Z` pid `787123/787126` (`config_hash fd1dfd88...`, locked baseline `666aa9aa...`, `git_commit 2e7d858`); at 10:30Z `commit_seq=10`, `valid_n=10`, `train_steps=11618`, `replay_size=13310`, training active, no reset failure/traceback — **sound, do not stop**; monitor at 100/250 and report artifacts for S3 grading. Old failed-launch dirs/baseline dirs preserved.
* **S3 driver audit (2026-12-17T08:11Z):** `e0a701a` **ACCEPTED** (re-audit; fixes verified: `ReplayProxy.sample`, exact cap-full replay tail resume, absolute 15 Hz deadline incl train time, default locked baseline SHA, stronger run_integrity + preserved partial summary; `122/122` tests, `14/14` health, S2 `--reuse rc=0`, all 8 modules <=300 L, Mac/pippi hashes match `train 394299fb...`, pippi no `results/s3` yet). **S3 1,000-match run MAY START** fresh `~/nf-p/pau86/results/s3/` with `league/train.py run --matches 1000 --seed 0 --git-commit <e0a701a>` default locked baseline `666aa9aa...`; preserve baseline dirs; early-check first 3 matches, report full artifacts; critic grades S3 gate. Prior `e43eff5` audit blockers (02:24Z) superseded by `e0a701a`.
* **S3 driver audit (2026-12-17T02:24Z):** `e43eff5` (train.py 286 L, 117/117 tests) **blocked**: (1) real `DoubleDQN.train_step` crashes on `ReplayProxy` missing `sample` (reproduced through `_match_once` with real learner), (2) resume breaks when 300k replay ring is full because whole-match rebuild yields <300k frames (`IntegrityError`), (3) tick deadline relative and tick overrun excludes train time, (4) locked baseline SHA not enforced by default; plus `run_integrity`/partial-summarize gaps. S3 1,000-match run NOT cleared; fix/tests/re-audit required.
* **S3 baseline status (2026-12-17T01:43Z):** **ACCEPTED** `s3_baseline_v2` (`pippi`/Mac, pid `3756257/3756260`, `2026-12-17T00:23:52Z -> 01:38:55Z`, `exit_rc=0`): 50/50 valid (`4 win/7 loss/39 timeout`, 0 aborts), 25/25 `scripted_anchor`/`s2_anchor`, 25/25 slots 1/2; `win_rate=0.08`, `kill_ratio=0.9202453987730062` (150/163), kills/match 3.0, theirs 3.26, rooms/match 2.54, net -0.02, median 90.0235 s; policy `scripted_learner_v1 411f1d...`; anchors `slots.py 737ebc9a...`, `s2_anchor.npz 2b75778c...`; artifacts `baseline.json 666aa9aa...`, `eval_matches.jsonl 622cffc8...`, `run_config.json 29604c6a...`, `exit.log abfc7c3a...`; locked baseline for gate/Alarm #3. Earlier `s3_baseline/` partial (6 rows) preserved. **S3 1,000-match run NOT cleared yet: `league/train.py` not implemented/audited**; next engineer implements `league/train.py <=300 L` + required tests per `DECISIONS.md` 2026-12-16T23:44Z, critic audits, then fresh `results/s3/` run may start.
* **What ends it:** S2 passed (`2026-12-16T23:23Z`, `s2_v8`) and cleared S3; S3 starts after the six pre-code rulings and anchor-only baseline block (`N_baseline >= 50`). Project ends when S3 (win rate & kill ratio beat S2 anchor baseline with 95% bootstrap CI > 0 within 1,000 matches, no alarm in first 500) and S4 (`4 instances x 50 matches`, flat RSS, restart `4/4`) pass.

## Nidhogg cleanup list (Ruggero 2026-12-03T02:30Vienna: "Cleanup and refactoring" — one item per round, smallest first)

Written by nid-critic 2026-12-03T01:2xZ from a measured inventory of the tracked tree: **882 files** (245 `.py`,
162 `.json`, 149 `.md`, 108 `.png`, 91 `.sh`, 53 `.jsonl`, 19 `.log`, 13 `.diff`). Sizes below are line counts
read from the tree, not estimates. **One item per round. Never a file a live run uses** — check `pgrep -af
train_win.py` before landing anything that touches `code_pau/train_win.py`, `code_pau/train_state.py`,
`code_pau/nidstate.py`, `code_pau/nidlinux.py`, `code_pau/tools/{entry_health,doctor,rig_gate}.py`.

| # | item | measured size | how we know it is done |
|---|---|---|---|
| **1** | **One stuck rule.** Three places decide relaunch today and they disagree: `train_win.py:919` (inline 60 s timer on `read_state_direct`), `tools/entry_health.py:96 stuck_sig` (room 26..32 override + screen proxies), `train_state.py:498 has_players` (presence by position). Ruling + patch: `DECISIONS.md` 2026-12-03T01:2xZ and the `## Critic plan` in `state/mail/engineer.md` | 3 sites, 1 ruling | `grep -rn "relaunch" code_pau/*.py code_pau/tools/entry_health.py` shows exactly one automatic trigger, `entry_health.stuck`, and `train_win.py` no longer holds a threshold of its own |
| ~~**1**~~ | **LANDED 2026-12-03T03:32Z in `41f7872` (engineer), rule verified running at 05:29Z — but NOT closed.** `entry_health.stuck` is in, `train_win.py`'s inline 60 s timer is gone, and the rule correctly refused to relaunch on a live arena (`no usable sample yet (live: room 29 is an arena)`, log `train_win_20261203T052933Z.log`). The done-check still fails: **four relaunch decisions remain** — `tools/room_sequence_proof.py:79` (unconditional on attempt 1), `train_win.py:648` (calls it with `relaunch=True`), `train_win.py:1005`, and `entry_health.py:322`/`:340` (ensure_entry's own retries). One of them fired on a live arena at 05:29Z (`RELAUNCH stuck instance 0 caller=train_win.py:983 play <- :648 _acquire_episode <- room_sequence_proof.py:79 enter_bound judged=fv=True room=29`). Review: `docs/reviews/re-pick-20261203.md` §5 | 4 sites left | `grep -rn "relaunch"` over the live tree names `entry_health.stuck` as the only decision, and `room_sequence_proof.py:79` no longer relaunches without asking the rule |
| **2** | **Two identical markdown duplicates** -> keep one, move the other to `docs/history/` | `code_pau/docs/SESSION_LOG.md` = `archive/SESSION_LOG_full.md` (12,418 lines each, md5 `7d63b91b`); `docs/MEMORY.md` = `legacy/docs_macos/MEMORY.md` (285 lines, md5 `fe8e857b`) | `md5 -q` over `**/*.md` reports no duplicate pair |
| ~~**2**~~ | **DONE 2026-12-03T07:3xZ, one commit.** The audit found **7** byte-identical groups, not 2. Identity proven by md5 before touching anything, table in the commit message. Collapsed: the five `legacy/docs_macos/` copies (MEMORY, FINDINGS, EXPERIMENTS, STATE, LINUX) moved to `docs/history/legacy-docs_macos-<name>.md` as one-line pointers, and `docs/FINDINGS.md` / `docs/EXPERIMENTS.md` turned into pointers to Pau's byte-identical copies. **Duplicate groups 7 -> 2; tracked `.md` 150 -> 150 (pointers, not deletions); bytes 3,978,278 -> 3,924,162 (-54,116 B).** Left with reasons: `archive/SESSION_LOG_full.md` = `code_pau/docs/SESSION_LOG.md` (663,400 B each — `code_pau/**` and that archive file are excluded by `docs/history/ROOT_TOC_PLAN.md`:113`, and `docs/NEXT_STEPS.md:183` calls the archive copy the project's long transcript), and `state/agent_{g1,t1}_result.md` (114 B, two run records with the same output, not one document). New done-check: no byte-identical pair between two files **we own** | 7 groups | `docs/STATE.md` item 2, `DECISIONS.md` 07:4xZ, `docs/history/` exists, md5 over `**/*.md` shows only the two explained pairs |
| **3** | **Two DECISIONS files** -> one place per decision | root `DECISIONS.md` 1,616 lines; `docs/DECISIONS.md` 267 | `docs/DECISIONS.md` no longer exists; every ruling is in `DECISIONS.md` |
| ~~**3**~~ | **DONE 2026-12-03T07:5xZ, one commit.** Merged all 15 sections of `docs/DECISIONS.md` into the root log **verbatim** (12 dated ones appended in order at the bottom; the 3 undated `2026-11-30` ones placed next to the entry that references them), each block marked "Moved here verbatim from `docs/DECISIONS.md`". Root `DECISIONS.md` 1,673 -> 2,009 lines; all 15 section headers checked present after the merge; the file's own stale line saying `docs/DECISIONS.md` "exists as a one-line pointer" corrected. Nothing deleted from history: the 337 bytes-worth of sections are in git at `e435966:docs/DECISIONS.md`. | 337 lines to merge | `test -f docs/DECISIONS.md` fails and `grep -c '^## ' DECISIONS.md` >= 140 |
| **4** | **Retire the stale root-level copies of the farm modules** — divergent copies of the same modules, and a newcomer cannot tell which is live | root `train_win.py` 977 vs `code_pau/train_win.py` 1,852; `train_state.py` 899 vs 1,742; `nidstate.py` 567 vs 1,330 (md5 differ) | the root copies are gone or are one-line pointers to `code_pau/` |
| ~~**4**~~ | **BLOCKED 2026-12-03T08:0xZ — cannot be done as written, and doing it would break a recorded claim.** The root copies are not stale mirrors: they are the copies a recorded claim command reads. `state/_claim_plan03_train_win_fit.sh:6` does `Path("train_win.py").read_text()` and asserts four functions are in it; `state/claims.jsonl` records that command 4× (plus 2× on pippi). `tools/plan03_live_fit.py` imports root `train_win`, which imports root `train_state` and root `neuro`; `tools/game_rounds_forfeit.py` (the R1 forfeit helper) imports root `nidstate` and root `nidlinux`; and root `train_state.py`/`nidstate.py` were **restored after deletion** (`8aea3c6` deleted, `ea6f783`/`9de3c80` brought back), i.e. the root import tree was repaired once already. `docs/history/ROOT_TOC_PLAN.md`:113` forbids touching a recorded claim command in this cleanup. Re-scoped: the root modules can go only in the same change that re-points those ~14 importers at `code_pau/` — an engineer refactor with a test, not a record edit. Separately, ~~root `spy/nidspy.so` (16 KB tracked binary) is junk nothing loads~~ — **STALE, corrected 2026-12-06T16:1xZ (critic, measured)**: no tracked `spy/nidspy.so` exists at all, and the tracked binary is `code_pau/spy/nidspy.so` (197,880 B, md5 `f904075124c44f4614c7e06c1b095abf`, mtime 02:26:54Z) which **is** the `LD_PRELOAD` mapped into the running game (`/proc/<game>/maps`). Deleting it stops the spy. The real leftover is the divergent duplicate source: root `spy/nidspy.c` 4,627 B (md5 `80de96f9`) vs `code_pau/spy/nidspy.c` 5,037 B (md5 `1b116b1a`), from which the `.so` is built — a source decision, not a deletion. | 3 divergent modules, 14 importers | root copies gone/pointers **and** `bash state/_claim_plan03_train_win_fit.sh` still exits 0, run from `code_pau/` |
| **5** | **One-off probe scripts: fold the families, delete the rest** | `code_pau/tools/*.py` = 63 files, of which 31 are single-purpose probes: `score_*` 8, `gml_*` 3, `pair_*` 5, `round_*` 5, `p2_*` 4, `death_*` 3, `x_*` 3 | the surviving tools are the ones a run or a check calls; a `docs/TOOLS.md` one-liner per survivor; deleted ones are in git history |
| **6** | **Tracked run debris** — logs, dumps and patches that belong on the farm or in history, not in the repo | 19 `.log`, 13 `.diff` (`state/i1_*_v5*.diff` 11 of them), 53 `.jsonl`, 108 `.png` | `git ls-files '*.diff'` is empty; images and logs live under `results/` with a README pointer |
| ~~**6**~~ | **MEASURED 2026-12-05T16:1xZ — nothing deleted, and the item's own sentence was right while its description was stale.** `git ls-files '*.diff'` = **0**, verified; the `state/i1_*_v5*.diff` family does not exist as `.diff` anywhere on disk (it is 13 `state/i1_*_v5*.json`, tracked since 11-28). Tracked today: **13 `.log`, 1 `.patch`, 0 `.diff`, 60 `.png` (5 outside `results/`)**. The earlier pass `47340fb` already removed **116 files / 5.4 MB** and the pointer is `docs/history/RUN_DEBRIS_20261205.md`; **every one of the 14 surviving `.log`/`.patch` files is named by a filed record**: `results/runs/train_id_long_*/run.log` by their own `manifest.json`; `archive-2026-11-08-night/pau_train4{4,5},5{2,3}.log` by that run's `episodes.jsonl` (`"source": "pau_trainNN.log"`, 47/6/3/22 rows); `state/attest_runs.log` by `PLAN.md`, `state/plan.json`, `state/claims.jsonl`, `loop/PI_TICKLOG.md`; `results/runs/p1_impact_20261130/*.log` by `DECISIONS.md`; `r1d_warmup_20261201T040302Z/{alt_play,run2-stdout}.log` by `LIMITATIONS.md:276`; `death_field_scan_20261130/` and `gml_name_probe_20261130/` are named **kept on purpose** by `docs/history/RUN_DEBRIS_20261205.md`; `code_pau/docs/workers/overnight.patch` by `code_pau/briefs/overnight.md` + `code_pau/docs/TMP_CURRENT_STATE.md`. The five `.png` outside `results/` are named too (`docs/nn_diagram.png`, `out/progress.png`, and the three READY frames a claim rests on). One tracked log is named by nothing: `results/runs/archive-2026-11-08-night/pau_train51.log` (1,974 B) — **kept**, because the record keeps that run directory whole (`RUN_DEBRIS_20261205.md`: "a run directory stayed whole when any one member was cited") and 2 KB is not worth breaking the record's own criterion. New pointer file `results/README.md`; any deleted file comes back with `git show 47340fb^:<path>`. `state/health.json` untracked in the same commit: `tools/doctor.py` rewrites it on every run and the only delta is `ts`, so it is generated, not a record. | 14 tracked, 14 kept, 0 removed | `git ls-files '*.diff'` = 0, and `results/README.md` tables every tracked log/patch with the record that names it |
| **7** | **Split the files over ~500 lines** | `code_pau/train_win.py` 1,852; `train_state.py` 1,742; `tools/produced_win_probe.py` 1,615; `nidstate.py` 1,330; root copies 977/899; `nidlinux.py` 646; `tools/i1_fighter_identity.py` 606; `state/nidenv_cm.py` 557 | every file under ~500 lines, split by responsibility (entry / state read / reward / identity), same behaviour re-checked with the smallest same-numbers check |
| **8** | **A 10-minute newcomer path** | 149 `.md`: 33 top-level in `docs/`, 36 in `code_pau/docs/`, `NOTES.md` 5,087, `loop/PI_TICKLOG.md` 871, `state/mail/engineer.md` 5,151 | `docs/README.md` + `docs/STATE.md` alone take a newcomer from "what is this" to "run one experiment by hand"; everything superseded is under `docs/history/` with a date |
| ~~**8**~~ | **ARCHIVED 2026-12-10 (`docs/history/INDEX.md`).** Moved verbatim with pointer headers/stubs (body sha256 verified): pre-Dec-6 `DECISIONS.md`, pre-Dec-6 resolved `LIMITATIONS.md`, pre-Dec-9 `state/mail/engineer.md` (`5,151 -> 86` lines), `NOTES.md` (`5,087 -> 5` lines), and superseded pre-league `docs/*.md` (`ROUTE_B_STATUS`, `R2_VERDICT`, `PREREG-OPTION2-ADVANCE`, `HARNESS_ISSUES`, `REWARD_DESIGN`, `PREREG-ROUND-TALLY*`, `ARTEMIS`, `PLAN_SWARM`, `MEMORY`). Active references kept in `docs/`: `README.md` (refreshed 2026-12-10 for `nid-league`), `PROTOCOL.md`, `PROVEN.md`, `ROOM_NAMES.md`, `STATE.md`, `PLAN_SELFPLAY.md` (root). | 35 files in `docs/history/` (23,479 lines) | `docs/history/INDEX.md` lists every archived file with line count and sha256; active docs match `PLAN_SELFPLAY.md` |

Order is by cost, not by importance: 1-4 are an evening, 5 and 6 are an afternoon each, 7 is a week of care, 8 is
the one that keeps paying. Item 1 is the one with a measured cost attached (a whole night of zero episodes).

# Verified state, and what is not verified

> **Moved from top block 2026-12-10 (superseded by `PLAN_SELFPLAY.md` `0fb45d9` and `DECISIONS.md` `e5b0d2f`):** **Where the project stands (2026-12-08T18:29Z), before anything below.** Target 2 — five `valid:live` rows in the newest ten — stands at **4 against a bar of 5**: failed as registered. The camera-free attribution field was tested once at its pre-registered size of 60 judged rows and **was not adopted**: 52 of 60 agreed against 43.3 expected by chance, **permutation p = 0.0124** against alpha 0.01, so the registered check stays and the rows it refuses stay refused. The freeze behind the nineteen short-path rows is **now a measured rate with an instrument, not an open mechanism question**: a whole episode that holds a direction and does not move is **5 of 70 direction-held episodes today (7%)**, while inside a window a stall interrupts **14 of 44 traced windows (32%)**, each a run of 20+ frozen samples. The row now carries the **drawn-side entry and exit positions, how many samples each came from, and a third mid-window grab with its three timestamps** (`drawn_*_mid`, `drawn_t_entry/mid/exit`), so a mid-window freeze is visible in the record rather than only in a trace. **The endpoint test has no case yet** — 31 rows carry the fields at this read, 6 of them with all three grabs, and none is near frozen — and **no case yet is not a negative result**. What the nineteen rows remain is **records of what the policy chose and what the reader read, and not evidence that the policy failed to walk**. The 150 px liveness floor admits **16 of the 54 rows it admits tonight beside an opponent whose sprite never moved in frame**, so by measurement it certifies our walking rather than a fight. Three options sit with Ruggero: **leave 150 px** and let target 2 stand failed, which needs nobody's action; **treat the short rows as void and re-measure** after the freeze is fixed, which is the engineer's work and no decision of his; or **replace travel with an opponent-on-camera criterion**, which is **his authorisation plus a fresh pre-registration, not an amendment**.

> **2026-12-04T21:52Z — the row's travel is measured one-sided, and that is what the last eleven rows report as "our fighter moved 0.0 px".** `me_span_range` is `[start_me, best_me]` (`code_pau/train_win.py:2198`) and `best_me = max(...)` (`:1780`), so only rightward motion counts; the same number runs the frozen-agent gate (`:2094`). Measured in run `20261204-213056-p1185671`: the raw trace walks 1112 → 1107 → 1103 → 1098 → 1094 in 1.5 s (`logs/soak15.log:41-52`) while the row writes `me=[1112..1112]` and `id_change.p1x_first_last [1112.0, 1015.0]` (102 px travelled). Over all runs on disk, 41 of the 115 rows carrying both `id_me_span` and `me_span_range` record 0.0 px against a watch reading of 24-576 px; 14 of the 43 scored rows are at 0. The reward is opponent-weighted (`pushed` +12, `conceded` -4, both the opponent's position; `territory` clipped ±12 at `:2088`) but not policy-free: with the opponent frozen at x=939 for 60 s, the formula gives fitness 1.236 and 0.531 of it comes from our own path. The 16 control-gate firings and most `invalid:not-live` rows are this artefact, not walls. Plan: two-sided span, then a three-policy reward control (hold right / hold left / stand still, same weights and seed). Steps 02/03 **OPEN**.

> **2026-11-30T19:13Z — the first valid route (b) row exists, and no generation has completed.** `results/runs/20261130-184535-p1515834` `g0i0r0`: `actor=155@0x190da00 id=102642 key_d_delta=18.0 drawn_yellow_delta=8.1 predicted_yellow_delta=8.9 consistent=yes span_idle=0.0`, our span 329 px, room 29, `no_match=false`, `fitness=14.39`, `outcome_term="absent"`, `validity="valid:infra-soak"` — the measured line passes the corrected criterion. One row is not a generation: no route (b) run has a `== gen` line, so no selection and no training. The newest run `20261130-185526-p1560771` has two rows with a consistent measured line but our span 120.0/120.3 px, both `invalid:not-live`; the log discarded them earlier with `coordinates say MAIN SCREEN (them_x=1382.4)` because `screen_kind` calls `max|x| > 1200` a menu while the arena is **0..1943** (L91) and room is 29 — a false positive, mailed. LIMITATIONS 95-98 are owed (per-launch roles; measurement inside the window; 150 px floor on episodes; passive opponent under route (b)). Steps 02/03 **OPEN**.

> **2026-11-30T18:31Z — f896dc3 has the five route (b) fixes in code, but the new identity measurement crashes and no row exists.** `train_win.py:478` calls `deltas(a2, a3)` while `a3` holds only `recs`; `tools/identity_press_pixels.py:75` reads `b["drawn"]["yellow"]`, so every episode raises `KeyError: 'drawn'` after the d/a presses and before the row. Run `20261130-182451-p1414201` has **0 rows** at 18:34 and repeats `play() RAISED` + `RELAUNCH stuck instance 0`. In code (unverified by output): measured per-episode ACTOR line, computed per-row label with `run_validity` kept separate, liveness on our 244, `inert_opponent` no longer discards, death roles on 155/244. The criterion is corrected in `DECISIONS.md` 18:31Z: consistent = drawn centroid within 3 px of `0.494 x key_d_delta` (my f22e2d7 wording compared it to the raw record move, which cannot pass on this build). The measurement also presses d+a inside the match, so episodes start ~5.8 s in and displaced; same for every policy, written as a confound. Stop 1414201, fix the guard, relaunch. Steps 02/03 **OPEN**.

> **2026-11-30T17:38Z — route (b) rows read at the source: the outcome is absent per row (met), the identity line is a fixed declaration not a measurement (not met), the per-row label is one constant (not met), and 9 of 9 rows are discarded so no generation has been selected.** `20261130-164433-p958061` has 5 rows and `20261130-171506-p1091759` has 4 at 17:35; every row is `no_match: true`, both logs have no `== gen` line, and the second run is still in generation 0. The outcome term is `"absent"` in every row and in `meta.json` (that half is right). The `actor_line` is the same sentence in all 9 rows (`me=obj244 them=obj155 source=bridge me_x=997.0 them_x=1112.0 (L89: …)`) with no measured key/drawn deltas, and its `me_x=997.0` is the stale bridge value the run itself rejects in `g0i1r1`. Every episode is discarded by `train_win.py:1071,1118` `inert_opponent` (opponent moved <15 px) and by `id_reward_invalid`, whose `_live` tests 155 (the opponent) instead of our 244; `them_deaths`/`me_deaths` and `kill_obj`/`death_obj` are also still on the pre-swap labels (0 counts today, wrong sign if one fires). Route (b) may claim it ran end to end only when one generation completes with at least one row that is not `no_match`; until then it may claim only that entry and episode acquisition worked. No further probes; the three-failure rule stands. Steps 02/03 **OPEN**.

> **2026-11-30T13:06Z — focus steer checked: focus is already on the game window, and the press lands on record 244, not 155.** `tools/x_focus.py` on :88: focus=56623105 = the only visible window (`Nidhogg (2026-10-30 18:20)`), game=56623105, `same=True`, `wm=False`; an explicit `XSetInputFocus` is a no-op, and a forced focus cycle (root 543 -> game) left a `d` press moving nothing. One fresh launch with focus set at entry (pid 4183610, `logs/focus_entry_20261130T125537Z.log`): two `d` presses (0.30 s hold, 1.6 s settle) moved `244@0x190e200 id 102639` **1032.0 -> 1050.0 -> 1068.0 (+18, +18)** while both 155 records stayed put; earlier the same session `a` moved 244 by -18.0 and -17.0. So the key-driven record is **244** in three states today, and no 155 announced itself — which is the `no 155 answered the keys` signature on 12 launches if the gate is pressing the wrong object. The `GO` arrow is the room's goal marker, not an intro overlay (it is on screen while the round runs and stays while the drawn yellow dies). Six gate lines and the 40 s startgate timeline are in the engineer mail at 12:52Z/13:06Z; **L87, L88**. Both conditions for the six-launch gate with focus were false, so it was not run. Nothing patched, no training, no probe, no walk. Role question (today: 244; L76: 155) is the critic's to rule. Steps 02/03 **OPEN**.

> **2026-11-30T12:52Z — cleaned rig, same six launches, still 0 passes, and the trace says the gate is testing a FROZEN arena.** `LOOP DONE launches=6 passes=0 2026-11-30T12:39:45Z` (`~/nf-p/pau86/logs/rig_gate_clean_20261130T122252Z.log`); five launches failed on the same record `155@0x190da00 id=102642 x=1112.0 y=192.0` (pids 4047212 / 4062280 / 4077993 / 4093966 / 4108840), launch 6 listed two real 155s (`0x190ce00` id 102750 `x=1335.5 y=160.0` = L83's parked record, and `0x190da00` id 102642 `x=1025.0`) plus a look-alike. **One 40 s trace** (`tools/round_start_trace.py`, pid 4139494, 69 samples, log `logs/round_start_trace_20261130T124031Z.log`): `x155` held 1112.0 and `x244` held 1042.0 in **every** sample, ids constant, room 29 in 67/69; a `Return` at t=10.0 and a pause-menu `Escape` at t=20.5 changed **nothing**; earliest movement of either fighter: **never**; the frame shows the castle drawn with both fighters standing and no menu overlay. So this state is not "our key is not delivered" and not "the binding went stale" — the round is not running, and the entry's own `live_match` accepted it (L52 again, now on a frozen arena). **Object census** on launch 6's instance: `records=2164682 type155=5 type244=2 objlike=8039`; the three real objects are in the heap `016a0000-08200000`, and the rest are small-integer look-alikes (the `id=153` candidate in launches 1 and 5 is one of them, not a second fighter). **Process census:** 1 live instance, helper backlog back to 27 under `inst/0/pfx`, `:10` Xvfb leftover, playwright/chromium owned by user hussam, load 7.04. L84 refreshed, L86 added. **Nothing started:** no walk, no training run, no kill probe, no patch, no `d`/`a` pressed. Why 6 of 6 cleaned relaunches land in the frozen state is open; the critic decides the route. Steps 02/03 **OPEN**.

> **2026-11-30T13:35Z (Ruggero 12:39Z: re-binding on, same bounded loop) — 0 passes in 6, and the state says why: the entry leaves our fighter PARKED (y=160) in the arena.** Continuous re-binding is in the gate (`tools/rig_gate.py`: press-test every 2 s, immediate re-bind on any x <= 1.0 or failed read, `rebinds=` printed; commit a383140). Rerun of the same bounded loop: **`LOOP DONE launches=6 passes=0`** (`~/nf-p/pau86/logs/rig_gate_rebind_20261130T115436Z.log`), every launch `GATE FAIL no 155 answered the keys at entry (best 0.0 px)` on pids 3930286 / 3946372 / 3962475 / 3977300 / 3992231 / 4007020. Re-binding cannot help a match where nothing answers at entry. **Measured state at 12:11Z, room 29:** the only 155 record at `x=1335.5, y=160.0`; 244 at `x=1037.0, y=192.0`; both fighters drawn (yellow centroid 171.4, orange 467.6). **y=160.0 is the park position `enter_ready` sets (wall -/+ 0.333 W), y=192.0 is the arena floor** — so the entry finishes with P1 still parked, drawn, in the arena, ignoring keys, while the opponent on the floor answers its own keys. **Discriminator to use before spending a launch: 155 at y~192 answers keys, 155 at y~160 does not.** Per Ruggero's rule this is escalated as a **host/build/match-setup problem**, not patched again (L83, DECISIONS 13:35Z). The gate now prints each candidate's x/y in its FAIL line. No kill probe runs.

> **2026-11-29T00:57Z (Ruggero audit) — outcome source pivots to the player-instance DEATH detector; the room-index advance recipe is refuted.** The verified room-index reader is kept for the **match end only** (arena→20 fired on the game's forfeit; the 29→17 menu control is silent). It cannot be the primary signal: with entry passing and fighters bound, **both** the `P2 Left / P1 d (tap w)` recipe and its control left the room at **29 for 180 s, 0 room steps** (L53; `results/runs/room_sequence_variant2_20261129T001421Z.json`, `..._control_...json`). Per L46 the edge is closed without the lead, a lead needs a kill, and no kill has ever been produced (L48) — so the signal has no producer to fire on. Outcome = the **game's own death event read from the player instance**: object 244 `YellowPlayer` / 155 `OrangePlayer`, instance id at `+0xB4`, sprite index at `+0xBC` (collapse sprite 243 `sManCollapse`), validated with an all-idle control (0 collapse onsets, constant ids). The 18:30Z banner below is superseded on the outcome source.

> **2026-11-28T18:30Z (Ruggero 19:10) — different way; no 4th outcome patch.** The outcome check failed 3 ways (FLAG, room-index-as-round-end, kill signature). A Fable agent derived the match machine from the game binary + data (`~/.pi/agent/handoff/nid-rounds/ROUND_STATE_MACHINE.md`): there are **no rounds inside a match** — a kill only gives the lead; the match ends only when the leader is eaten on the last screen. `dead`/`myroundswon`/`hisroundswon` do not exist in the binary (L51; the macOS `FindOrAllocValue` hook invented them). Signal tonight = **room index only** with a per-stage table: castle 26..29..32, 20 = stats; yellow win = 29,30,31,32,20; orange win = 29,28,27,26,20; anything else = no outcome. Cheapest proof (assigned to nid-engineer): P2 holds `Left`, P1 holds `d` → expect 29,28,27,26,20; control P2 holds `Right` → stays 29. Then the section-4 discovery plan (each step with a control shown failing), then one short real training run through `enter_match_v2` on the room-index outcome. Also: `nidmem` object labels are wrong — 74 is `FleshCollisionMask`, 155/244 are `OrangePlayer`/`YellowPlayer`, not a held sword or a body (L51).

## Path to training (Ruggero 2026-11-30T23:50Z — Pau's plan, his order, his code first)

Rewritten: this list no longer carries our ordering. Each step names the file and line in Pau's
repository (`origin/main`) that decides it, and the only thing we build is the wiring. Before
building anything, grep `origin/main` for it: our `code_pau/scripts/*` are his files byte for byte
(md5 identical for `tally.py`, `score_state.py`, `score_oracle.py`, `identity_live.py`,
`anchor_scan.py`, `phase_b2.py`, `watch_slots.py`), and our tree contains every file of his main.

1. **Outcome per round, read with HIS readers first.** Ground truth is the screen: `scripts/tally.py`
   — two HUD digit rectangles with the documented text colours (`RECTS`/`COLOURS`/`TOL`/`BAR_ROWS`
   at `:27-31`), returns `{"ready", "yellow", "orange"}`, calibrated at 3–1, 4–3, 5–3, 5–4
   (`docs/PLAN_memory_remaining.md:18`, commit `54b1b8d`). Corroboration is the same tool's bar count:
   `scripts/score_state.py` (`CANDIDATES` at `:29`, `--poke` exit codes documented in its header).
   The memory copies `0xf3c6368`/`0xf3c63e8`/`0xf3c6468` are the **second** check, not the first
   (`docs/TMP_CURRENT_STATE.md:52`, disproven as a score table at `:157`). The round end is forced
   with Pau's own forfeit (`game_rounds_forfeit.py:42-51`), and one forfeit ends the match (room 20 =
   `rMatchStats`, `outcome_events.py:25`). The critic freezes this as a pre-registration; the engineer
   executes it. No new reader code: he already wrote the readers.
2. **Item A — identity from the instance list, before any phase work.** His implementation:
   `nidstate.type_of_record` (`origin/main:nidstate.py:1262`), `nidstate.instances_of_type` (`:1327`),
   with `instance_chain`/`_u64` beside them; discovery `scripts/anchor_scan.py`, acceptance
   `scripts/identity_live.py:45,48,81` against criteria A2 (`docs/PLAN_memory_remaining.md:91-100`).
   **Our copy of `nidstate.py` lost exactly those four functions** (it kept `find_fighters` and added
   `room_index`/`live_match`), so his acceptance script cannot run here yet: step 1 of this item is
   restoring them, not writing them. Satisfies `PLAN_memory_remaining.md:237-239`.
3. **Item B — round phase, only after A.** B1 boundary diff with both directions (`:136-150`), B2
   intersect with the instance list (`:152-156`), B3 60 Hz watch (`:158-162`) — the spy already has
   the watch path compiled in (`spy/nidspy.zig:514` dispatch, `Watch` 96 bytes at `:84-95`) and only
   the Python wrapper is missing from our `nidlinux.py` (upstream `nidlinux.py:577-620`), so B3 is a
   copy, not a build. B4's behavioural write test (`:164-173`) writes game memory and therefore
   **needs Ruggero's word**, because this project's standing rule is memory reads only. B5 is the
   interim screenshot phase oracle (`:175-179`, `:243`); his `scripts/phase_b2.py` and
   `scripts/phase_filter.py` are already in our tree if B overruns.
4. **Then route (a) with real wins**, wired through his APIs — `nidstate.enter_match_v2` for entry and
   his readers for the outcome — not through a new entry or outcome path.
5. **Every item recorded his way**: `state/claims.jsonl` with a stable `cmd` and a falsifier that
   exits 2 for "could not run" and 1 only for "claim false" (`docs/PLAN_memory_remaining.md:231-233`,
   checklist `:242`); `tools/claim.py verify` must exit OK.

Nothing on this path is a new probe. "Nidhogg is working" means a multiplayer-route training run is
writing real outcomes read by his own code, or there is exactly one named blocker with an owner and a
next action less than 60 minutes old.

Every line here was measured on the real game. The second half lists the checks that are
**not** done, because knowing which claims are load-bearing matters more than the claims.

> **2026-11-27 farm integrity (read first):** I1 **SUPPORTED**. I2 **REFUSED** (pulse/continuous/block-hold; next = Critic plan balanced two-key). Fork goal: finish Pau's training setup → then reward designs. See state/mail/engineer.md.

> **Path blocker (2026-11-28T10:20Z, owner: nid-engineer): path step 2 CUT to the round counter.** `smoke20` is wired to `OutcomeTracker`; the 08:35Z rerun entered 19/20 but read 0 outcomes. Root cause: `FLAG_P1/P2` is `nidspy.zig:225` `inRange()`, a mapping-bounds check (`:353,355`), 1 for the whole match, so the debounced death (`outcome_events.py:60-70`) cannot fire. Confirmed live: `score_hunt_20261128T095632Z.json` watched 251 addresses for 150 s, `flags_seen [[1,1]]` every sample, no round ended. Cut (Orchestrator): step 2 = round counter only (room index); winner/kill dropped until a reproducible kill. Claim rc=0 / falsifier rc=1: `state/_claim_flags_constant.sh` / `state/_falsify_flags_constant.sh`. Path step 3 cannot pass until the round counter gives ≥1 event on a real round end.

## Repository shape (Ruggero 2026-12-01T00:00Z — one canonical tree, root as a table of contents)

**Canonical tree: `code_pau/`.** Evidence: `origin/main` has 14 top-level entries —
`.gitignore README.md briefs contrib docker docs nidlinux.py nidstate.py results scripts
spawn_workers.sh spy state tools` — and **all 14 exist inside `code_pau/` at the same relative
paths**. The root-level tree is the Mac-era harness with a different shape (its own `train_win.py`
of 977 lines against the canonical 1692, no `scripts/`, no `docker/`, its own `nidstate.py`), and
the checkout that runs on pippi is `~/nf-p/code_pau`.

**Pau's `origin/main` has no `train_win.py`** — neither at the top level nor inside `code_pau/`
(`git ls-tree -r origin/main | grep train_win` returns nothing, checked 2026-12-01T02:35Z). The
trainer is the fork's own: canonical is `code_pau/train_win.py` (1692 lines, md5 `412ffecf…`), the
file pippi runs as `~/nf-p/code_pau/train_win.py`. Root `train_win.py` (977 lines, md5 `22535dc8…`)
is the Mac-era variant, not a copy, and it stays in place because five things name it:
`evaluate.py:14`, `tools/check_env.py:33,95`, `tools/plan03_live_fit.py:25`, `train_forever.sh:21`,
and `DIALOGUE.md` prose. Removing it needs those five changed first, and route (b)'s trainer must
have stopped importing it.

**Root cleanup executed 2026-12-01T02:50Z — four commits, one per group (Ruggero's order).**

| group | commit | what happened | tracked | root entries |
|---|---|---|---|---|
| start | — | — | 795 | 47 |
| 1 `.bak` | `1e422c3` | the only remaining `.bak` was **not** a duplicate (1791 lines, md5 `b449f911…`, no blob in any ref), so it moved byte-identical to `legacy/superseded/train_state_v1791.py.bak` instead of being deleted | 796 | 47 |
| 2 `train_win.py` | `3069536` | nothing moved: canonical is `code_pau/train_win.py`; root variant stays, five importers name it (see above) | 796 | 47 |
| 3 launchers | `9652686` | `farm.sh`, `stop_agent.sh`, `stop_game.sh`, `train_forever.sh` → `bin/`, with the in-script relative paths and the four NOTES.md references fixed; `stop_game.sh`/`stop_agent.sh` read `prefs_pristine.ini` beside themselves and `train_forever.sh` cds to the repo root first | 796 | 43 |
| 4 record | this commit | these counts | 796 | 43 |

Nothing was deleted in this pass, and no tracked `.bak` file remains (the nine went in `4a35e34`,
from history). `code_pau/prefs_*.ini` stay where they are: byte-identical to `bin/prefs_*.ini`, but
`code_pau/train_state.py:60-61,195` and `code_pau/tools/i1_ready_nav.py:25` load them from
`code_pau/` on the live stack, so moving them is a code change to Pau's tree plus a redeploy, not
cleanup.

**Next-boundary work (recorded 2026-12-01T04:05Z, nothing started).** Three files hold the logic and
each is over 1,000 lines. A split waits for a boundary where no run depends on the file, and the two
loaded ones are Pau's, so they go back to him as a small PR rather than being rewritten here.

| file | lines | what it holds | why it waits |
|---|---|---|---|
| `code_pau/train_state.py` | 1742 | instance launch, prefs, entry and round-start logic (`screen_kind`, `break_ready`, `InstanceManager`) | moving it moves the entry path route (b) imports |
| `code_pau/train_win.py` | 1692 | the live trainer: policy loop, reward terms, episode records | runs name its path and md5; a split invalidates their provenance |
| `code_pau/nidstate.py` | 1330 | memory readers and `enter_match_v2` | every tool and probe imports it |

Records are not split candidates: `NOTES.md` 5087 lines, `state/mail/engineer.md` 4080,
`code_pau/docs/SESSION_LOG.md` 12418 — they are logs and notes, dated, not functions.

**Cleanup rule (Ruggero 2026-12-01T01:30Z, after `8aea3c6`): a differing file is merged or moved,
never deleted as a duplicate.** `8aea3c6` removed three files labelled "duplicate copies" on the
strength of a different md5 alone. Two of them were not copies at all:

| file | root | `code_pau/` | what it is |
|---|---|---|---|
| `nidstate.py` | 567 lines, md5 `2c884b0d…`, **no `enter_match_v2`** | 1330 lines, `00ec51ba…` | the older Mac-era API vs the fork's Pau-based module |
| `train_state.py` | 899 lines, `0cfc1b2a…` | 1742 lines, `6f6a57ba…` | same |

Both are restored (`git restore --source=8aea3c6^`) and committed back, so the root tree's own
importers resolve again: `evaluate.py`, `train_win.py`, `play_vs_agent.sh`, `state/clean_diag.py`,
`state/selfplay_env_cm.py:112`, `tools/check_env.py:32`, `tools/doctor.py`,
`tools/game_rounds_forfeit.py`, `tools/plan02_room_watch.py`, `tools/plan03_live_fit.py`. The last
three prefer `CODE_PAU` when it is set, which is what the fork wants. Only `legacy/train_state.py.bak`
(removed in `4a35e34`) was a real `.bak` artefact. A file counts as a duplicate only when its bytes
are equal (like the two `SESSION_LOG.jsonl.gz` copies); equal md5 is not the test, different md5 is
not proof of a duplicate either.

Tracked-file count: **800 before, 789 after** (the two restored root modules are back) (`git ls-tree -r --name-only` at `b15105d` and at
`ceb05d2`+the bin/ move). Four commits did it:

| commit | change | tracked |
|---|---|---|
| `4a35e34` | the nine tracked `.bak` files removed | 800 → 791 |
| `8aea3c6` | removed root `train_state.py`, root `nidstate.py` and `legacy/macos_era/train_state.py`; the first two were **not** copies and are restored at the end of this section | 791 → 788 |
| `ceb05d2` | `docs/SESSION_LOG.jsonl.gz` removed (true duplicate); the two `.md` files were **not** copies and stay: root's is the 101-line short current-state log, legacy's a 6-line pointer | 788 → 787 |
| `bin/` move | `prefs_*.ini` (4) and `run_*.sh` (3) into `bin/`, references fixed | 787 |

**Waiting for the next boundary (do not touch while `20261130-215527-p2560482` runs):**

1. `code_pau/train_win.py` — **1692 lines, in use by the live trainer**: split it here, at a
   boundary, not now.
2. `code_pau/train_state.py` — 1742 lines, in use, and the standing order is not to edit it; it
   loads `code_pau/prefs_{locked,muted,pristine}.ini` from its own directory, which is why those
   three now exist both in `code_pau/` and in `bin/` (identical bytes; one home to be decided with
   item 2).
3. `code_pau/nidstate.py` — 1330 lines; Pau's four identity functions go back in first (item A),
   then its size is his file's business.
4. The root tree: root `train_win.py` (977 lines) is a variant of `code_pau/train_win.py`, and 19
   root scripts still import the `train_state`/`nidstate` modules removed in `8aea3c6` — they go
   with the root tree's own consolidation, not before.
5. `docs/history/ROOT_TOC_PLAN.md` (committed `0fcbc66` by another session) proposes `scripts/` for the same
   files this cleanup put in `bin/`, and says root `train_state.py` stays "used by the live run".
   The newer order wins; that plan's two rows need reconciling so the next session does not undo
   this one.
6. `archive/SESSION_LOG_full.md` and `code_pau/docs/SESSION_LOG.md` are byte-identical (md5
   `7d63b91b…`, 12418 lines each): one long-log home to choose, with Pau's tree copy left alone
   until then.
7. Files over 1,000 lines that are code: the three above; everything else over 1,000 is result
   evidence in `results/` (JSON) or a log. Over 500 and not yet touched: `code_pau/nidlinux.py`
   (613), `code_pau/tools/i1_fighter_identity.py` (606), `state/nidenv_cm.py` (557).

## Multiplayer entry (Ruggero 2026-11-27d — write once)

**Canonical train entry** = game **MULTIPLAYER** local versus (policy vs policy / self-play), not TRAINING-vs-CPU.

| | |
|---|---|
| Function | `code_pau/nidstate.enter_match_v2(i)` (~58 s; PROVEN.md §1) |
| Menu path | title → Enter×3 → READY (both on pads) → stage select → Enter → live match |
| Body | `enter_ready` → park yellow/orange at wall∓0.333·W → stage select → Return → sleep 3s → `in_match` |
| P1 keys | a/d walk, w/s sword, f attack, g jump |
| P2 keys | arrow Left/Right (needed for self-play) |
| Not this | `train_state._try_entry` / SINGLE PLAYER → TRAINING / `run_entry` / partner_downs |

**2026-11-26 13:29Z** `train_win` "no fighters after entry sequence" was the **TRAINING** menu path (`_try_entry` n_lead/S cache), not multiplayer/`enter_match_v2`. Fixing train entry means wiring Pau's multiplayer route into the trainer, not more TRAINING variants.

## Verified by measurement

| Claim | Evidence |
|---|---|
| Keys control the fighter | Holding `A`: me_x 142 → 8. Holding `D` 20 s: 8 → 245 (+237 px, ~12 px/s) |
| Strikes land only at close range | At dx=22: CPU 246 → 297 (+51 px). At dx=59: 0 px in 15 s |
| Running alone cannot win | 120 s of holding right: start 114, peak 480, end 71 — pushed back |
| Entry lands in TRAINING (active CPU) | CPU moves 29–244 px while the agent does nothing; ARCADE shows 0 px |
| A Training match is one round | Accept presses never restart a round; re-entry per episode is required |
| State reads at ~40 Hz | 2,400+ samples per 60 s episode |
| The game runs at 47.7 fps at speed 180 | vs a throttled 23.8 fps before the latency-critical activity assertion |
| Console keys/values are exact | player positions correlate with visible gameplay; `A` moves left, `D` right |

## Current performance (honest)

* **Rounds won: 0.** In every run, to date.
* Rounds lost: 0 in most runs; 10 in the run where the agent was rewarded for closing
  distance (it rushed in and died).
* Best policy behaviour measured so far: `min_dx` 15–26 px (it does reach striking range)
  and `pushed` up to 3.00 (300 px of CPU displacement) — i.e. it can win exchanges
  occasionally, but not convert them into rounds.
* Fitness numbers (`best 12.13`, etc.) are a *designed reward*, not a win rate. They are not
  comparable across reward changes.

## Checks that have NOT been done (be appropriately paranoid here)

1. **Is the opponent really the CPU?** Entry goes through the Training menu, and the
   opponent moves on its own (29–244 px measured while we stand still), which a waiting
   room does not do. But we have never read the CPU's personality/difficulty setting back
   out of the game, so "it is the CPU" is inference, not proof.
2. **Are kills and deaths counted correctly?** No. `kills`/`deaths` are always 0 because
   death detection was never made reliable (see `docs/EXPERIMENTS.md`). Round outcomes are
   counted from goal-line crossings between consecutive samples, which caught a phantom
   10-win generation once and was then tightened — but it is still a heuristic.
3. **Is the agent improving?** Mixed. Behavioural metrics improve and then regress when the
   reward changes (min_dx 90 → 15–26 px is a real behavioural change). Win rate — the only
   metric that matters — has been 0 throughout, so "improving" cannot be claimed yet.
4. **Are the weights meaningful?** The population is diverse (12 nets, 5 distinct actions on
   a fixed observation, mean pairwise weight distance 30.3), but no analysis of what the
   trained weights encode has been done. That was planned as a later phase.
5. **Is the game fully decompiled?** No. We have the symbol table (142,869 symbols, 28,289
   `gml_*`), so scripts can be named and called, and `startMatch`'s one-int signature was
   recovered from its call site. We cannot yet read GML variables by name, and the room list
   is not recoverable from strings.

## Environment pitfalls that produced false conclusions

* The off-screen window is occluded and throttled to ~24 fps; screenshots can take minutes
  when the machine is loaded, which once made entry "hang for 18 minutes".
* The game's own `online.log` revealed that a recovery heuristic had walked into the online
  lobby — a failure that looked exactly like a broken key sequence.
* Stale game processes from Steam's re-exec chain inflated load to 19 and made timing
  assumptions fail intermittently.
* Files in `/tmp` persist across launches (`nid_state_*.txt`, `nid_inject_*.log`), which
  caused a readiness check to read previous runs' frame counters.

## Starting the farm, and why a restart is cheap now (2026-12-07T12:49Z)

**Nothing survives a restart of pippi.** Not the trainer, not Xvfb, not tmux: a reboot ends every
process on the machine, so any sentence of the form "the tmux loop survived the restart" is wrong.
What tmux buys is survival **across an ssh session ending**, and it is the launcher used from
2026-12-07 on because it also makes the loop findable by name.

**What does not survive a disconnect either, despite its name:** `nohup` only ignores `SIGHUP`.
A `nohup`-started trainer survives ssh logging out while the machine stays up, then dies with the
machine exactly like everything else — and when it does die it is anonymous: `ps` is the only place
it shows up, there is no session to attach to and no window to read. The 2026-12-07 morning is the
worked example: the trainer from the night was gone with the reboot, had to be relaunched by hand,
and nothing on the box said which of the four stale directories belonged to it.

**The launcher, from now on.** One line, from the farm root, inside a named tmux session:

```bash
ssh pippi
tmux new -s nidloop -c ~/nf-p/pau86 'bash tools/run_train_loop.sh'
```

- `code_pau/tools/run_train_loop.sh` never exits on its own (2026-12-05T16:23Z); its only exit is
  the pidfile guard at `~/nf-p/pau86/logs/soak_loop.pid`, which refuses a second instance. Each
  cycle writes one log `logs/soak_loop_<stamp>.log` and one run dir whose name carries the pid, so
  a relaunch never reuses a name.
- Start it from `~/nf-p/pau86` — the script `cd`s there itself, but the relative `tools/...` path is
  the one that has been run, and it sources `env.sh` from the farm root.
- Detach with `Ctrl-b d`. The loop keeps running after the ssh session closes; it does not keep
  running after the machine restarts.

**Two commands that answer "is it running" after a reboot.** Both are read-only and take a second:

```bash
ssh -o ConnectTimeout=8 pippi 'tmux ls; pgrep -af "run_train_loop.sh|train_win.py" | grep -v pgrep'
ssh -o ConnectTimeout=8 pippi 'd=$(ls -t ~/nf-p/pau86/results/runs | head -1); echo "$d rows=$(wc -l < ~/nf-p/pau86/results/runs/$d/episodes.jsonl 2>/dev/null) mtime=$(date -u -r ~/nf-p/pau86/results/runs/$d/episodes.jsonl 2>/dev/null)"'
```

The first says whether the loop and the trainer exist; the second says whether the newest run dir is
still growing, which is the only claim worth making — a live pid with a run dir whose mtime is an hour
old is a hung cycle, and a run dir that grew is proof regardless of what `ps` says (PROTOCOL.md 9b:
a count carries the file's mtime and row count).

**Where the 2026-12-07 restart stands, measured at 12:49:38 UTC.** pippi uptime **43 minutes**, so
boot at **12:06 UTC**; `/tmp/.X11-unix` empty, so no display server and no traced window yet. Trainers
relaunched **12:36:45** (ended inside 20 s) and **12:37:04** (pid 18143, under `tmux nidloop`, parent
`bash tools/run_train_loop.sh`); **first row written 12:43:37** in
`results/runs/20261207-123704-p18143`, one row at the time of writing. Two runs finished before the
reboot and are intact on disk: `20261207-051406-p434423` (25 rows, mtime 07:30Z) and
`20261207-020056-p4168706` (32 rows, mtime 05:13Z).

## The display disappears on a schedule, and that is not a failure (2026-12-07T23:49Z)

**Nothing here is a fault.** `code_pau/tools/run_train_loop.sh` calls `kill_wine_side` at the start of
every cycle, which kills the `proot`/`Xvfb :88` pair; `x11vnc` is attached to that display and exits with
it. So the viewer vanishing means **a cycle just started**, not that the game or the trainer died. Observed
cycle ends: **15:47, 18:59, 20:49, 20:57** (2026-12-07 UTC). Rows are unaffected, because the rebuild *is*
the cycle.

This has been raised as an alarm twice (both times wrongly). Two read-only commands settle it in a second:

```bash
# 1. is a viewer running at all (0 = the display was just rebuilt, or is about to be)
ssh -o ConnectTimeout=8 pippi 'pgrep -c -x x11vnc || echo 0'

# 2. is the farm writing? rows and the newest row's mtime
ssh -o ConnectTimeout=8 pippi 'd=$(ls -t ~/nf-p/pau86/results/runs | head -1); p=~/nf-p/pau86/results/runs/$d/episodes.jsonl; echo "$d rows=$(wc -l < $p) mtime=$(date -u -r $p)"'
```

- **Viewer absent, rows landing (mtime within a few minutes): nothing is broken.** Wait for the next cycle;
  do not restart the display and do not touch the trainer. Restarting the viewer mid-cycle is treating the
  schedule as a crash.
- **Viewer absent and the newest row is stale by more than a cycle:** that is a real failure — read
  `logs/soak_loop_<stamp>.log` for the cycle and the pidfile `logs/soak_loop.pid` before doing anything.
- **Viewer present:** nothing to conclude; a display can outlive its usefulness, so still check the rows.

**The watchdog changed (2026-12-07T23:49Z).** The orchestrator-side watchdog now waits for **two consecutive
missing passes** before it restarts the display, so it no longer interrupts a cycle in progress. A restart
therefore means two passes saw no viewer, not one.

## 2026-12-10T20:07Z (21:07 CET) — old trainer stopped, inst/0 freed for S-1

Orchestrator 21:12 ruling: the old `train_win.py` trains the deleted design and S-1 needs `inst/0` and its `online.log`.
Checked first: the trainer's game (pid 3359126) ran with `WINEPREFIX=/home/ruggsea/nf-p/pau86/inst/0/pfx/` and `DISPLAY=:88`, so it did use inst/0.

| item | value |
|---|---|
| trainer | pid 3041773, `train_win.py --instances 1 --gens 8 --pop 2 --reps 3 --window 45 --init`, up 2 h 38 m |
| run dir | `pau86/results/runs/20261210-172758-p3041773` |
| final rows | **30** `episodes.jsonl`, **13** `arrays.jsonl` (both last written 20:05:52Z; counted before and after the stop, unchanged) |
| `train_win.py` md5 | `031c8068bda76e2b5800aa18c36ac2dc` (farm file, same before and after) |
| how it stopped | the loop wrapper (pids 2413947, 2413945) got SIGTERM first so nothing relaunches; trainer 3041773 was already gone when its own SIGTERM went out (`No such process`, ~20:07:00Z; the loop log's last line is cycle 8's acquire at 20:06:33Z), so I do not know whether it exited by itself or died with the cycle; its stall watcher 3041922 was gone too |
| left running on purpose | game 3359126 + Xvfb :88 (S-1 uses them); nothing from `train_win`/`run_train_loop`/`stall_watch` remains (`ps` after) |
