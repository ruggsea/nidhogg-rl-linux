# Baseline runs on artemis, 2026-12-22

Reload from byte zero. All four runs restarted at 02:24:22 UTC with the corrected death counter. Show a run and its clips only if `run_config.json` has `valid: true`. Missing or false means hidden. The four active configs carry `check_commit: 3594c625a62b64a33f1a80b7d23a86debc031ea0`. Exclude all archives. `room_events` gives room names and times; `deaths_by_slot` separates combat and falls. Displays :88 and :89 serve death costs 0.05 start 0, :90 and :91 start 1. Displays :92 and :93 serve death free start 0, :94 and :95 start 1. Only a committed pair counts. Both v11 attempts stopped.

Use these labels in the Baseline group at the top of the filter and table:

- `base-death-cost`: Baseline: death costs 0.05
- `base-death-free`: Baseline: death free

Both get +1 for a win, -1 for a loss or timeout, +0.05 per kill and the same reward for forward progress. Only the cost of a death differs.

Read `/home/ruggsea/nf-p/pau86/results/<option>-s<random_start>/` on artemis. Each option has starts 0 and 1. Read `matches.jsonl` only through the byte offset in `runner_state.json` under `offsets`. Each row has `run_name`, `option`, `random_start`, `game_instance`, `match_number`, `outcome`, `kills`, `deaths` and `return`. Clips belong to `game-<game_instance>/clips/` within that run. Use the option, start, game and match number together. Exclude `.pending` and `eval_clips` from training. Read both parts of each clip only after the JSON appears. Training does not count towards qualification.

Collapse v3 through v11 under “Earlier runs (before the position fix)”. Keep `s3_v11_try1` (12 matches and clip 10) separate from `s3_v11` (no completed matches). The label groups earlier experiments; v11 already tried the position checks. Keep historical paths intact. Never show a bare version number as the only label. Later runs use “Baseline + <change>”.

2026-12-22: Compare http://127.0.0.1:8793/ and http://127.0.0.1:8793/b through the README tunnel. The first protected A snapshot at https://nidhogg.rmlazza.workers.dev/ completed while the hold arrived. The timer is disabled. Wait for Ruggero to choose before further publication or listing. No live stream outside the tunnel.
