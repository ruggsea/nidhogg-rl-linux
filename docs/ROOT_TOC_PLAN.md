# Root as a table of contents — proposal only

Written 2026-12-01T01:20Z. **Nothing has been moved.** This is the plan for the one cleanup
commit that will make the repository root a short table of contents, plus the reference edits
each move needs. Rule applied when choosing destinations: a file whose path appears in a recorded
claim or plan command (`state/claims.jsonl`, `state/plan.json`) or in live code does **not** move
until those records are re-made; a file referenced only by prose may move with the prose edited;
an artefact git can restore is deleted rather than moved.

## Root after the cleanup (33 entries: 20 files, 13 directories)

Files: `AGENTS.md`, `README.md`, `PLAN.md`, `DECISIONS.md`, `LIMITATIONS.md`, `NOTES.md`, the live
code (`nidlinux.py`, `nidstate.py`, `train_win.py`, `train_state.py`), the four `prefs_*.ini` the
live code reads, and the five scripts whose paths appear in recorded commands (`evaluate.py`,
`nav.py`, `summarize.py`, `play_vs_agent.sh`, `spawn_workers.sh`).
Directories: `archive/` (new), `bin/`, `briefs/`, `code_pau/`, `contrib/`, `docs/`, `hook/`,
`legacy/`, `loop/`, `out/`, `results/`, `spy/`, `state/`, `tools/`.

## The 53 entries, one line each

| # | entry | destination | reason / note |
|---|---|---|---|
| 1 | `agent_play.py` | `archive/` | early GA agent; referenced only by prose (`NOTES.md`) |
| 2 | `agent.py` | `archive/` | same |
| 3 | `AGENTS.md` | **stays** | the operating instructions; first file a reader opens |
| 4 | `bin/` | **stays** | helper scripts the loops call |
| 5 | `briefs/` | **stays** | engineer briefs, read by the loop |
| 6 | `code_pau/` | **stays** | Pau's tree; PR B depends on it |
| 7 | `contrib/` | **stays** | fork working record, never proposed to Pau |
| 8 | `DECISIONS.md` | **stays** | the decision record |
| 9 | `DIALOGUE.md` | `archive/` | 2026-11 dialogue; cited by mail and DECISIONS as a record |
| 10 | `docs/` | **stays** | everything else lives here |
| 11 | `evaluate.py` | **stays** | path recorded in `state/claims.jsonl`, `state/plan.json` |
| 12 | `farm.sh` | `scripts/` | docs-only references (5 files, see below) |
| 13 | `findstate.py` | `scripts/` | docs-only references (4 files) |
| 14 | `hook/` | **stays** | pi hooks |
| 15 | `hunt_live.py` | `archive/` | superseded address-mining tool; `docs/OVERVIEW.md` |
| 16 | `hunt_paused.py` | `archive/` | same, with `pokehunt.py` |
| 17 | `legacy/` | **stays** | already an archive |
| 18 | `LIMITATIONS.md` | **stays** | the limitations record |
| 19 | `loop/` | **stays** | loop driver, tick log, steers |
| 20 | `nav.py` | **stays** | path recorded in a claim command |
| 21 | `neuro.py` | `archive/` | first GA net; prose refs only (4 files) |
| 22 | `nidlinux.py` | **stays** | import root for the live code |
| 23 | `nidstate.py` | **stays** | import root; also names `spawn_workers.sh` |
| 24 | `NOTES.md` | **stays** | the run notebook; 15+ docs point at it |
| 25 | `out/` | **stays** | run outputs |
| 26 | `PLAN.md` | **stays** | the plan |
| 27 | `play_vs_agent.sh` | **stays** | path recorded in a claim and the plan |
| 28 | `plot_progress.py` | `archive/` | no reference anywhere |
| 29 | `pokehunt.py` | `archive/` | used only by `hunt_paused.py` |
| 30 | `prefs_locked.ini` | **stays** | read by `train_state.py`, `tools/doctor.py`, `train_forever.sh` |
| 31 | `prefs_muted.ini` | **stays** | read by `train_state.py`, `agent_play.py`, `state/i1_ready_nav.py` |
| 32 | `prefs_pristine.ini` | **stays** | read by `train_state.py`, `run_game.sh`, `run_patched.sh`, `stop_game.sh` |
| 33 | `prefs_user_backup.ini` | **stays** | hand-restored backup; `NOTES.md` |
| 34 | `README.md` | **stays** | first file a reader opens |
| 35 | `results/` | **stays** | runs, rows, logs |
| 36 | `run_agent.sh` | `scripts/` | `NOTES.md` only |
| 37 | `run_game.sh` | `scripts/` | `NOTES.md` only |
| 38 | `run_patched.sh` | `scripts/` | `NOTES.md` only |
| 39 | `spawn_workers.sh` | **stays** | named inside `nidstate.py` |
| 40 | `spy/` | **stays** | spy source and build used by `nidlinux.py` |
| 41 | `state/` | **stays** | mail, mission status, claims |
| 42 | `stop_agent.sh` | `scripts/` | `NOTES.md` only |
| 43 | `stop_game.sh` | `scripts/` | `NOTES.md` only |
| 44 | `summarize.py` | **stays** | path recorded in claims and the plan |
| 45 | `tmp_cur_screen.png` | **delete** | temp screenshot, no reference, git can restore |
| 46 | `tools/` | **stays** | plan, claim, doctor, mailbox |
| 47 | `train_forever.sh` | `scripts/` | `NOTES.md` and `LIMITATIONS.md` (a path line, not a finding) |
| 48 | `train_state.py` | **stays** | used by the live run |
| 49 | `train_state.py.bak_short_909` | **delete** | `.bak` artefact; the rule is never to commit these, git has it |
| 50 | `train_win.py` | **stays** | used by the live run |
| 51 | `video_build.py` | `archive/` | `NOTES.md` only |
| 52 | `video_tmstyle.py` | `archive/` | no reference |
| 53 | `wave2/` | **delete** | empty directory (0 bytes) |

