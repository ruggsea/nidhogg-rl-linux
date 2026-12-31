# nidhogg-pau (`nid-league`)

Self-play RL on **real Nidhogg** (`pippi` `:88`, Proton/Linux — memory reads + key injection, no
simulator). **Build only on Pau's multiplayer stack:** `nidstate.enter_match_v2` (local 2P versus,
never `TRAINING`-vs-CPU) + `nidlinux` spy + `online.log`. **This Mac is a git/state/claims mirror
only; never launch or train the game here.**

| | |
|---|---|
| **Plan** | [`PLAN_SELFPLAY.md`](PLAN_SELFPLAY.md) (`nid-league`: S-1/S0/S1/S2 passed; sword w24 smoke run exited 2026-12-31 NOT a launch signal (89.1% timeouts, WR 0.101, 0 gates past m750); r_death avenue pending ruling) |
| **Start here** | [`docs/README.md`](docs/README.md) (10-minute guide) & [`docs/STATE.md`](docs/STATE.md) |
| **Stage gates & locks** | [`DECISIONS.md`](DECISIONS.md) (S-1..S4 gates, pathology alarms, S-1 baselines) |
| **Protocol** | [`docs/PROTOCOL.md`](docs/PROTOCOL.md) (binding ML Experiment Protocol) |
| **Pau map & rooms** | [`docs/PROVEN.md`](docs/PROVEN.md), [`docs/ROOM_NAMES.md`](docs/ROOM_NAMES.md), [`code_pau/nidstate.py`](code_pau/nidstate.py) |
| **Farm (`pippi`)** | `~/nf-p/pau86` + `~/nf-p/code_pau` + `~/nf-p/venv` |
| **Work & reviews** | [`state/mail/engineer.md`](state/mail/engineer.md), [`state/mail/critic.md`](state/mail/critic.md) |
| **Archives** | [`docs/history/INDEX.md`](docs/history/INDEX.md) (45 superseded pre-league docs/logs verbatim) |

noVNC (`:88`): `ssh -L 6088:localhost:6088 pippi` -> <http://127.0.0.1:6088/vnc.html>

---

## Architecture (`code_pau/league/`)

```
┌─────────────────────────────┐         ┌───────────────────────────────────────┐
│ Nidhogg (pippi :88, Wine)   │         │ code_pau/league/ (single-process S0-3)│
│  online.log + ROOM_OFF (4B) │──state─▶│  fsm.py (LogTailer + pinned Fighters) │
│  +0xB4/+0xB8/+0xEC/+0xF0    │         │  slots.py (dir_of[slot] canonical)    │
│  nidspy XTEST / xdotool     │◀─keys── │  agent.py (Double-DQN 1-step, g=0.999) │
└─────────────────────────────┘         └───────────────────────────────────────┘
```

* **Signals (S-1 verified, `5564d21`):** `online.log` + `ROOM_OFF` (`74/74` match, lag median `-17.33 ms` / p95 `-15.35 ms`, `45/45` logs monotone), death on `+0xB4` `idchange` (`20/20 + 0/10 + 0/30` on room changes), dynamic per-match spawn-side end rooms (`left->32`, `right->26 -> 20 rMatchStats`), spawn `x` `{936.7, 1063.0} +- 10 px`, `T_max = 90 s`.
* **Reward & RL:** `r_room = +-0.15` (or PBRS `gamma*Phi(room') - Phi(room)` with `Phi(terminal) = 0`), `r_kill = +-0.05`, `r_T = +1.0 / -1.0 / -0.5` (`R_TIMEOUT = -1.0` registered in `s3_v5`); 50/50 P1/P2 learner slot randomization, `25%` anchors (scripted baseline + S2 anchor), PFSP floor `>= 0.05`, `episode_id`-masked stack, `t_remaining / T_max` observation.
* **Legacy `train_win.py` / `neuro.py` / `TRAINING`:** stopped (`fb8f31d`); kept only for recorded historical claims (`docs/STATE.md` item 4). Nothing new goes in `train_win.py`.

## Repo layout

```
PLAN_SELFPLAY.md     Active nid-league design and S-1..S4 stages
DECISIONS.md         Stage gates, pathology alarms, locked S-1 numbers
LIMITATIONS.md       Open and standing measurement limits
code_pau/league/     Active nid-league modules (fsm, slots, reset, agent, league, metrics, roll, train; S-1 sampler/s1_*) + tests and testkit.py
code_pau/tools/      Stage measurement and check tools (s0_measure.py, s1_measure.py, s1_reset_measure.py, s2_measure.py, s2_measure_probe.py, s3_baseline.py, identity.py, ...)
code_pau/docs/       Pau's upstream docs mirror (do not move; PRs target origin/main)
docs/                Active guides (README, STATE, PROTOCOL, PROVEN, ROOM_NAMES)
docs/history/        Verbatim pre-league archives indexed in docs/history/INDEX.md
state/mail/          critic.md & engineer.md coordination channels
```
