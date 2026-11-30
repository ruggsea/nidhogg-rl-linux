# Dead and failed run directories (cleanup chore, no-idle rule item 4)

Produced from the files by `tools/dead_runs.py` and the tables below, not from memory.
**Nothing has been deleted.** `KEEP` = has episode rows or is cited by a record; `DELETE?` = zero rows and cited nowhere. Sizes are `du -sh`.

## pippi `~/nf-p/code_pau/results/runs/`

| run | rows | size | alive | log exit | gens | reason it is dead | cites | mark |
|---|---|---|---|---|---|---|---|---|
| `20261129-090543-p1799742` | 4 | 8.0K | False | none | 0 | no log: launched before tools/run_detached.sh existed | - | KEEP |
| `20261129-104943-p1904910` | 0 | 4.0K | False | none | 0 | no log: launched before tools/run_detached.sh existed | LIMITATIONS.md, DECISIONS.md, state/mail/engineer.md, state/mail/operator.md | KEEP |
| `20261129-135349-p2717266` | 35 | 32K | False | none | 6 | g2i6r1 (inst 0): fit=-17.0 rounds 0-0 matches 0-0 | - | KEEP |
| `20261129-162759-p3192159` | 14 | 16K | False | none | 0 | game_pid_after 3508999 wait_s 62 | LIMITATIONS.md | KEEP |
| `20261129-172938-p3469507` | 0 | 4.0K | False | none | 0 | KeyError: '0' | - | DELETE? |
| `20261129-181456-p3549649` | 0 | 4.0K | False | none | 0 | REFUSING TO TRAIN: doctor --gate did not pass (fix the WARN/FAIL above, or run tools/doctor.py to see the deta | - | DELETE? |
| `20261129-181814-p3553701` | 44 | 36K | False | none | 3 | game_pid_after 368216 wait_s 62 | LIMITATIONS.md, state/mail/engineer.md, state/mail/operator.md | KEEP |
| `20261129-215725-p377027` | 44 | 36K | False | rc=143 | 6 | 2026-11-30T00:49:17Z run_exit rc=143 pid=377023 (137=SIGKILL, 143=SIGTERM; find who) | LIMITATIONS.md, DECISIONS.md, state/mail/engineer.md, state/mail/operator.md | KEEP |
| `20261130-004927-p1225001` | 1 | 8.0K | False | none | 1 | RELAUNCH stuck instance 0 | - | KEEP |
| `20261130-011019-p1314857` | 1 | 8.0K | False | none | 0 | no log: launched before tools/run_detached.sh existed | state/mail/operator.md | KEEP |
| `20261130-012248-p1375446` | 5 | 8.0K | False | none | 0 | no log: launched before tools/run_detached.sh existed | state/mail/operator.md | KEEP |
| `20261130-015245-p1528420` | 3 | 8.0K | False | none | 0 | no log: launched before tools/run_detached.sh existed | - | KEEP |
| `20261130-021814-p1648254` | 2 | 8.0K | False | none | 0 | no log: launched before tools/run_detached.sh existed | - | KEEP |
| `20261130-022908-p1697499` | 8 | 12K | False | none | 0 | no log: launched before tools/run_detached.sh existed | - | KEEP |
| `20261130-051245-p2292123` | 33 | 32K | False | none | 0 | no log: launched before tools/run_detached.sh existed | - | KEEP |
| `20261130-084702-p3147127` | 0 | 4.0K | False | none | 0 | no log: launched before tools/run_detached.sh existed | - | DELETE? |
| `20261130-084721-p3147499` | 3 | 8.0K | False | none | 0 | no log: launched before tools/run_detached.sh existed | - | KEEP |
| `20261130-090244-p3214842` | 18 | 24K | False | none | 0 | no log: launched before tools/run_detached.sh existed | LIMITATIONS.md, DECISIONS.md, state/mail/engineer.md | KEEP |
| `20261130-162424-p864501` | 0 | 4.0K | False | none | 0 | RELAUNCH stuck instance 0 | DECISIONS.md | KEEP |
| `20261130-163927-p939614` | 0 | 4.0K | False | none | 0 | RELAUNCH stuck instance 0 | DECISIONS.md, state/mail/operator.md | KEEP |
| `20261130-164433-p958061` | 5 | 12K | False | none | 0 | game_pid_after 1091223 wait_s 62 | DECISIONS.md, docs/STATE.md, state/mail/engineer.md | KEEP |
| `20261130-171506-p1091759` | 15 | 24K | False | none | 1 | RELAUNCH stuck instance 0 | DECISIONS.md, docs/STATE.md, state/mail/engineer.md | KEEP |
| `20261130-182451-p1414201` | 0 | 4.0K | False | none | 0 | RELAUNCH stuck instance 0 | DECISIONS.md, docs/STATE.md, state/mail/engineer.md | KEEP |
| `20261130-183501-p1465383` | 1 | 8.0K | False | none | 0 | g0i0r1: id-change probe on pid 1500348 (P1 obj155 id 102642, P2 obj244 id 102639) | - | KEEP |
| `20261130-184535-p1515834` | 1 | 8.0K | False | none | 0 | game_pid_after 1554381 wait_s 62 | LIMITATIONS.md, DECISIONS.md, docs/STATE.md, state/mail/engineer.md | KEEP |
| `20261130-185526-p1560771` | 7 | 16K | False | none | 0 | g0i3r1: id-change probe on pid 1791922 (P1 obj155 id 102642, P2 obj244 id 102639) | LIMITATIONS.md, DECISIONS.md, docs/STATE.md | KEEP |
| `20261130-194452-p1806715` | 0 | 4.0K | True | none | 1 | game_pid_after 2186811 wait_s 62 | - | LIVE |

## this Mac `~/Projects/nidhogg-pau/results/runs/`

The Mac no longer runs the game (project rule), so every run here is dead. Rows `-` means the directory is not of the `episodes.jsonl` shape (experiment output: frames, probes, archive).

| run | rows | size | cites | mark |
|---|---|---|---|---|
| `20261108-091444-p16105` | 3 | 8.0K | - | KEEP |
| `20261108-092440-p28514` | 11 | 8.0K | - | KEEP |
| `20261108-095436-p59813` | 10 | 8.0K | - | KEEP |
| `20261108-101339-p87632` | 1 | 8.0K | - | KEEP |
| `20261108-102328-p3924` | 2 | 8.0K | - | KEEP |
| `20261108-103916-p20133` | 10 | 8.0K | - | KEEP |
| `20261108-110916-p55404` | 1 | 8.0K | - | KEEP |
| `20261108-111422-p63731` | 16 | 12K | - | KEEP |
| `20261108-115418-p15098` | 5 | 8.0K | - | KEEP |
| `20261108-120935-p35207` | 2 | 8.0K | - | KEEP |
| `20261108-122434-p47276` | 45 | 24K | - | KEEP |
| `20261108-141424-p59463` | 3 | 8.0K | - | KEEP |
| `20261108-142930-p83665` | 4 | 8.0K | - | KEEP |
| `20261108-143924-p99610` | 1 | 8.0K | - | KEEP |
| `20261108-144432-p8364` | 1 | 8.0K | - | KEEP |
| `20261108-144939-p16704` | 4 | 8.0K | - | KEEP |
| `20261108-150930-p40253` | 6 | 8.0K | - | KEEP |
| `20261108-152432-p56192` | 8 | 8.0K | - | KEEP |
| `20261108-155014-p84584` | - | 4.0K | - | DELETE? |
| `20261108-155238-p88594` | - | 4.0K | - | DELETE? |
| `20261108-155602-p94181` | - | 4.0K | - | DELETE? |
| `20261108-160353-p7509` | - | 4.0K | - | DELETE? |
| `20261108-160907-p16012` | - | 4.0K | - | DELETE? |
| `20261108-160932-p16759` | - | 4.0K | - | DELETE? |
| `20261108-160956-p17455` | - | 4.0K | - | DELETE? |
| `20261108-161225-p21664` | 7 | 8.0K | - | KEEP |
| `20261108-171110-p79710` | - | 4.0K | - | DELETE? |
| `20261108-172417-p96080` | - | 4.0K | - | DELETE? |
| `20261108-173905-p18224` | - | 4.0K | - | DELETE? |
| `20261108-174327-p25326` | - | 4.0K | - | DELETE? |
| `20261108-174841-p33864` | - | 4.0K | - | DELETE? |
| `20261108-175805-p49444` | - | 4.0K | - | DELETE? |
| `20261108-180904-p67206` | - | 4.0K | - | DELETE? |
| `20261108-181451-p77063` | - | 4.0K | - | DELETE? |
| `20261108-181748-p82430` | - | 4.0K | - | DELETE? |
| `20261108-181843-p83919` | - | 4.0K | - | DELETE? |
| `20261108-182045-p87322` | - | 4.0K | - | DELETE? |
| `20261108-182138-p88784` | - | 4.0K | - | DELETE? |
| `20261126-063509-p23906` | - | 4.0K | - | DELETE? |
| `20261126-063702-p30407` | - | 4.0K | - | DELETE? |
| `20261126-064749-p69839` | - | 4.0K | - | DELETE? |
| `20261126-065318-p88560` | - | 4.0K | - | DELETE? |
| `20261126-065753-p4607` | 0 | 4.0K | - | DELETE? |
| `archive-2026-11-08-night` | 78 | 216K | - | KEEP |
| `death_field_scan_20261130` | - | 4.0K | DECISIONS.md | KEEP |
| `gml_name_probe_20261130` | - | 8.0K | - | DELETE? |
| `p1_impact_20261130` | - | 4.0K | LIMITATIONS.md, DECISIONS.md, state/mail/engineer.md | KEEP |
| `pair_frame_20261130` | - | 32K | DECISIONS.md, state/mail/operator.md | KEEP |
| `plan10_frames` | - | 87M | - | DELETE? |
| `score_var_20261130` | - | 16K | - | DELETE? |
| `train_id_20261129T090543Z` | 4 | 12K | LIMITATIONS.md, DECISIONS.md, state/mail/engineer.md, state/mail/operator.md | KEEP |
| `train_id_long_20261129T162759Z` | 14 | 72K | DECISIONS.md, state/mail/engineer.md, state/mail/operator.md | KEEP |
| `train_id_long_20261129T181814Z` | 44 | 188K | DECISIONS.md, state/mail/engineer.md | KEEP |
| `x_compare_20261130` | - | 0B | DECISIONS.md | KEEP |

## What deleting the `DELETE?` rows would free

- pippi: 3 directories out of 27 (whole tree is 1.2M).
- this Mac: 27 directories out of 54 (whole tree is 94M).
- The only large object in either tree is `results/runs/plan10_frames/` on this Mac: **87 MB, 1482 PNG frames, gitignored and untracked**, so git cannot bring it back and it needs Ruggero's word before it goes. It is a frame dump from the plan10 probe, cited by no record.

## Safe files already removed in this chore (nothing else touched)

- this Mac: 48 `*.pyc` in 6 `__pycache__` directories (928 KB), none tracked by git, all regenerated by python.
- pippi: 27 `*.pyc` in 2 `__pycache__` directories (566 KB).
- pippi: `~/nf-p/pau86/logs/train_win.pid`, pid 3688219, dead since 2026-11-26, removed.
- **left alone on purpose:** the per-instance `pfx.lock` files (`prefix/`, `farm1..4/`, `viz85/`, `dbg86/`, `pau86/`) are not in git and their owning processes are gone, so they cannot be restored if deleting them turns out wrong; `pau86/inst/0/pfx.lock` belongs to the live run anyway. The `/tmp/*.py` probe helpers are also outside git: not deleted.

## Item 4 check: no cited log is a cleanup candidate

Criterion: every `*.log` name mentioned in `LIMITATIONS.md`, `DECISIONS.md` or `docs/STATE.md` (49 distinct
names) was compared against the files removed and against the directories marked `DELETE?`.

- Removal set: 75 `*.pyc` and one dead pidfile (`~/nf-p/pau86/logs/train_win.pid`). **No log and no run
  directory was removed.**
- Cited logs matching a cleanup candidate: **none**.
- The three `DELETE?` directories (`20261129-172938-p3469507`, `20261129-181456-p3549649`,
  `20261130-084702-p3147127`, 12 KB together) each have zero episode rows and no log cited by any record;
  their log timestamps (`20261129T1729`, `20261129T1814`, `20261130T0847`) appear in no record.
- Vetoes found while checking, which is why the run `DELETE?` list is only three: `20261130-162424-p864501`
  and `20261130-163927-p939614` also have zero rows but **are** cited by `DECISIONS.md`, and
  `20261130-182451-p1414201` is cited by `DECISIONS.md` and `docs/STATE.md`; all three are marked KEEP.
