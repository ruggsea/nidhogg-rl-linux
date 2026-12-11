# Repo score — 2026-12-11T17:50Z (`nid-league`)

Refreshed against [`docs/REPO_QUALITY.md`](REPO_QUALITY.md) at `a61bff4` + S0 PASS (S-1 passed `5564d21`; S0 passed `a61bff4`; `Q03` cleared via `state/mail/mission_status.txt`; all 7 `code_pau/league/*.py` modules `<= 300` lines; `42/42` offline tests pass on `pippi` and Mac; S1 `reset_round` 50-reset gate cleared to run). Prior pre-league snapshot (`2026-11-26T19:04Z`) archived verbatim at [`docs/history/REPO_SCORE-2026-11-26.md`](history/REPO_SCORE-2026-11-26.md).

| id | weight | score | evidence |
|---|---:|---:|---|
| Q01 | 3 | 2 | Root `README.md` (`nid-league`): goal, Mac = mirror only, `pippi` `~/nf-p/{pau86,code_pau,venv}`, points to `PLAN_SELFPLAY.md`, `docs/STATE.md`, `state/mail/`. |
| Q02 | 3 | 2 | `AGENTS.md`: farm ops, no Mac train, I1–I4 hold, `docs/PROTOCOL.md`, VNC tunnel. |
| Q03 | 2 | 2 | `state/mail/mission_status.txt` `updated=2026-12-11T17:50Z`: current `nid-league` stage `S1`, S-1/S0 PASS, I1–I4/S-1..S4 status, `pippi` `:88` pid `3414651`, VNC tunnel. |
| Q04 | 3 | 2 | `state/plan.json` and `PLAN.md` keep `02`/`03` open (`done=false`); no false wins claimed on `05–07`/`11`/`12`. |
| Q05 | 2 | 2 | `docs/STATE.md`, `docs/PROVEN.md`, and `docs/ROOM_NAMES.md` record current Linux/S-1/S0 measurements (`NOTES.md` archived in `docs/history/`). |
| Q06 | 2 | 2 | Root `DECISIONS.md`: dated forks, pre-registered `e5b0d2f` S-1..S4 gates, S-1 PASS (`5564d21`), S0 PASS (`a61bff4`). |
| Q07 | 1 | 2 | Root `LIMITATIONS.md`: accepted standing + open limits (pre-Dec-6 resolved archived). |
| Q08 | 2 | 2 | `find . -name '._*' \| wc -l` = `0`; `.gitignore` excludes `._*` and `**/._*`. |
| Q09 | 3 | 1 | `state/claims.jsonl` (`197` rows) + `28` `state/_claim_*.sh`; S-1 (`5564d21`) & S0 (`a61bff4`) each pass `5/5` `--reuse --fault` `rc=2` re-run by critic, while S1–S3 live runs and `claims.jsonl` rows are pending. |
| Q10 | 2 | 1 | `results/figures/` holds `6` pre-league PNGs; no `nid-league` S1–S3 training figures yet. |
| Q11 | 2 | 2 | Single entry story (`README.md` + `docs/README.md` + `PLAN_SELFPLAY.md`); `45` superseded docs archived in `docs/history/INDEX.md`. |
| Q12 | 3 | 1 | S-1 PASS (`5564d21`) & S0 PASS (`a61bff4`); S1 (`reset.py` 50-reset gate) cleared to run; S2/S3 (`roll.py`) pending S1 + pre-S2 `roll.py`/facing fixes. |
| Q13 | 1 | 1 | `PLAN.md` matches `state/plan.json` (`3/24`), though `tools/plan.py` referenced by `PLAN.md` is absent from root `tools/`. |
| Q14 | 1 | 2 | `.gitignore` excludes `.venv/`, `*.pt`/`*.pth`/`ckpt*`, `__pycache__/`, `*.pyc`, `logs/`, `._*`. |
| Q15 | 2 | 2 | Cold open of `README.md` + `state/mail/mission_status.txt` + `docs/STATE.md` answers goal, `pippi` vs Mac, stage `S1`, and next checks in `< 2 min`. |
| Q16 | 2 | 2 | Active `nid-league` modules under `code_pau/league/` (`7` files `<= 300` L) and `code_pau/tools/`; `65` dead pre-league scripts moved to `code_pau/tools/archive/`. |
| Q17 | 1 | 2 | Superseded docs archived in `docs/history/`; `code_pau/docs/` marked upstream `origin/main`. |
| Q18 | 1 | 2 | `TRIED.md` added (active S-1..S4 + retired/superseded paths with verdicts and evidence) alongside `DECISIONS.md` + `LIMITATIONS.md`; `docs/PROTOCOL_GAPS.md` §1 updated. |

**Weighted sum:** **63 / 72** (weighted mean **1.75**). **Status:** `Q03` (`0 -> 2`) and `Q18` (`1 -> 2`) cleared; **HOLD** on live `pippi` S1–S3 runs (`Q09 = 1`, `Q12 = 1`).

## Remaining top fixes

1. **Q09 / Q12 (live `pippi` S1–S3 gates):** run S1 `reset.py` 50-reset suite (`10x5` states + `5/5` planted faults), apply pre-S2 `roll.py`/facing fixes (`type 74 +0xD8`, `TimedFrameStream` 60 Hz flags, `cd6d70d` `LeagueRunner` wiring), run S2 50-match baseline & S3 league, then record `claims.jsonl` rows + `results/figures/` plots (`Q10`).
2. **Q13 (`PLAN.md` / `state/plan.json`):** reconcile `PLAN.md`'s missing `tools/plan.py` pointer (`6` `done=true` in `state/plan.json` vs `3/24` in `PLAN.md`) when retiring pre-league milestones.
