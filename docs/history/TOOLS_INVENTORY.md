# Pre-league `code_pau/tools/` probe inventory archive (2026-12-05)

> Moved verbatim from `docs/TOOLS_INVENTORY.md` (`1a030a4`, 93 lines, 6 headings = 1 `#` + 5 `##` + 0 `###`, body sha256 `be8626667af6d97d520cc2db60c4fea4c529a4ad2a51e18d6b716aebc4ae9c0e`) on 2026-12-11. Pre-league Dec-5 `score_*`/`gml_*`/`pair_*`/`round_*`/`p2_*` folding inventory (`train_win.py` / `train_state.py` / `entry_health.py`), superseded by `PLAN_SELFPLAY.md` (`0fb45d9` / `d625ba3`). Nothing was deleted.

---

# Probe families in `code_pau/tools/` — what to fold, what to delete, what must keep its path

**Landed 2026-12-05:** `score_*` (5 scripts) is now `code_pau/tools/score.py` (commits `ca27eb2`) and `gml_*`
(3 scripts) is `code_pau/tools/gml.py` (`7d4ff5d`). Mapping and recovery commands:
`docs/history/FOLDED_PROBES_20261205.md`. Checked with `pgrep -af "score_|gml_"` first: nothing running.
Verified on pippi from a scratch copy (`/tmp/crit_fold`, same venv and real imports): both modules import, every
subcommand's `--help` returns rc 0. `tools/death_detector.py` and `tools/p2_control_test.py` now take
`watch_file`/`set_watch` from `tools.score`.

**Still to fold:** `pair_*` (4), `round_*` (5), `p2_*` (11 — the brief said 3, the directory says 11). Same rules
below; `pair_frame_table.py` and `round_tally_probe.py` keep their path.

Measured on pippi 2026-12-05T03:45Z by nid-critic (cleanup item 5 inventory). Line counts from `wc -l`,
importers from `grep -rl "import <module>"` over `code_pau/` and `pau86/`, doc references from `pau86/docs`
and `pau86/state/mail`.

**The code move is the engineer's.** The critic inventories and specifies; it does not edit code (standing
limit), and a run is looping while this lands.

## The 28 files, measured

| file | lines | importers | doc refs |
|---|---|---|---|
| `score_forfeit2.py` | 51 | 0 | 0 |
| `score_forfeit_probe.py` | 69 | 0 | 0 |
| `score_hunt.py` | 187 | **2** | 0 |
| `score_kill_diag.py` | 73 | 0 | 0 |
| `score_var_probe.py` | 168 | 3 (family-internal) | 0 |
| `gml_hash_probe.py` | 99 | 0 | 0 |
| `gml_name_probe.py` | 61 | 0 | 0 |
| `gml_slot_probe.py` | 63 | 0 | 0 |
| `pair_frame_annotated.py` | 145 | 0 | 0 |
| `pair_frame_check.py` | 124 | 0 | 0 |
| `pair_frame_table.py` | 172 | **9** | 0 |
| `pair_object_scan.py` | 261 | 0 | 0 |
| `round_outcome_proof.py` | 194 | 0 | 0 |
| `round_outcome_test.py` | 48 | 0 | 0 |
| `round_source_proof.py` | 137 | 0 | 0 |
| `round_start_trace.py` | 193 | 0 | 0 |
| `round_tally_probe.py` | 372 | **7** | 0 |
| `p2_control_test.py` | 154 | 0 | 0 |
| `p2_jump_proof.py` | 116 | 0 | 0 |
| `p2_jump_scan.py` | 75 | 0 | 0 |
| `p2_keys_fresh.py` | 96 | 0 | 0 |
| `p2_keys_pixels.py` | 57 | 0 | 0 |
| `p2_keys_probe.py` | 95 | 0 | 0 |
| `p2_keys_probe2.py` | 56 | 0 | 0 |
| `p2_keys_proof.py` | 135 | 0 | 0 |
| `p2_keys_track.py` | 55 | 0 | 0 |
| `p2_menu_probe.py` | 77 | 0 | 0 |
| `p2_press_proof.py` | 105 | 0 | 0 |

No doc names any of them, so nothing in `docs/` has to be repointed.

## Target: five entries, one per family

Each is `python -m tools.<family> <subcommand> [args …]`, one file, `argparse` subparsers, the moved code as
functions, one `main()`:

| entry | subcommands | absorbs |
|---|---|---|
| `score.py` | `forfeit`, `forfeit2`, `hunt`, `kill-diag`, `var` | `score_forfeit_probe`, `score_forfeit2`, `score_hunt`, `score_kill_diag`, `score_var_probe` |
| `gml.py` | `hash`, `name`, `slot` | the three `gml_*` |
| `pair.py` | `frame`, `check`, `table`, `scan` | the four `pair_*` |
| `rounds.py` | `outcome-proof`, `outcome-test`, `source-proof`, `start-trace`, `tally` | the five `round_*` |
| `p2.py` | `control`, `jump-proof`, `jump-scan`, `keys-fresh`, `keys-pixels`, `keys-probe`, `keys-probe2`, `keys-proof`, `keys-track`, `menu`, `press-proof` | the eleven `p2_*` |

## Three files must keep their current path

Deleting or moving these breaks a live importer, not just a stale doc:

- `score_hunt.py` — imported by `code_pau/tools/death_detector.py` and `code_pau/death_detector.py`. Leave the
  module (a thin re-export from `score.py` is fine) or leave the file alone.
- `pair_frame_table.py` — imported by nine files including `rig_gate.py`, one of the four tools a live run may use.
- `round_tally_probe.py` — imported by `warmup_win_probe.py`, `p2_menu_probe.py`, `color_swap_probe.py`,
  `produced_win_probe.py` and `results/runs/r1d_warmup_20261201T040302Z/hold_check.py`.

## Delete after folding (25 files, git keeps them)

`score_forfeit2.py`, `score_forfeit_probe.py`, `score_kill_diag.py`, `score_var_probe.py`, `gml_{hash,name,slot}_probe.py`,
`pair_frame_annotated.py`, `pair_frame_check.py`, `pair_object_scan.py`, `round_{outcome_proof,outcome_test,source_proof,start_trace}.py`,
`p2_{control_test,jump_proof,jump_scan,keys_fresh,keys_pixels,keys_probe,keys_probe2,keys_proof,keys_track,menu_probe,press_proof}.py`.

Recovery: `git show <commit>^:code_pau/tools/<file>`.

## Before landing

1. `pgrep -af "code_pau/tools/"` on pippi — if a probe is running, wait; a probe a pane is using must not vanish
   under it.
2. Nothing above is imported by `train_win.py`, `train_state.py`, `nidstate.py`, `nidlinux.py`, `entry_health.py`
   or `doctor.py`; that was checked, and it is the reason this item needs no live-file freeze.
3. Fold first, delete in the same commit, and keep the three path-bound modules working: run
   `python -c "import tools.score_hunt, tools.pair_frame_table, tools.round_tally_probe"` after the move.
