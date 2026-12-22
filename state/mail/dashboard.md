# Baseline runs on artemis, 2026-12-22

The new runs are in preparation. Both v11 attempts stopped. Do not use display :88 as evidence that training is live.

Use these labels in the Baseline group at the top of the filter and table:

- `base-death-cost`: Baseline: death costs 0.05
- `base-death-free`: Baseline: death free

Both get +1 for a win, -1 for a loss or timeout, +0.05 per kill and the same reward for forward progress. Only the cost of a death differs.

Read `/home/ruggsea/nf-p/pau86/results/<option>-s<random_start>/` on artemis. Each option has starts 0 and 1. Read `matches.jsonl` only through the byte offset in `runner_state.json` under `offsets`. Each row has `run_name`, `option`, `random_start`, `game_instance`, `match_number`, `outcome`, `kills`, `deaths` and `return`. Clips belong to `game-<game_instance>/clips/` within that run. Use the option, start, game and match number together. Training does not count towards qualification.

Collapse v3 through v11 under “Earlier runs (before the position fix)”. Keep `s3_v11_try1` (12 matches and clip 10) separate from `s3_v11` (no completed matches). The label groups earlier experiments; v11 already tried the position checks. Keep historical paths intact. Never show a bare version number as the only label. Later runs use “Baseline + <change>”.

2026-12-22: Compare http://127.0.0.1:8793/ and http://127.0.0.1:8793/b through the README tunnel. The first protected A snapshot at https://nidhogg.rmlazza.workers.dev/ completed while the hold arrived. The timer is disabled. Wait for Ruggero to choose before further publication or listing. No live stream outside the tunnel.
