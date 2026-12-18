# TRIED — ideas, probes, and training paths (`nidhogg-pau`)

Greppable log of tried approaches with verdict (`valid` / `invalid` / `superseded` / `in-progress` / `not-run`) and evidence path, per [`docs/PROTOCOL_GAPS.md`](docs/PROTOCOL_GAPS.md) §1 and [`docs/REPO_QUALITY.md`](docs/REPO_QUALITY.md) `Q18`.

## Active `nid-league` stages (`PLAN_SELFPLAY.md` / `DECISIONS.md` `e5b0d2f`)

| item | verdict | evidence / notes |
|---|---|---|
| **S-1 Signals** (`online.log` + `ROOM_OFF`, `+0xB4` `idchange`, dynamic `dir_of[slot]` end rooms) | **valid (PASS)** | `5564d21`, `DECISIONS.md` (`2026-12-10T23:25Z`), `pippi:~/nf-p/pau86/results/s1/full/`: `74/74` room transitions (`0` mismatches, lag `-17.33/-15.35 ms`, `45/45` logs monotone), `20/20 + 0/10 + 0/30` deaths, `10/10 + 5/5` match end, `5/5` faults `rc=2`. |
| **S0 Plumbing** (`spy_edge` `HOLD_MS=80`, `60 Hz` `TimedFrameStream`, `walk/attack/jump`) | **valid (PASS)** | `a61bff4`, `DECISIONS.md` (`2026-12-11T17:50Z`), `pippi:~/nf-p/pau86/results/s0_v2/`: `20/20 + 0/20` each (`10` P1 + `10` P2), `100/100` lag (`mem` `32.92/37.29 ms`, `scr` `80.36/96.65 ms`), `14.98 Hz` (`0` drops), `5/5` faults `rc=2`. |
| **S1 Reset** (`league/reset.py`, `50/50` across `10x5` starting states) | **valid (PASS)** | `ea6c605` / `641dcca`, `DECISIONS.md` (`2026-12-11T20:28Z`), `pippi:~/nf-p/pau86/results/s1_reset/`: `50/50` (`10x5`), `med 9.322 s`, `p90 13.860 s`, `0` manual, `50/50` `{897.0, 1023.0}` spawns, `5/5` + `7/7` `--reuse --fault` `rc=2`. |
| **S2 Two slots** (`league/roll.py` `50/50` unattended matches, blind labels) | **valid (PASS)** | `s2_v8` (`e54dd99`), `DECISIONS.md` (`2026-12-16T23:23Z`), `pippi:~/nf-p/pau86/results/s2_v8/`: `50/50` matches (`15 win / 1 loss / 34 timeout`), all 7 gates true, blind/event `50/50` (`decided_n=16`), `false_live=0`, control aborted, streams `57532` each/`identical=0`, anchors `12` (`0.24`), `exit rc=0`; `--reuse rc=0`, `6/6 --fault rc=2`, `100/100` tests. Earlier `s2_v7` stopped 22/50 (`false_live=3`, diagnostic only). |
| **S3 Self-play league** (`DoubleDQN`, `25%` anchors, PFSP floor `0.05`, `<=1000` matches) | **in-progress (`s3_v5` live on `pippi`; `s3..s3_v4` diagnostic)** | S2 PASS (`s2_v8`); baseline `s3_baseline_v2` accepted (`2026-12-17T01:43Z`, `win_rate=0.08`, `kill_ratio=0.9202454`, sha `666aa9aa...`). `s3` (`55`, `fighter_presence_not_1_1`), `s3_v2` (`80`, `no_progress_4s`), `s3_v3` (`101`, `spawn_x_out_of_band`), and `s3_v4` (`649`, FAIL first-500 timeout alarm at valid 100 + Q-divergence diagnosed + rebaseline `50/50` verified) are preserved diagnostic. `s3_v5` (`25eb0d6`, `config 1fe754ed`, `lr=1e-4`, `target_sync=5000`, stratified `48+8+8`, `R_TIMEOUT=-1.0`, valid-100 early check, `129/129` tests, audit `2a99038`) is running live on `pippi`. |
| **S4 Multi-instance scale** (`4` instances x `50` matches on `pippi`) | **not-run** | Waiting on S3 PASS (`PLAN_SELFPLAY.md`). |

