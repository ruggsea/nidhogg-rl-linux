# S3-v11 restarted on artemis, 2026-12-22 00:23 UTC

Reload from byte zero. The first 12 matches and clip 10 are archived in `s3_v11_try1` and `s3_v11_try1_clips`. Do not count them in the corrected run. Show recorded kills per valid match and timeouts in the latest 100 valid matches, with the actual count until 100.

For nid-dashboard: use `artemis`, Xvfb display `:88`. The real Nidhogg window is 320x200 at (160,149) inside a 640x480 display. Use only the game window for the live view. This is training, not a qualifying evaluation. No public endpoint was created.

- Run: `/home/ruggsea/nf-p/pau86/results/s3_v11` (config `3e41ba977fabb15088860a99f401cb00999c880f32b2bedcb1c524e4b540d393`).
- Watch `runner_state.json`, `matches.jsonl`, `run.log` and `positions/*.jsonl`. Use committed valid matches, not recorder uptime, as progress.
- Real clips and metadata: `/home/ruggsea/nf-p/pau86/results/s3_v11_clips/` (15 fps, wins and every tenth match).
- Trainer and recorder logs: `/home/ruggsea/nf-p/pau86/results/s3_v11.exit.log` and `/home/ruggsea/nf-p/pau86/results/s3_v11_clips.exit.log`.

Use read-only access. Do not mix in the two old pippi matches, start another trainer or send game inputs. The artemis model starts from v10 match 100. Rewards are +10 win, -1 loss, +0.1 per net kill and -1 timeout, with progress shaping unchanged.
