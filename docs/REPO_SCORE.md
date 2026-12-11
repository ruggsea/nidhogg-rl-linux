# Repo score — 2026-12-11T15:40Z (`nid-league`)

Refreshed against [`docs/REPO_QUALITY.md`](REPO_QUALITY.md) at `75d51c3` (S-1 passed on `pippi`; all 7 `code_pau/league/*.py` modules `<= 300` lines; `42/42` offline tests pass; live S0–S3 runs pending `idealab-login` / `pippi` SSH recovery). Prior pre-league snapshot (`2026-11-26T19:04Z`) archived verbatim at [`docs/history/REPO_SCORE-2026-11-26.md`](history/REPO_SCORE-2026-11-26.md).

| id | weight | score | evidence |
|---|---:|---:|---|
| Q01 | 3 | 2 | Root `README.md` (`nid-league`): goal, Mac = mirror only, `pippi` `~/nf-p/{pau86,code_pau,venv}`, points to `PLAN_SELFPLAY.md`, `docs/STATE.md`, `state/mail/`. |
| Q02 | 3 | 2 | `AGENTS.md`: farm ops, no Mac train, I1–I4 hold, `docs/PROTOCOL.md`, VNC tunnel. |
| Q03 | 2 | 0 | `state/mail/mission_status.txt` `updated=2026-12-07T12:42Z` (predates `nid-league` S-1 pass / S0); active state lives in `docs/STATE.md` top block. |
| Q04 | 3 | 2 | `state/plan.json` and `PLAN.md` keep `02`/`03` open (`done=false`); no false wins claimed on `05–07`/`11`/`12`. |
| Q05 | 2 | 2 | `docs/STATE.md`, `docs/PROVEN.md`, and `docs/ROOM_NAMES.md` record current Linux/S-1 measurements (`NOTES.md` archived in `docs/history/`). |
| Q06 | 2 | 2 | Root `DECISIONS.md`: dated forks, pre-registered `e5b0d2f` S-1..S4 gates, `2f3b3a3`/`1a030a4` locks (pre-Dec-6 archived). |
| Q07 | 1 | 2 | Root `LIMITATIONS.md`: accepted standing + open limits (pre-Dec-6 resolved archived). |
| Q08 | 2 | 2 | `find . -name '._*' \| wc -l` = `0`; `.gitignore` excludes `._*` and `**/._*`. |
| Q09 | 3 | 1 | `state/claims.jsonl` (`197` rows) + `28` `state/_claim_*.sh` scripts; S-1 (`5564d21`) re-run with `5/5` planted faults `rc=2`, while S0–S3 modules have offline tests only (`42/42`) until `pippi` SSH recovers. |
| Q10 | 2 | 1 | `results/figures/` holds `6` pre-league PNGs; no `nid-league` S0–S3 training figures yet. |
| Q11 | 2 | 2 | Single entry story (`README.md` + `docs/README.md` + `PLAN_SELFPLAY.md`); `45` superseded docs archived in `docs/history/INDEX.md`. |
| Q12 | 3 | 1 | S-1 PASS (`5564d21`); S0 (`s0_measure.py`), S1 (`reset.py`), S2/S3 (`slots.py`, `league.py`, `metrics.py`, `agent.py`, `roll.py`) blocked on `pippi` SSH (`bastion=down`). |
| Q13 | 1 | 1 | `PLAN.md` matches `state/plan.json` (`3/24`), though `tools/plan.py` referenced by `PLAN.md` is absent from root `tools/`. |
| Q14 | 1 | 2 | `.gitignore` excludes `.venv/`, `*.pt`/`*.pth`/`ckpt*`, `__pycache__/`, `*.pyc`, `logs/`, `._*`. |
| Q15 | 2 | 2 | Cold open of `README.md` + `docs/README.md` + `docs/STATE.md` answers goal, `pippi` vs Mac, stage `S0`, and next checks in `< 2 min`. |
| Q16 | 2 | 2 | Active `nid-league` modules under `code_pau/league/` (`7` files `<= 300` L) and `code_pau/tools/`; `65` dead pre-league scripts moved to `code_pau/tools/archive/`. |
| Q17 | 1 | 2 | Superseded docs archived in `docs/history/`; `code_pau/docs/` marked upstream `origin/main`. |
| Q18 | 1 | 1 | Failed/cut approaches greppable in `DECISIONS.md` + `LIMITATIONS.md` + `docs/history/`; `TRIED.md` absent per `docs/PROTOCOL_GAPS.md` §1. |

**Weighted sum:** **58 / 72** (weighted mean **1.61**). **Status:** **HOLD** on `Q03 = 0` (stale `state/mail/mission_status.txt`) and live `pippi` S0–S3 runs (`Q09 = 1`, `Q12 = 1`).

## Remaining top fixes

1. **Q03 (`mission_status.txt`):** refresh `state/mail/mission_status.txt` for `nid-league` (S-1 PASS, S0–S3 offline tests `42/42`, `bastion=down`) or retire its `README`/`AGENTS` pointer if `docs/STATE.md` replaces it.
2. **Q09 / Q12 (live `pippi` gates):** once `idealab-login` / `pippi` SSH recovers, run `s0_measure.py` (S0), `reset.py` 50-reset suite (S1), and `roll.py` 50-match baseline (S2), then record `claims.jsonl` rows + `results/figures/` plots (Q10).
3. **Q13 / Q18:** reconcile `PLAN.md`'s `tools/plan.py` pointer and `docs/PROTOCOL_GAPS.md` §1 (`TRIED.md`) when convenient.
