# Run debris removed 2026-12-05 (`47340fb`)

One-line pointer for the 116 files deleted in `47340fb` (cleanup item 6). Recover any of them with

    git show 47340fb^:<path> > <path>

**Criterion.** A file stayed if a filed record (`state/claims.jsonl`, `state/rounds.jsonl`,
`DECISIONS.md`, `LIMITATIONS.md`, `PLAN.md`, `docs/`, `README.md`), a live script or `tools/` named it,
and a run directory stayed whole when any one member was cited — a screenshot set split in half is not
evidence. Everything else went.

**Deleted (116 files, 5.4 MB).**

| what | count | why |
|---|---|---|
| `state/*.png` (nav/READY/bv/diag screenshots) | 46 | ad-hoc screenshots; the three READY frames a claim rests on (`i1_diag_20261126T2002Z`, `i1_nav_ready_20261126T2007Z`, `i1_nav_ready_20261126T210815Z`) were kept |
| `state/lane_r_room.jsonl` | 1 | 4.5 MB trace of a lane that no record cites; the worst single item |
| `state/{lane_a_diag,b5_episode2,plan02_room_change}.jsonl` | 3 | traces whose rows are summarised in records already |
| `results/runs/20261108-*` | 57 | the twenty first-night runs; nothing in claims, rounds or docs names them |
| `results/runs/20261126-065753-p4607`, `results/runs/score_var_20261130/*` | 5 | unreferenced |
| `loop/{agent_loop,keeper}.log`, `legacy/frame0.png`, `code_pau/docs/workers/hud_v{0,1}.png` | 4 | dead loop logs and superseded images |
| `code_pau/state/claims.jsonl` | 1 | strict subset of `state/claims.jsonl` (19 rows, 0 unique) |

**Moved, not deleted:** `code_pau/state/rounds.jsonl` -> `docs/history/code_pau_state_rounds_5rows_until_20261204.jsonl`.
It holds 5 rows that are not in `state/rounds.jsonl` (7 rows total, 2 shared); the two files were written when
the project root was `code_pau`. Whoever reconciles the round ledger should read those 5 first.

**Ignored from now on** (`.gitignore`): `state/*.png`, `state/lane_*.jsonl`, `state/b5_episode*.jsonl`,
`state/plan02_room_change*.jsonl`, `loop/*.log`, `results/runs/*/*.png`, `results/runs/*/*.log`,
`results/pairing/`, `tmp_*.png`, `*.diff`. A screenshot a decision rests on is committed deliberately with
`git add -f`, never picked up by a pattern.

**Kept on purpose, still tracked:** `results/figures/` (paper figures), `results/pairing/` and
`results/jumpdiag_20261130/` (the press-test and jump sequences the pairing decisions cite), every run directory
whose rows or `runs.jsonl` a claim cites (`r2_20261201T1120Z`, `color_swap_20261201T1115Z`, `smoke20_*`,
`train_id_long_*`, `death_field_scan_20261130`, `gml_name_probe_20261130`, and the rest of that set).
