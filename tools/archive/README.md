# `tools/archive/` — retired pre-league root scripts

9 dead pre-league scripts (`1,502` lines total) moved verbatim from `tools/` on 2026-12-11 after verifying zero active callers and zero `code_pau/`/`claims.jsonl --cmd`/active-doc references:

## Batch 1 (`4a7df35`, 3 files, `502` lines) — zero callers/active references anywhere

| file | lines | sha256 | origin / why retired |
|---|---:|---|---|
| `supervise.py` | 176 | `fb3365b5e79d543d0982e03ee63ed61c4ae6292ab438f329344ddac853e4e2d5` | 2026-11-10 (`17d8e72`) `artemis` `tmux`/`loop/supervise.log` pool watchdog; zero references anywhere in the repo |
| `score_finder.py` | 206 | `8e945e95019c9c78a6265fc6e332d0746c33e22744780ff4b52342b8261d6851` | 2026-11-10 (`441c69b`) `~/pau-tree` / `0xd412000` differential score probe; zero active references (`docs/history/` only) |
| `fitness_rederive.py` | 120 | `581695adb15f1a1a85dc55ebc4a5bc6e3e3df21347433b8b0322e34ff1e7818f` | 2026-12-05 (`37855a5`) `train_win.py` `arrays.jsonl` fitness check; zero active references (`docs/history/LIMITATIONS-2026-12-05-and-earlier.md` only) |

## Batch 2 (`048251d`, 2 files, `238` lines) — zero callers, zero `code_pau/`/`claims.jsonl`/`loop/`/active-doc references

| file | lines | sha256 | origin / why retired |
|---|---:|---|---|
| `dead_runs.py` | 49 | `be387ae6d8171ccb49234260326096a3513e1333a68e07b2e9b327fd09860900` | 2026-11-30 (`b666297`) `results/runs/` inventory script; zero callers, only cited in pre-league `state/CLEANUP_DEAD_RUNS.md:3` |
| `critic_judge.py` | 189 | `9a5b1cdd58018cffd0e8c1b97f75b999b32caed2648204cea2109c375ebbd482` | 2026-12-01 (`8fc3424`) R2 attempt-verdict helper; zero callers, only cited in pre-league `docs/reviews/R2-attempt3b-audit-20261201.md:24` and `docs/history/` |

## Batch 3 (4 files, `762` lines) — retired 2026-11-10 `artemis` self-loop / PR #17 scripts

| file | lines | sha256 | origin / why retired |
|---|---:|---|---|
| `pr_update.py` | 199 | `eef2a36bed5f55026c8b02d237964eb64cc26745856f8a65654f3795911800c1` | 2026-11-10 (`2673b2c`) PR #17 auto-commenter; zero active callers (only `loop/pr_sync.sh` and `verified.py`) |
| `verified.py` | 76 | `fee9510fe5d2456a34f85caa20c1b5676e48aed172ef0e91b8e38ac1033613db` | 2026-11-10 (`441c69b`) shared round-filter helper for `pr_update.py` and `milestones.py`; zero active callers |
| `milestones.py` | 197 | `bf7789ab0f8710e2cffd448872499003f161f331a2cc74cab556c44702738a4c` | 2026-11-10 (`441c69b`) `artemis` milestone mailer; zero active callers or `--cmd`/`--falsifier` citations (`loop/check_progress*.sh`, `legacy/superseded_by_pau/MANIFEST.md`, prose `state/claims.jsonl:121`) |
| `workers.py` | 290 | `81f138f0440631e2e4527ceab43b1c4993a1f06a974277b34b6181470f501659` | 2026-11-10 (`17d8e72`) `artemis` tmux pi-pool scaler; zero active callers (`legacy/superseded_by_pau/MANIFEST.md`, preserved `code_pau/docs/PLAN_SWARM.md:93`) |

Kept in `tools/` (`13` `.py` files, all verified with active/protected/claim/doc references across `code_pau/`, `docs/`, `state/`, `code_pau/scripts/`, `results/README.md`, `DECISIONS.md`, `LIMITATIONS.md`):
* Upstream/core (`5`): `check_env.py`, `claim.py`, `doctor.py`, `export_session.py`, `plan.py`.
* Claim-cited (`2`): `round_reward.py` (`state/claims.jsonl:140`), `plan03_live_fit.py` (`state/_claim_plan03_live_fit.sh`, `docs/STATE.md:24`).
* Active docs / `state/` / transitive callers (`6`): `game_rounds_forfeit.py` (`docs/STATE.md:24,72,166`), `game_linux.py` (imported by `tools/game_rounds_forfeit.py`), `nidmem_room.py` (imported by `tools/game_{linux,rounds_forfeit}.py`, `tools/plan02_room_watch.py`, `tools/plan03_live_fit.py`, `state/_patch_bind_fix.py`, `state/i1_ready_nav.py`, cited `LIMITATIONS.md`), `plan02_room_watch.py` (`docs/STATE.md:166`, `LIMITATIONS.md:103`), `cycle_report.py` (`results/README.md:52`), `drawn_reads_guard.py` (`DECISIONS.md:705`, `LIMITATIONS.md:305`).

Nothing was deleted; recover any file with `git mv`.
