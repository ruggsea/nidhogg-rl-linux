# `tools/archive/` — retired pre-league root scripts

3 dead pre-league scripts (`502` lines total) moved verbatim from `tools/` on 2026-12-11 after verifying zero callers and zero active-tree references:

| file | lines | sha256 | origin / why retired |
|---|---:|---|---|
| `supervise.py` | 176 | `fb3365b5e79d543d0982e03ee63ed61c4ae6292ab438f329344ddac853e4e2d5` | 2026-11-10 (`17d8e72`) `artemis` `tmux`/`loop/supervise.log` pool watchdog; zero references anywhere in the repo |
| `score_finder.py` | 206 | `8e945e95019c9c78a6265fc6e332d0746c33e22744780ff4b52342b8261d6851` | 2026-11-10 (`441c69b`) `~/pau-tree` / `0xd412000` differential score probe; zero active references (`docs/history/` only) |
| `fitness_rederive.py` | 120 | `581695adb15f1a1a85dc55ebc4a5bc6e3e3df21347433b8b0322e34ff1e7818f` | 2026-12-05 (`37855a5`) `train_win.py` `arrays.jsonl` fitness check; zero active references (`docs/history/LIMITATIONS-2026-12-05-and-earlier.md` only) |

Kept in `tools/` (`19` `.py` files): active/upstream/claim-cited (`check_env.py`, `claim.py`, `doctor.py`, `export_session.py`, `plan.py`, `round_reward.py`, `drawn_reads_guard.py`, `critic_judge.py`, `cycle_report.py`, `dead_runs.py`, `game_linux.py`, `game_rounds_forfeit.py`, `nidmem_room.py`, `plan02_room_watch.py`, `plan03_live_fit.py`) and Nov 10 `loop/`/`code_pau/docs/`/`state/claims.jsonl`-referenced scripts (`pr_update.py`, `milestones.py`, `verified.py`, `workers.py`).

Nothing was deleted; recover any file with `git mv`.
