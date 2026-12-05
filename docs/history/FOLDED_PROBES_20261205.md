# Folded probe scripts (2026-12-05) — where each old name went

Cleanup item 5. Five `score_*` scripts became `code_pau/tools/score.py`, three `gml_*` scripts became
`code_pau/tools/gml.py`. Nothing was thrown away: the code moved, subcommand per old script, same defaults, same
printed lines, same output file names.

## score family (commit "fold score probes")

| old script | new command | what it measured |
|---|---|---|
| `score_var_probe.py` | `python -m tools.score var [--reuse]` | do the game's named variables (`kills`/`deaths`/`winner`/`matchOver`/`alive`/`suicides`) move on a kill? CONTROL 25 s walk, KILL until a respawn, 90 s cap |
| `score_hunt.py` | `python -m tools.score hunt [--seconds 150 --hold 0.35 --room-span 0x100]` | cycles 16-address `watch` passes around `ROOM_OFF` and both fighter records; writes `results/runs/score_hunt_<stamp>.json` |
| `score_forfeit_probe.py` | `python -m tools.score forfeit [PID]` | 20 s control, the game's own forfeit (Escape/Down/Down/Return), 22 s after |
| `score_forfeit2.py` | `python -m tools.score forfeit2 [PID]` | the same from an already-open pause menu at USERNAME: Down, Return |
| `score_kill_diag.py` | `python -m tools.score kill-diag [PID]` | one attack at contact, no loop: what moves on both records and in every name-table window |

Two renames inside the fold, no behaviour change: `score_forfeit2.AFTER_S` is now `FORFEIT2_AFTER_S`, and
`score_kill_diag`'s `rd`/`fx`/`obj_report` are private `_rd`/`_fx`/`_obj_report`.

`watch_file` and `set_watch` moved into `tools/score.py` and are still imported by name: `tools/death_detector.py`
and `tools/p2_control_test.py` now read them from there. The zero-slot caveat of L32 in `LIMITATIONS.md` still
applies unchanged (the publisher leaves `w.v[k]=0` for an out-of-range address).

Recovery: `git show <commit>^:code_pau/tools/score_var_probe.py`, and the same for each old name above.

## gml family (folded next)
