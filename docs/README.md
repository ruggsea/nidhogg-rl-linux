# nidhogg-pau — the one page to read first

Updated 2026-12-18. Ten minutes here, then you can read the plan or run a stage check.

## What this is

We train one self-play policy on real Nidhogg running under Proton on `pippi` (`:88`, `inst/0`), using
`nidstate.enter_match_v2` (**multiplayer local versus (2P)**, never `TRAINING`-vs-CPU) and memory/log readers.
The active plan is [`PLAN_SELFPLAY.md`](../PLAN_SELFPLAY.md) (`nid-league`), superseding the stopped
`train_win.py` evolutionary loop.

## Machines

| where | does | never |
|---|---|---|
| **pippi** `~/nf-p/{pau86,code_pau,venv}` | runs the game, trains, holds run artifacts; display `:88` | — |
| this Mac repo | git, state, claims, docs | trains, launches the game, presses keys |

Watch `:88`: `ssh -L 6088:localhost:6088 pippi`, then <http://127.0.0.1:6088/vnc.html>.

## Where the current state and stage checks live

| read | for |
|---|---|
| [`PLAN_SELFPLAY.md`](../PLAN_SELFPLAY.md) | `nid-league` spec: signals, episode, reward, league, S-1..S4 stages |
| [`docs/STATE.md`](STATE.md) | active stage (S-1/S0/S1/S2 passed; sword w24 smoke run exited 2026-12-31 — NOT a launch signal; r_death pending ruling), what ends it, and the cleanup list |
| [`DECISIONS.md`](../DECISIONS.md) | pre-registered stage gates, pathology alarms, locked S-1 numbers |
| [`LIMITATIONS.md`](../LIMITATIONS.md) | open/standing measurement limits |
| [`state/mail/critic.md`](../state/mail/critic.md), [`state/mail/engineer.md`](../state/mail/engineer.md) | stage grading, reviews, live farm reports |

## Run a stage check by hand (on `pippi`)

```bash
cd ~/nf-p/code_pau && source ~/nf-p/pau86/env.sh
PYTHONPATH=. ~/nf-p/venv/bin/python3 -m unittest league/fsm_test.py league/slots_test.py league/reset_test.py league/league_test.py league/metrics_test.py league/agent_test.py league/roll_test.py league/train_test.py tools/s0_measure_test.py tools/s1_reset_measure_test.py tools/s2_measure_test.py tools/s2_measure_probe_test.py tools/s3_baseline_test.py
~/nf-p/venv/bin/python3 -m league.s1_analyze ~/nf-p/pau86/results/s1/full/death_trials --discover 6
~/nf-p/venv/bin/python3 tools/s1_measure.py death --reuse --out ~/nf-p/pau86/results/s1/full
~/nf-p/venv/bin/python3 tools/s1_measure.py matches --reuse --out ~/nf-p/pau86/results/s1/full
# S2 pre-checks (repin latency + raised-ledge arrow crop), then the 50-match gate:
~/nf-p/venv/bin/python3 tools/s2_measure_probe.py all --out ~/nf-p/pau86/results/s2/probes --budget 70
~/nf-p/venv/bin/python3 -u tools/s2_measure.py run --out ~/nf-p/pau86/results/s2_v8 --matches 50
# S3 anchor-only baseline (50 valid matches, eps=0) and 1,000-match league run:
~/nf-p/venv/bin/python3 -u tools/s3_baseline.py run --out ~/nf-p/pau86/results/s3_baseline_v2 --matches 50 --seed 0
PYTHONPATH=. ~/nf-p/venv/bin/python3 -u -m league.train run --out ~/nf-p/pau86/results/s3_v5 --matches 1000 --seed 0 --git-commit 25eb0d6
```

Planted faults (`--fault wrong_slot` on `death`/`s1_analyze`; `stale_log`, `room_map_mismatch`,
`missing_log_transition`, `swapped_endroom` on `matches`; `blind_mismatch`, `slot_not_driven`,
`false_live`, `control_counts_live`, `missing_match`, `timeout_as_win` on `s2_measure.py run --reuse`)
each exit `2` when caught. On a live `pippi` run, launch the S2 commands detached through
`tools/run_detached.sh` as in the engineer runbook (`state/mail/engineer.md`, 2026-12-15T16:47Z), because a
50-match run takes 20-80 min.

## Active references in `docs/`

| doc | answers |
|---|---|
| [`docs/PROTOCOL.md`](PROTOCOL.md) | binding ML Experiment Protocol (proposal, planted faults, verdict, reviewer) |
| [`docs/PROVEN.md`](PROVEN.md) | Pau's memory map, `enter_match_v2`, `0x200` fighter record layout, role-swap rule |
| [`docs/ROOM_NAMES.md`](ROOM_NAMES.md) | 82 game room indices (`0..81`) mapped to room names |
| [`docs/REPO_SCORE.md`](REPO_SCORE.md), [`docs/PROTOCOL_GAPS.md`](PROTOCOL_GAPS.md) | standing engineering/protocol fix lists |
| `code_pau/docs/` | **Pau's** upstream docs: read them, never move them; PRs go back to `origin/main` |

## Rules that are not negotiable

1. Follow [`docs/PROTOCOL.md`](PROTOCOL.md): every experiment needs a hypothesis, matched baseline, planted-fault test, independent reviewer, and written verdict in `DECISIONS.md`.
2. Multiplayer 2P versus via `nidstate.enter_match_v2` only; never `TRAINING`-vs-CPU or `train_win.py`.
3. Every measured claim needs `--cmd` and `--falsifier` (`tools/claim.py record`).
4. Never run or launch Nidhogg on this Mac.
5. Never write `/tmp/nid_room_<id>.txt` (triggers `room_goto`), never use bare un-scoped `/tmp/` dump paths across instances, and always read `online.log` via `league/fsm.py` (`LogTailer` / `online_prev.log` / monotonicity check).

## History — archived verbatim in [`docs/history/INDEX.md`](history/INDEX.md)

Pre-league docs (`OVERVIEW.md`, `NEXT_STEPS.md`, `SESSION_LOG.md`, `ROUTE_B_STATUS.md`, `R2_VERDICT.md`, `REWARD_DESIGN.md`, `OUTCOME_MANIFEST.md`, `TOOLS_INVENTORY.md`, `INTERFACE.md`, `LINUX.md`, `PAU_TRAIN_SETUP.md`, `RUN_RECIPE.md`, `nn_diagram.md`, `PREREG-*`, `HARNESS_ISSUES.md`, `ARTEMIS.md`, `PLAN_SWARM.md`, `MEMORY.md`, `NOTES.md`, pre-Dec-6 `DECISIONS.md` and resolved `LIMITATIONS.md`, pre-Dec-9 `state/mail/engineer.md`) are archived verbatim under `docs/history/` (`45` files, `24,228` lines, indexed with line counts and sha256 in [`docs/history/INDEX.md`](history/INDEX.md)).
