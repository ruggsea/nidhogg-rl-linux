# nidhogg-pau — the one page to read first

Updated 2026-12-05. Ten minutes here, then you can run an experiment.

## What this is

We train a policy to play Nidhogg the way a person plays it: on Pau's **versus** path, in the real game
running under Proton on the Linux farm. No simulator and no reimplementation — the game runs, and every state
number is read out of its memory. Goal order is fixed: **(a) finish Pau's training setup, then (b) reward
designs.** Work that serves neither waits.

Code is Pau's stack (`code_pau/`, our fork `ruggsea/nidhogg-rl-linux`) plus our harness (`train_win.py`, the
spy/bridge, `tools/`). The only entry that counts is `nidstate.enter_match_v2` — **multiplayer, local versus
(2P)**. Not TRAINING, not versus-CPU.

## Machines

| where | does | never |
|---|---|---|
| **pippi** `~/nf-p/{pau86,code_pau,venv}` | runs the game, trains; display `:88` | — |
| this Mac repo | git, state, claims, docs | trains, launches the game, presses keys |

Watch the screen: `ssh -L 6088:localhost:6088 pippi`, then <http://127.0.0.1:6088/vnc.html>.

## Run one experiment by hand

1. `ssh pippi && cd ~/nf-p/pau86`
2. Is one already running? `pgrep -af train_win.py`. One at a time — a second launch inherits a display nobody
   answers on.
3. Start the loop: `bash ~/nf-p/code_pau/tools/run_train_loop.sh`. One process, one log, one run dir; between
   cycles it kills the wine/proot/Xvfb side and re-runs
   `train_win.py --instances 1 --gens 8 --pop 2 --reps 3 --window 45 --init`. It refuses to start twice
   (lock `logs/soak_loop.pid`).
4. Watch: `tail -f logs/soak_loop_*.log` (newest). Rows land in `results/runs/<run-id>/episodes.jsonl`, one line
   per window, `meta.json` beside them.
5. Stop: kill the pid in `logs/soak_loop.pid` first, then `pgrep -af "train_win.py|Nidhogg.exe"`.

## How to read a row

A row is not a result. These fields decide whether it is a window at all:

| field | means |
|---|---|
| `samples` | how long the window ran. **Not progress** — a 2,155-sample row was measured tonight with 5 px of travel. |
| `me_span_range` | travel we recorded. Still one-sided (`[start, best]`); a leftward run shows in `p1x_first_last`, not here. |
| `me_id` vs `probe_me_id` | must be equal; `id_me_span` says how far that record moved. Disagreement = stale read, row discarded. |
| `opp_span`, `inert_opponent`, `no_match` | whether an opponent was actually read. `opp_span 0.0` with `inert_opponent true` = nobody there. |
| `kills`, `deaths` | the only outcome terms that are event-tied. |
| `validity` | `valid:infra-soak` means **identity measured and the match live** — not a policy claim. |

A row labelled `invalid:not-live` was thrown away by the run itself. Do not quote it.

## Where the current state lives

| read | for |
|---|---|
| `state/mail/mission_status.txt` | the mission, the stop date, what is open — read this first, always |
| `docs/REPO_SCORE.md` | the critic's scored list of top fixes; the next thing to do when nothing is on fire |
| `state/claims.jsonl` | every measured claim with its command and falsifier (`tools/claim.py verify`) |
| newest `results/runs/*/episodes.jsonl` on pippi | what the last run actually produced |
| `DECISIONS.md`, `LIMITATIONS.md` (root) | why things are the way they are, and what we accept as unknown |

## Read these, in this order

| doc | answers |
|---|---|
| `docs/PROTOCOL.md` | how an experiment is proposed, checked, run, verified and closed — binding |
| `docs/PROVEN.md` | Pau's memory map and state machine, with file:line |
| `docs/MEMORY.md` | the lab notebook: farm setup, what was tried |
| `docs/PAU_TRAIN_SETUP.md` | what Pau's training setup still needs |
| `docs/ROOM_NAMES.md` | room index to name |
| `docs/REWARD_DESIGN.md` | the reward proposal (path step 5) |
| `docs/REPO_SCORE.md`, `docs/PROTOCOL_GAPS.md` | what is weak, what is missing |
| `docs/RUN_RECIPE.md` | one attempt, in order, with its checks |
| `docs/ROUTE_B_STATUS.md`, `docs/R2_VERDICT.md`, `docs/PREREG-*.md` | the record of the entry and round work |
| `code_pau/docs/` | **Pau's** docs: read them, never move them; that tree goes back to him as PRs |

## Rules that are not negotiable

1. No number without a claim: `tools/claim.py record --cmd … --falsifier …`. A claim with no falsifier verifies forever.
2. `P1_X_RANGE_MIN = 150` px (`code_pau/tools/death_detector.py:53`) is calibrated; never lower it to make a row pass.
3. No result and no issue closes unless it followed `docs/PROTOCOL.md` — proposal, code test failing once on a
   planted fault, launch sign-off, verdict, outside reviewer.
4. The Mac never runs the game.
5. Between waits, one bounded upkeep piece from the list in `docs/STATE.md` — that file is the cleanup list, not
   the project state.

## Append-only records (grep them, do not read them)

`NOTES.md` (5,087 lines), `loop/PI_TICKLOG.md` (871), `state/mail/engineer.md` (5,151): the notebook, the loop
tick log, the mail channel.

## History — moved to `docs/history/` on 2026-12-05 because it is dead

| file | why it is dead |
|---|---|
| `OVERVIEW.md` | self-declared SUPERSEDED 2026-11-26 (Mac-era overview) |
| `NEXT_STEPS.md` | same: predates farm-only operation |
| `SESSION_LOG.md` | replaced by `state/mail/mission_status.txt` |
| `PAUSE_NOTE.md` | the frozen state of 2026-12-01, long since resumed |
| `ROOT_TOC_PLAN.md` | a plan for restructuring the root; this page and the cleanup executed it |
| `PATCH_READY_GROUND.md` | a staged patch for a 2026-11-29 run; the entry path has been replaced since |
| `NOON_R1_PACKAGE.md` | one noon's package, 2026-12-01 |

`docs/history/` also holds `RUN_DEBRIS_20261205.md` (what run debris was deleted and how to get it back) and
`code_pau_state_rounds_5rows_until_20261204.jsonl` (round rows not present in `state/rounds.jsonl`). Dated
records keep their old paths on purpose — `DECISIONS.md`, `LIMITATIONS.md` and the prereg files cite where a
file was on the day it was written.
