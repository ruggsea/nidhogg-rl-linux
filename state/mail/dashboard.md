# Baseline runs on artemis, 2026-12-22

Reload from byte zero. All four runs restarted at 15:49:13 UTC with the crossing repair. Ignore archive-crossing-c2fd4bf and reload all four current files from the start. Show a run and its clips only if `run_config.json` has `valid: true`. Missing or false means hidden. The four active configs carry `check_commit: 9320d30fb75abbf1a3223e8bd0a163ce2894f2db`. Exclude all archives. `room_events` gives room names and times; `deaths_by_slot` separates combat and falls. Displays :88 and :89 serve death costs 0.05 start 0, :90 and :91 start 1. Displays :92 and :93 serve death free start 0, :94 and :95 start 1. Only a committed pair counts. Both v11 attempts stopped.

Use these labels in the Baseline group at the top of the filter and table:

- `base-death-cost`: Baseline: death costs 0.05
- `base-death-free`: Baseline: death free

Both get +1 for a win, -1 for a loss or timeout, +0.05 per kill and the same reward for forward progress. Only the cost of a death differs.

Read `/home/ruggsea/nf-p/pau86/results/<option>-s<random_start>/` on artemis. Each option has starts 0 and 1. Read `matches.jsonl` only through the byte offset in `runner_state.json` under `offsets`. Each row has `run_name`, `option`, `random_start`, `game_instance`, `match_number`, `outcome`, `kills`, `deaths` and `return`. Clips belong to `game-<game_instance>/clips/` within that run. Use the option, start, game and match number together. Exclude `.pending` and `eval_clips` from training. Read both parts of each clip only after the JSON appears. Training does not count towards qualification.

Collapse v3 through v10 under “Earlier runs (before the position fix)”. Hide both v11 attempts and invalid archives. Keep historical paths intact. Never show a bare version number as the only label. Later runs use “Baseline + <change>”.

After all four runs reach 1,000, the training team will test parallel game capacity separately. Keep those matches out of the training plots. When the result is available, show the last stable game count per learner, matches per hour and what stopped the increase. See D-2026-12-22-parallel-stress.