Count: 32 stay, 8 to `scripts/`, 10 to `archive/`, 3 deleted.

## References that need editing when the moves happen

| file that moves | referenced from (must be edited) |
|---|---|
| `farm.sh` | `docs/OVERVIEW.md`, `docs/NEXT_STEPS.md`, `docs/HARNESS_ISSUES.md`, `docs/LINUX.md`, `docs/FINDINGS.md` |
| `findstate.py` | `docs/ARTEMIS.md`, `docs/OVERVIEW.md`, `docs/FINDINGS.md`, `loop/CONTINUE_ARTEMIS.md` |
| `hunt_live.py`, `hunt_paused.py`, `pokehunt.py` | `docs/OVERVIEW.md`; `hunt_paused.py` names `pokehunt.py` (both move together) |
| `neuro.py` | `DIALOGUE.md`, `docs/README.md`, `docs/nn_diagram.md`, `state/mail/mission_status.txt`, `state/mail/engineer.md`, `state/_claim_plan11_obs.sh` |
| `run_game.sh`, `run_patched.sh`, `run_agent.sh`, `stop_agent.sh`, `stop_game.sh` | `NOTES.md` (one block of run recipes) |
| `train_forever.sh` | `NOTES.md`, and the path line in `LIMITATIONS.md` |
| `video_build.py`, `agent.py`, `agent_play.py` | `NOTES.md` |
| `DIALOGUE.md` | `state/mail/engineer.md`, `state/mail/operator.md`, `DECISIONS.md`, one run manifest |
| `tmp_cur_screen.png`, `train_state.py.bak_short_909`, `wave2/` | no references |

Not to be edited by this cleanup: `archive/SESSION_LOG_full.md` (history, its references stay as
written), `code_pau/**` (Pau's tree), and any recorded claim or plan command. That is why
`evaluate.py`, `nav.py`, `summarize.py`, `play_vs_agent.sh` and `spawn_workers.sh` are proposed to
stay: moving them would make a recorded `cmd` in `state/claims.jsonl` stop working, and a claim
whose command no longer runs is not evidence.
