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

## Batch 4 (18 files, `2,675` lines) — zero-caller pre-league root/state scripts & duplicate root tool

Verified zero active callers/imports across `code_pau/`, `docs/`, `state/`, `scripts/`, `tools/`, `bin/`, `loop/`, `*.py`, `*.sh`, `state/claims.jsonl`, `DECISIONS.md`, `LIMITATIONS.md` (excluding `docs/history/`):

| file | lines | sha256 | why retired |
|---|---:|---|---|
| `export_session.py` (root `tools/` duplicate) | 89 | `6d9a46b50709c8de413061fdf105cb0c5b9efd371c5f5657f47e3265e2031d91` | byte-identical duplicate of upstream `code_pau/tools/export_session.py`; zero callers |
| `root_scripts/findstate.py` | 150 | `60c43b27a7690f96066d0c0d9b7c27f4a3e70cf9169f0d7e4c82fbb2dc9bc706` | Mac-era memory hunt; byte-identical copy in `legacy/superseded/findstate.py`; zero active callers |
| `root_scripts/hunt_live.py` | 159 | `85ed7630b25b81b54ae82b1b76f3f62ea80b2f5854b36740ff823b7dc4c19269` | Mac-era hunt; byte-identical copy in `legacy/superseded/hunt_live.py`; zero active callers |
| `root_scripts/hunt_paused.py` | 134 | `92a60cc1ecec0f13ca8d8156c40c65ba4928e980522ddfd2d5ef0c24325e3929` | Mac-era hunt; byte-identical copy in `legacy/superseded/hunt_paused.py`; zero active callers |
| `root_scripts/pokehunt.py` | 147 | `0b922c8ebabf4388bf1545139a5d0a901fb62ec61b8cb4025f48eca19caf4907` | Mac-era hunt helper; byte-identical copy in `legacy/superseded/pokehunt.py`; zero active callers |
| `root_scripts/plot_progress.py` | 77 | `315d6edd31f6b04353930dc91f76c45a8f690d90f7c0d2f449ad7538e62e5f06` | Mac-era trainer plot; byte-identical copy in `legacy/superseded/plot_progress.py`; zero active callers |
| `root_scripts/video_build.py` | 313 | `cf32a7410d2d3b5a0762102de41f87392be59662147ad6100e61900d7a75fd35` | Mac-era demo video builder; byte-identical copy in `legacy/macos_era/video_build.py`; zero active callers |
| `root_scripts/video_tmstyle.py` | 287 | `70284989af78712d5ae8c8727f53a152295fc53d7f4ff3625df41ff680b92a0b` | Mac-era video style helper; byte-identical copy in `legacy/macos_era/video_tmstyle.py`; zero active callers |
| `root_scripts/agent_play.py` | 140 | `99c8d154751ef44698e26c5943e6444a6a1a061517e108543af58a7d3c1182db` | Mac-era GA demo entry; zero active callers (kept root `agent.py`/`nav.py` for protected `train_state.py:350,816` imports) |
| `state_scripts/_patch_align_gates.py` | 52 | `33d0bb71c4f8d98e555e55421d5881ea7bbdad09e19c9e419c42720645748874` | Nov 27 one-off patch; zero callers |
| `state_scripts/_patch_bind_fix.py` | 217 | `a9ae2a9019c7f135558fb61da54e888e689a912d8d77a4d2b561376f64b9f00e` | Nov 27 one-off patch; zero callers |
| `state_scripts/_patch_dosefix_v5l.py` | 228 | `63f2397abb28d06843b5ce260da8ff05dea8bdb4f3e34e5543ce8dd9031c99bf` | Nov 27 one-off patch (`v5l`); zero callers |
| `state_scripts/_patch_dosefix_v5m.py` | 207 | `d544e693bcbbd722a44a828f9896f1ba6055792525745d709b6462445da2da0f` | Nov 27 one-off patch (`v5m`); zero callers |
| `state_scripts/_patch_dosefix_v5n.py` | 108 | `846621c9669674d4aebec5c812285230378bebf278bf406f2d21ce9553863b35` | Nov 27 one-off patch (`v5n`); zero callers |
| `state_scripts/_patch_dosefix_v5q.py` | 98 | `470c07de0f1e85387838fca76c50a7029fb0ff6320f6bd7520b378198871970d` | Nov 27 one-off patch (`v5q`); zero callers |
| `state_scripts/_patch_orange_park.py` | 161 | `8365af49eef6e0c5f0674ba951035d5b804179d4b79d31e5a96414ca798870c9` | Nov 27 one-off patch; zero callers |
| `state_scripts/attest_loop.py` | 61 | `47e27eadbd4524a72a2cb588597417d9bb14a628cf8d267c33ea9bb6bdf422a7` | Nov 9 attest loop; zero callers |
| `state_scripts/tally_read_pau86.py` | 136 | `f83f6d3e3a6bdb2e9ecacb3b213ada3cc580ebe09e88621843df894d189e785c` | Nov 26 tally reader; zero callers |

Kept in root `tools/` (`12` `.py` files): upstream/core (`check_env.py`, `claim.py`, `doctor.py`, `plan.py`), claim-cited (`round_reward.py`, `plan03_live_fit.py`), and active-doc/`state/`/import-chain referenced (`game_rounds_forfeit.py`, `game_linux.py`, `nidmem_room.py`, `plan02_room_watch.py`, `cycle_report.py`, `drawn_reads_guard.py`).

## Batch 5 (`1` file, `47` lines) — 2026-12-15 root-level script sweep

| file | lines | sha256 | why retired |
|---|---:|---|---|
| `root_scripts/spawn_workers.sh` | 47 | `e389dce1dc1ad2613bc7fc9f2728fbda86d73952fae25362e2b700770b09b9dc` | Nov 7 memory-hunt worker launcher (3 headless pi worktrees/farms); zero executable callers or imports anywhere active (only `nidstate.py:8` docstring, updated, and historical `docs/STATE.md` / `docs/history/NEXT_STEPS.md` prose); `code_pau/spawn_workers.sh` (canonical, different md5) stays. |

Kept at root on 2026-12-15 after the same sweep, each with a live caller/reference: `agent.py`, `nav.py`, `train_state.py` (import chain); `neuro.py`, `train_win.py` (claim/import chain and root `tools/` imports); `evaluate.py` (`tools/check_env.py` import); `summarize.py` (recorded claims `plan05`/`plan12` execute it); `play_vs_agent.sh` (`PLAN09` claim/plan names it); `nidlinux.py`, `nidstate.py` (root `tools/` import default).