## Retired / superseded / failed approaches (kept in git & `docs/history/`)

| item | verdict | why / evidence |
|---|---|---|
| `SINGLE PLAYER -> TRAINING` / `ARCADE` / `InstanceManager.run_entry` | **invalid (shed)** | Crashes on entry or lacks multiplayer 2P self-play binding; replaced by `nidstate.enter_match_v2` local 2P versus (`AGENTS.md`, `LIMITATIONS.md` §§4, 8; `cpu_probe.py` deleted in `5564d21`). |
| `_P2_MIRROR` as training opponent | **invalid (debug-only)** | `0` round boundaries in `25 s`, `0` in-play advances in `20` episodes, every outcome forfeit (`PLAN_SELFPLAY.md`, `LIMITATIONS.md`). Kept only behind `--mirror`. |
| `train_win.py` evolutionary loop, `5–30 s` windows, `150 px` liveness floor, camera-factor proxy rewards | **invalid (stopped `fb8f31d`)** | No round boundaries; `150 px` admitted `16/54` rows beside inert sprites (`6–9%` freezes); proxy travel/proximity/press/block not event-tied (`PLAN_SELFPLAY.md`, `docs/STATE.md`). |
| `FLAG_P1/P2` memory flags & `dw1_destroyed` / `present` death proxies | **invalid** | `FLAG_P1/P2` is constant `[1, 1]` bounds check (`docs/STATE.md`); `dw1_destroyed` false-fired `9/30` on room advances (`DECISIONS.md` `5564d21`); `present` missed `1/20` on fast heap reuse. Replaced by `+0xB4` `idchange`. |
| `155/244` controller `+0xBC` (`spr`) & `+0xD8` (`facing`) in play | **invalid (frozen)** | Frozen at creation values (`512/659`, `1.0`) in play (`LIMITATIONS.md`, `state/mail/engineer.md` `a61bff4`). Live facing bound from `type 74` body record (`id == fighter_id + 1`, `be65ce3`). |
| Sibling records (`136/156/182`) & sword height in `obs` | **not-run (accepted limit)** | `12` sampled siblings static across `w/s/f` in `s0_v2/s0_raw.json`; omitted from `10`-D `canonical_obs` (`DECISIONS.md` `a61bff4`). |
| Park-then-dose `I1` prep ladder (`v5k–v5q`) | **invalid (closed)** | Failed repeatedly; park-dose closed (`LIMITATIONS.md` §§10–21), replaced by direct hold / S0 action gate. |
| `HP` bars/rewards, round timers, Discrete SAC (`5`-step, `gamma=0.995`) | **superseded (`0fb45d9`, `2f3b3a3`)** | Nidhogg is 1-hit-kill tug-of-war with no HP field; replaced by `1`-step Double-DQN (`gamma=0.999`, PBRS `Phi(terminal)=0`, `r_kill +-0.05`, `r_T +1/-1/-0.5`). |
| Default `30 Hz` `640x480` `FrameStream` & unguarded jump recovery in `s0_measure` | **fixed (`a61bff4`)** | `30 Hz` buffered `x11grab` added `~70 ms` capture lag (`scr_median` `130.51 -> 80.36 ms` via `60 Hz` `320x200` low-delay); unguarded jump recovery caused `attack 19/20, jump 16/20 -> 20/20`. |
| `65` one-off pre-league scripts in `code_pau/tools/` | **archived (`552fea7`, `044ea3e`)** | Zero active callers; moved via `git mv` to `code_pau/tools/archive/` (`code_pau/tools/archive/README.md`). |
| `45` superseded pre-league docs (`NOTES.md`, `OVERVIEW.md`, `ROUTE_B_STATUS.md`, etc.) | **archived** | Moved verbatim with sha256 verification to `docs/history/` (`docs/history/INDEX.md`). |
