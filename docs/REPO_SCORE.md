# Repo score — 2026-12-16T23:23Z (`nid-league`)

Refreshed against [`docs/REPO_QUALITY.md`](REPO_QUALITY.md) at `e54dd99` + S2 PASS (S-1 passed `5564d21`; S0 passed `a61bff4`; S1 passed `ea6c605`; S2 passed `s2_v8` `e54dd99`; `Q03`/`Q13`/`Q18` cleared; all 7 `code_pau/league/*.py` modules `<= 300` lines; `100/100` offline tests pass on Mac). Prior pre-league snapshot (`2026-11-26T19:04Z`) archived verbatim at [`docs/history/REPO_SCORE-2026-11-26.md`](history/REPO_SCORE-2026-11-26.md).

| id | weight | score | evidence |
|---|---:|---:|---|
| Q01 | 3 | 2 | Root `README.md` (`nid-league`): goal, Mac = mirror only, `pippi` `~/nf-p/{pau86,code_pau,venv}`, points to `PLAN_SELFPLAY.md`, `docs/STATE.md`, `state/mail/`. |
| Q02 | 3 | 2 | `AGENTS.md`: farm ops, no Mac train, I1–I4 hold, `docs/PROTOCOL.md`, VNC tunnel. |
| Q03 | 2 | 2 | `state/mail/mission_status.txt` `updated=2026-12-16T23:23Z`: current `nid-league` stage `S3`, S-1/S0/S1/S2 PASS, I1–I4/S-1..S4 status, `pippi` `:88` pid `3491638`, VNC tunnel. |
| Q04 | 3 | 2 | `state/plan.json` and `PLAN.md` keep `02`/`03` open (`done=false`); no false wins claimed on `05–07`/`11`/`12`. |
| Q05 | 2 | 2 | `docs/STATE.md`, `docs/PROVEN.md`, and `docs/ROOM_NAMES.md` record current Linux/S-1/S0 measurements (`NOTES.md` archived in `docs/history/`). |
| Q06 | 2 | 2 | Root `DECISIONS.md`: dated forks, pre-registered `e5b0d2f` S-1..S4 gates, S-1 PASS (`5564d21`), S0 PASS (`a61bff4`), S1 PASS (`ea6c605`), S2 PASS (`s2_v8`, `2026-12-16T23:23Z`). |
| Q07 | 1 | 2 | Root `LIMITATIONS.md`: accepted standing + open limits (pre-Dec-6 resolved archived). |
| Q08 | 2 | 2 | `find . -name '._*' \| wc -l` = `0`; `.gitignore` excludes `._*` and `**/._*`. |
| Q09 | 3 | 1 | `state/claims.jsonl` (`197` rows) + `28` `state/_claim_*.sh`; S-1 (`5564d21` `5/5`), S0 (`a61bff4` `5/5`), S1 (`ea6c605` `7/7`), and S2 live (`s2_v8`: `--reuse rc=0`, `6/6 --fault rc=2`, `PASS=true`) verified by critic; `nid-league` `claims.jsonl` rows and S3 live remain pending. |
| Q10 | 2 | 1 | `results/figures/` holds `6` pre-league PNGs; no `nid-league` S1–S3 training figures yet. |
| Q11 | 2 | 2 | Single entry story (`README.md` + `docs/README.md` + `PLAN_SELFPLAY.md`); `45` superseded docs archived in `docs/history/INDEX.md`. |
| Q12 | 3 | 1 | S-1 PASS (`5564d21`), S0 PASS (`a61bff4`), S1 PASS (`ea6c605`), S2 PASS (`s2_v8`, `e54dd99`, 50/50 all 7 gates true); S3 league pending six pre-code rulings + anchor baseline `N_baseline >= 50`. |
| Q13 | 1 | 2 | `tools/plan.py` (`show`/`next`/`render`/`done`/`block`) restored; `PLAN.md` (`9/25`) rendered directly from `state/plan.json` (keeping `02`/`03` open and `05–07`/`11`/`12` `pending I1-I4`). |
| Q14 | 1 | 2 | `.gitignore` excludes `.venv/`, `*.pt`/`*.pth`/`ckpt*`, `__pycache__/`, `*.pyc`, `logs/`, `._*`. |
| Q15 | 2 | 2 | Cold open of `README.md` + `state/mail/mission_status.txt` + `docs/STATE.md` answers goal, `pippi` vs Mac, stage `S3`, and next checks in `< 2 min`. |
| Q16 | 2 | 2 | Active `nid-league` modules under `code_pau/league/` (`7` files `<= 300` L) and `code_pau/tools/`; `65` dead scripts moved to `code_pau/tools/archive/` and `9` dead root scripts moved to `tools/archive/`. |
| Q17 | 1 | 2 | Superseded docs archived in `docs/history/`; `code_pau/docs/` marked upstream `origin/main`. |
| Q18 | 1 | 2 | `TRIED.md` added (active S-1..S4 + retired/superseded paths with verdicts and evidence) alongside `DECISIONS.md` + `LIMITATIONS.md`; `docs/PROTOCOL_GAPS.md` §1 updated. |

**Weighted sum:** **64 / 72** (weighted mean **1.78**). **Status:** `Q03`, `Q13`, `Q18` cleared; S-1, S0, S1, and S2 passed; **HOLD** on S3 live league (`DECISIONS.md` `2026-12-15T19:04Z` six pre-code rulings + anchor baseline) and `nid-league` `claims.jsonl` rows (`Q09 = 1`, `Q12 = 1`).

## Remaining top fixes

1. **Q09 / Q12 (live `pippi` S3 gate):** record the six S3 pre-code rulings + run the anchor-only `N_baseline >= 50` block, implement/audit the S3 league (`DoubleDQN`), then record `nid-league` `claims.jsonl` rows + `results/figures/` plots (`Q10`). S2 PASS (`s2_v8`) is complete.
