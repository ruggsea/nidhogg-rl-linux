# Repo score — 2026-12-18T15:01Z (`nid-league`)

Refreshed against [`docs/REPO_QUALITY.md`](REPO_QUALITY.md) at `8384b78` (`s3_v5` live on `pippi`: S-1 passed `5564d21`; S0 passed `a61bff4`; S1 passed `ea6c605`; S2 passed `s2_v8` `e54dd99`; `s3_baseline_v2` accepted `666aa9aa...`; all 8 `code_pau/league/*.py` source modules `<= 300` lines; `129/129` offline tests + `14/14` claim-health tests pass on Mac). Prior pre-league snapshot (`2026-11-26T19:04Z`) archived verbatim at [`docs/history/REPO_SCORE-2026-11-26.md`](history/REPO_SCORE-2026-11-26.md).

| id | weight | score | evidence |
|---|---:|---:|---|
| Q01 | 3 | 2 | Root `README.md` (`nid-league`): goal, Mac = mirror only, `pippi` `~/nf-p/{pau86,code_pau,venv}`, points to `PLAN_SELFPLAY.md`, `docs/STATE.md`, `state/mail/`. |
| Q02 | 3 | 2 | `AGENTS.md`: farm ops, no Mac train, I1–I4 hold, `docs/PROTOCOL.md`, VNC tunnel. |
| Q03 | 2 | 2 | `state/mail/mission_status.txt` `updated=2026-12-18T12:40Z`: current `nid-league` stage `S3-v5` running live (`pippi` `:88`, wrapper `3303011` / python `3303013`), S-1..S2 PASS, VNC tunnel. |
| Q04 | 3 | 2 | `state/plan.json` and `PLAN.md` keep `02`/`03` open (`done=false`); no false wins claimed on `05–07`/`11`/`12`. |
| Q05 | 2 | 2 | `docs/STATE.md`, `docs/PROVEN.md`, and `docs/ROOM_NAMES.md` record current Linux/S-1/S0 measurements (`NOTES.md` archived in `docs/history/`). |
| Q06 | 2 | 2 | Root `DECISIONS.md`: dated forks, `e5b0d2f` S-1..S4 gates, S-1..S2 PASS, S3 six rulings (`2026-12-16T23:44Z`), `s3_baseline_v2` accepted, `s3..s3_v4` diagnostic verdicts, `s3_v5` registration/audit (`2a99038`). |
| Q07 | 1 | 2 | Root `LIMITATIONS.md`: accepted standing + open limits (pre-Dec-6 resolved archived). |
| Q08 | 2 | 2 | `find . -name '._*' \| wc -l` = `0`; `.gitignore` excludes `._*` and `**/._*`. |
| Q09 | 3 | 1 | `state/claims.jsonl` (`197` rows) + `28` `state/_claim_*.sh`; S-1 (`5564d21` `5/5`), S0 (`a61bff4` `5/5`), S1 (`ea6c605` `7/7`), and S2 live (`s2_v8`: `--reuse rc=0`, `6/6 --fault rc=2`, `PASS=true`) verified by critic; `nid-league` `claims.jsonl` rows and S3 live remain pending. |
| Q10 | 2 | 1 | `results/figures/` holds `6` pre-league PNGs; no `nid-league` S1–S3 training figures yet. |
| Q11 | 2 | 2 | Single entry story (`README.md` + `docs/README.md` + `PLAN_SELFPLAY.md` synced to `S3`); `45` superseded docs archived in `docs/history/INDEX.md`. |
| Q12 | 3 | 1 | S-1..S2 PASS (`s2_v8`), `s3_baseline_v2` accepted (`666aa9aa...`, `50/50`); S3 live league (`s3_v5`, `25eb0d6`) running toward valid-100 / 1,000-match gate. |
| Q13 | 1 | 2 | `tools/plan.py` (`show`/`next`/`render`/`done`/`block`) restored; `PLAN.md` (`9/25`) rendered directly from `state/plan.json` (keeping `02`/`03` open and `05–07`/`11`/`12` `pending I1-I4`). |
| Q14 | 1 | 2 | `.gitignore` excludes `.venv/`, `*.pt`/`*.pth`/`ckpt*`, `__pycache__/`, `*.pyc`, `logs/`, `._*`. |
| Q15 | 2 | 2 | Cold open of `README.md` + `state/mail/mission_status.txt` + `docs/STATE.md` answers goal, `pippi` vs Mac, stage `S3`, and next checks in `< 2 min`. |
| Q16 | 2 | 2 | Active `nid-league` modules under `code_pau/league/` (`8` source files `<= 300` L) and `code_pau/tools/` (incl. `s3_baseline.py`); `62` archived `.py` scripts in `code_pau/tools/archive/`, `10` in `tools/archive/`. |
| Q17 | 1 | 2 | Superseded docs archived in `docs/history/`; `code_pau/docs/` marked upstream `origin/main`. |
| Q18 | 1 | 2 | `TRIED.md` added (active S-1..S4 + retired/superseded paths with verdicts and evidence) alongside `DECISIONS.md` + `LIMITATIONS.md`; `docs/PROTOCOL_GAPS.md` §1 updated. |

**Weighted sum:** **64 / 72** (weighted mean **1.78**). **Status:** S-1, S0, S1, S2, and `s3_baseline_v2` passed; `s3_v5` running live on `pippi`; `Q09 = 1`, `Q10 = 1`, `Q12 = 1` remain open pending S3 completion, `nid-league` `claims.jsonl` rows, and S3 figures.

## Remaining top fixes

1. **Q09 / Q10 / Q12 (live `pippi` S3 gate):** grade `s3_v5` at valid-100 / 250 / completion (`25eb0d6`), then record `nid-league` `claims.jsonl` rows (`Q09`) and `results/figures/` plots (`Q10`).
