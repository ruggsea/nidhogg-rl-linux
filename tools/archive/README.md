# `tools/archive/` — retired pre-league root scripts

5 dead pre-league scripts (`740` lines total) moved verbatim from `tools/` on 2026-12-11 after verifying zero callers and zero active-tree references:

## Batch 1 (`4a7df35`, 3 files, `502` lines) — zero callers/active references anywhere

| file | lines | sha256 | origin / why retired |
|---|---:|---|---|
| `supervise.py` | 176 | `fb3365b5e79d543d0982e03ee63ed61c4ae6292ab438f329344ddac853e4e2d5` | 2026-11-10 (`17d8e72`) `artemis` `tmux`/`loop/supervise.log` pool watchdog; zero references anywhere in the repo |
| `score_finder.py` | 206 | `8e945e95019c9c78a6265fc6e332d0746c33e22744780ff4b52342b8261d6851` | 2026-11-10 (`441c69b`) `~/pau-tree` / `0xd412000` differential score probe; zero active references (`docs/history/` only) |
| `fitness_rederive.py` | 120 | `581695adb15f1a1a85dc55ebc4a5bc6e3e3df21347433b8b0322e34ff1e7818f` | 2026-12-05 (`37855a5`) `train_win.py` `arrays.jsonl` fitness check; zero active references (`docs/history/LIMITATIONS-2026-12-05-and-earlier.md` only) |

## Batch 2 (2 files, `238` lines) — zero callers, zero `code_pau/`/`claims.jsonl`/`loop/`/active-doc references

| file | lines | sha256 | origin / why retired |
|---|---:|---|---|
| `dead_runs.py` | 49 | `be387ae6d8171ccb49234260326096a3513e1333a68e07b2e9b327fd09860900` | 2026-11-30 (`b666297`) `results/runs/` inventory script; zero callers, only cited in pre-league `state/CLEANUP_DEAD_RUNS.md:3` |
| `critic_judge.py` | 189 | `9a5b1cdd58018cffd0e8c1b97f75b999b32caed2648204cea2109c375ebbd482` | 2026-12-01 (`8fc3424`) R2 attempt-verdict helper; zero callers, only cited in pre-league `docs/reviews/R2-attempt3b-audit-20261201.md:24` and `docs/history/` |

Kept in `tools/` (`17` `.py` files): upstream/core (`check_env.py`, `claim.py`, `doctor.py`, `export_session.py`, `plan.py`), `code_pau/`/`claims.jsonl`/active-doc cited (`round_reward.py`, `drawn_reads_guard.py`, `cycle_report.py`, `game_linux.py`, `game_rounds_forfeit.py`, `nidmem_room.py`, `plan02_room_watch.py`, `plan03_live_fit.py`), and `loop/`/`code_pau/docs/`/`state/claims.jsonl`-referenced (`pr_update.py`, `milestones.py`, `verified.py`, `workers.py`).

Nothing was deleted; recover any file with `git mv`.
