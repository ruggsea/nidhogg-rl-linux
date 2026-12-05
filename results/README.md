# `results/` — what is tracked here, and what is not

Written 2026-12-05 (cleanup item 6, `docs/STATE.md`). The rule: a run file stays tracked
**only when a filed record names it**. Everything else belongs on the farm or in history.

## The pointer for deleted debris

`docs/history/RUN_DEBRIS_20261205.md` — the one-line record of the **116 files / 5.4 MB**
removed in `47340fb`, with the criterion used and why each survivor stayed. Recover any
deleted file with:

    git show 47340fb^:<path> > <path>

## The 14 tracked `.log`/`.patch` files and the record that names each

| file | bytes | named by |
|---|---|---|
| `runs/train_id_long_20261129T162759Z/run.log` | 52,905 | its own `manifest.json` |
| `runs/train_id_long_20261129T181814Z/run.log` | 150,537 | its own `manifest.json` |
| `runs/archive-2026-11-08-night/pau_train44.log` | 111,268 | `episodes.jsonl` field `source` (47 rows) |
| `runs/archive-2026-11-08-night/pau_train45.log` | 14,316 | `episodes.jsonl` (6 rows) |
| `runs/archive-2026-11-08-night/pau_train52.log` | 9,283 | `episodes.jsonl` (3 rows) |
| `runs/archive-2026-11-08-night/pau_train53.log` | 50,598 | `episodes.jsonl` (22 rows), `state/claims.jsonl`, `state/plan.json` |
| `runs/archive-2026-11-08-night/pau_train51.log` | 1,974 | nothing names it; kept because the record keeps that run directory **whole** (`RUN_DEBRIS_20261205.md`) |
| `runs/death_field_scan_20261130/death_field_scan_20261130T051500Z.log` | 1,592 | named kept on purpose by `docs/history/RUN_DEBRIS_20261205.md`; the run dir by `DECISIONS.md` |
| `runs/gml_name_probe_20261130/gml_name_probe_20261130T053000Z.log` | 4,444 | same, named kept on purpose by `RUN_DEBRIS_20261205.md` |
| `runs/p1_impact_20261130/p1_impact_20261130T020500Z.log` | 1,809 | `DECISIONS.md` |
| `runs/r1d_warmup_20261201T040302Z/alt_play.log` | 1,631 | `LIMITATIONS.md:276` |
| `runs/r1d_warmup_20261201T040302Z/run2-stdout.log` | 1,467 | `LIMITATIONS.md:276` |
| `code_pau/docs/workers/overnight.patch` | 2,005 | `code_pau/briefs/overnight.md`, `code_pau/docs/TMP_CURRENT_STATE.md` |
| `../state/attest_runs.log` (outside `results/`) | 24,197 | `PLAN.md`, `state/plan.json`, `state/claims.jsonl`, `loop/PI_TICKLOG.md` |

Measured 2026-12-05T16:1xZ: `git ls-files '*.diff'` = **0**; tracked `.log` 13, `.patch` 1.
The five tracked `.png` outside `results/` are named too (`../docs/nn_diagram.png`,
`../out/progress.png`, and the three READY frames a claim rests on under `../state/`).

## What `.gitignore` covers from now on

`results/runs/*/*.log`, `results/runs/*/*.png`, `results/pairing/`, `state/*.png`,
`state/lane_*.jsonl`, `state/health.json`, `tmp_*.png`, `*.diff`. A screenshot or a log a
decision rests on is added deliberately with `git add -f`, never picked up by a pattern.

## A run directory is the record, not the game's event log

`~/nf-p/pau86/state/rounds.jsonl` is the **game's** room-transition log (last write
2026-11-26T06:13Z, 39 lines) and says nothing about whether a cycle wrote a row. The record
of a cycle is its run directory `results/runs/<stamp>-p<pid>/`: `meta.json` alone means the
cycle produced no episode, `episodes.jsonl` is the row. Ten run dirs between 15:13Z and
16:26Z on 2026-12-05 hold `meta.json` only (560-561 B each,
`validity: stopgap:roles-244;outcome_term=absent`) — that is what "no rows" looks like.

## The per-cycle record: `tools/cycle_report.py`

One row per soak-loop cycle, from the run dirs and `logs/loop_restarts.log` read together: start, end, rc,
rows, run dir, **files**, validity. The `files` column is the point - a cycle whose run dir holds
`meta.json` alone produced no episode and is not a generation, which is invisible in the loop's own
`rc=.. rows=0` line. First use found the empty window the afternoon had mis-dated (14:31:19Z, before the
tag deploy). Read-only; run on the farm:

    ~/nf-p/venv/bin/python3 code_pau/tools/cycle_report.py --farm ~/nf-p/pau86 --n 30 --markdown

Paste the output into `loop/PI_TICKLOG.md` at each restart; it prints the table rows ready for it.
