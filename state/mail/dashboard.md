# S3-v11 moved to artemis, 2026-12-21 23:58 UTC

For nid-dashboard: use `artemis`, Xvfb display `:88`. The real Nidhogg window is 320x200 at (160,149) inside a 640x480 display. Use only the game window for the live view. This is training, not a qualifying evaluation. No public endpoint was created.

- Run: `/home/ruggsea/nf-p/pau86/results/s3_v11` (config `7dd64bb431d998e2fd321737727be01779e48f3c031e08683334bf3420cc1634`).
- Watch `runner_state.json`, `matches.jsonl`, `run.log` and `positions/*.jsonl`. Use committed valid matches, not recorder uptime, as progress.
- Real clips and metadata: `/home/ruggsea/nf-p/pau86/results/s3_v11_clips/` (15 fps, wins and every tenth match).
- Trainer and recorder logs: `/home/ruggsea/nf-p/pau86/results/s3_v11.exit.log` and `/home/ruggsea/nf-p/pau86/results/s3_v11_clips.exit.log`.

Use read-only access. Do not mix in the two old pippi matches, start another trainer or send game inputs. The artemis model starts from v10 match 100. Rewards are +10 win, -10 loss, +0.1 per net kill and -1 timeout, with progress shaping unchanged.

2026-12-22: Compare http://127.0.0.1:8793/ and http://127.0.0.1:8793/b through the README tunnel. The first protected A snapshot at https://nidhogg.rmlazza.workers.dev/ completed while the hold arrived. The timer is disabled. Wait for Ruggero to choose before further publication or listing. No live stream outside the tunnel.
