# Root as a table of contents — plan, not moves

2026-12-01T00:45Z. **Nothing here has been moved or deleted; the engineer executes.** This
replaces the 00:20Z version of this file (`0fcbc66`), which proposed `scripts/` where the 00:00Z
cleanup put `bin/`, and said root `train_state.py` stays. The newer order wins: launchers and
prefs live in `bin/`.

**The root has 45 entries, not 53.** The 00:00Z cleanup already handled eight: four `prefs_*.ini`
and three `run_*.sh` moved to `bin/` (`7329618`), nine tracked `.bak` files and two stale module
copies deleted (`4a35e34`, `8aea3c6`), `docs/SESSION_LOG.jsonl.gz` deleted as a true duplicate
(`ceb05d2`). `train_state.py` and `nidstate.py` were removed from root (`8aea3c6`) and **restored** (`ea6f783`,
"which `8aea3c6` removed as 'copies' and were not"); **both are present at root today** (this header
line was stale). See §Duplicates.

**Rule for a deletion row:** a row may say *delete* only when every pointer to that path resolves to
`code_pau/`. A pointer is anything that names the path — a recorded claim's `cmd` or `falsifier`, an
`import`, a `with_name(...)` load, a root listing in a doc. The §Deletions phrase "the import damage is
the point" is not an exception. Tested at the pointer on 2026-12-05T10:2xZ (critic); rows 22, 23, 32
and 33 all resolve to the **root**, so all four are **KEEP** until the pointers are repointed.

**Rule for the root:** a first-time reader meets only the entry points — `README.md`, `AGENTS.md`,
and the three records a reader must open first (`PLAN.md`, `DECISIONS.md`, `LIMITATIONS.md`) — plus
the canonical tree `code_pau/`, the working directories, and the runbook `NOTES.md`. Nothing else
sits at root.

## The 45 entries

| # | entry | destination | reason (four words) |
|---|---|---|---|
| 1 | `agent_play.py` | `archive/` | superseded GA agent |
| 2 | `agent.py` | `archive/` | superseded GA agent |
| 3 | `AGENTS.md` | **stays** | entry point, reader |
| 4 | `archive/` | **stays** | the archive itself |
| 5 | `bin/` | **stays** | launchers and prefs |
| 6 | `briefs/` | **stays** | engineer briefs live |
| 7 | `code_pau/` | **stays** | canonical tree, Pau's |
| 8 | `contrib/` | **stays** | fork working record |
| 9 | `DECISIONS.md` | **stays** | decision record, reader |
| 10 | `DIALOGUE.md` | `archive/` | one-off 2026-11 dialogue |
| 11 | `docs/` | **stays** | all documents |
| 12 | `evaluate.py` | `archive/` | imports the stale trainer |
| 13 | `farm.sh` | **moved** to `bin/farm.sh` | host runbook helper |
| 14 | `findstate.py` | `archive/` | superseded address finder |
| 15 | `hook/` | **stays** | pi hook scripts |
| 16 | `hunt_live.py` | `archive/` | superseded address miner |
| 17 | `hunt_paused.py` | `archive/` | superseded address miner |
| 18 | `legacy/` | **stays** | archive by name |
| 19 | `LIMITATIONS.md` | **stays** | limitation record, reader |
| 20 | `loop/` | **stays** | loop driver lives |
| 21 | `nav.py` | `archive/` | menu nav, superseded |
| 22 | `neuro.py` | **KEEP — pointers resolve to the root path, and the premise is false** (critic 2026-12-05T10:2xZ) | Not identical: root is 211 lines, md5 `2c659d8c…`; `code_pau/neuro.py` is 216 lines, md5 `151a3826…` — "keep one" cannot be executed as written. A recorded claim's `cmd` **and falsifier** read the root name: `state/claims.jsonl:183,184,186` (`bash state/_claim_plan11_obs.sh`, rc 0 at `sha d7cb86c1…`), and `state/_claim_plan11_obs.sh:12` / `state/_falsify_plan11_obs.sh:11` both do `Path("neuro.py").read_text()` with cwd at the repo root. `train_win.py:21`, `evaluate.py:13`, `play_vs_agent.sh:28`, `tools/check_env.py:31` import the same name. The live trainer does not use this copy (`code_pau/train_win.py:30` imports `code_pau/neuro.py`), but the cleanup may not edit recorded claim commands, so the file stays. |
| 23 | `nidlinux.py` | **KEEP — pointers resolve to the root path** (critic 2026-12-05T10:2xZ) | Ten root tools load it by name — `tools/game_linux.py:17`, `tools/nidmem_room.py:12`, `tools/plan02_room_watch.py:16`, `tools/plan03_live_fit.py:56`, `tools/game_rounds_forfeit.py:17`, `tools/score_finder.py:50`, `state/tally_read_pau86.py:79`, `state/selfplay_env_cm.py:159`, `state/i1_ready_nav.py:12`, all `sys.path.insert(0, os.environ.get("CODE_PAU", str(_REPO)))` with `_REPO` the checkout root and `CODE_PAU` **not exported** by `~/nf-p/pau86/env.sh`; `tools/round_reward.py:27` hardcodes `/home/ruggsea/pau-tree`, which does not exist. Three root miners load it by path: `hunt_paused.py:25`, `pokehunt.py:22`, `findstate.py:21` (`Path(__file__).with_name("nidlinux.py")`). The bare line citations in our own records (`nidlinux.py:349`, `:404-440`, `:503`, `:577-620`; `DECISIONS.md:1288,1295,1320,1536`) are **past this file's 310 lines**, so they already cite `code_pau/nidlinux.py` (1068 lines, md5 `dbc7fe41…`). No farm path loads the root copy: `~/nf-p/pau86/nidlinux.py` does not exist and `~/nf-p/pau86/tools/` holds only `doctor.py`. Delete only with the ten imports and three miners repointed. |
| 24 | `NOTES.md` | **stays** | runbook, 15+ refs |
| 25 | `out/` | **stays** | run outputs live |
| 26 | `PLAN.md` | **stays** | plan record, reader |
| 27 | `play_vs_agent.sh` | `bin/` | launcher, claim reference |
| 28 | `plot_progress.py` | `archive/` | unused plot script |
| 29 | `pokehunt.py` | `archive/` | used only by hunt_paused |
| 30 | `README.md` | **stays** | entry point, reader |
| 31 | `results/` | **stays** | rows, runs, logs |
| 32 | `spawn_workers.sh` | **KEEP — pointers are prose, but they write the root path** (critic 2026-12-05T10:2xZ) | No executable names it: the only code-file mention is root `nidstate.py:8`, a docstring line ("Environment (set by spawn_workers.sh)"), and `code_pau/nidstate.py` ships its own. The root-path form is written in `docs/history/NEXT_STEPS.md:113,181` (`./spawn_workers.sh a b c`, and the root listing `farm.sh nidlinux.py nidstate.py spy/ spawn_workers.sh briefs/ tools/`), the same two lines in `legacy/docs_macos/NEXT_STEPS.md:110,178`, and `docs/STATE.md:101`. Weakest of the four: if it is to be deleted, the decision must name those five lines and what replaces them. |
| 33 | `spy/` | **KEEP — not a duplicate, and it is what the root `nidlinux.py` loads** (critic 2026-12-05T10:2xZ) | The row says "same five in `code_pau/spy/`"; the root holds **three** — `build.sh` 201 B, `nidspy.c` 4,627 B, `nidspy.so` 16,472 B (Nov 9, md5 differs) — against five in `code_pau/spy/` (`nidspy.zig` 23,273 B, `selftest.py` 8,158 B, `nidspy.so` 197,880 B, Nov 12). Two builds, not two copies of one. Loader: `nidlinux.py:37` `SPY = Path(__file__).parent / "spy/nidspy.so"` (root) vs `code_pau/nidlinux.py:42` (canonical). Its fate follows row 23's. |
| 34 | `state/` | **stays** | mail, claims, status |
| 35 | `stop_agent.sh` | **moved** to `bin/stop_agent.sh` | launcher, NOTES reference |
| 36 | `stop_game.sh` | **moved** to `bin/stop_game.sh` | launcher, NOTES reference |
| 37 | `summarize.py` | `bin/` | log stats tool |
| 38 | ~~`tmp_cur_screen.png`~~ | **DONE 2026-12-05T09:4xZ** — deleted, and `tmp_*.png` added to `.gitignore` so the next one cannot be committed | temporary screenshot artefact, nothing referenced it but this table (row 61) |
| 39 | `tools/` | **stays** | plan, claim, doctor |
| 40 | `train_forever.sh` | **moved** to `bin/train_forever.sh` | launcher, NOTES reference |
| 41 | `train_state.py.bak_short_909` | **moved** to `legacy/superseded/train_state_v1791.py.bak` | unique bytes, unreferenced |
| 42 | `train_win.py` | **stays** (five importers name it) | not Pau's, Mac-era |
| 43 | `video_build.py` | `archive/` | one-off video builder |
| 44 | `video_tmstyle.py` | `archive/` | one-off video builder |
| 45 | `wave2/` | **KEEP — row corrected 2026-12-05T10:2xZ, and the real gap recorded** | Not a leftover: `docs/PROVEN.md` line 155 places Lane E's `phase` field in `wave2/phase.py`, and `loop/PI_TICKLOG.md` records `wave2/phase.py`, `wave2/reward.py`, `wave2/selftest.py` and `wave2/README.md` as written and run (selftest 10/10). It is empty in the checkout because **none of those four files was ever committed**, so deleting the directory removes the only trace that they were promised; recreating what they described is a later item, not this one. The orchestrator removed it for a minute and put it back for this reason. |

After: 19 stay, 6 to `bin/`, 12 to `archive/`, 8 deleted. Root = 19 entries.

**Executed so far (2026-12-01T02:45Z):** rows 13, 35, 36, 40 moved to `bin/` with their
in-script relative paths fixed (`bin/stop_agent.sh`, `bin/stop_game.sh` read `prefs_pristine.ini`
beside themselves; `bin/train_forever.sh` cds to the repo root first) and the four NOTES.md
references updated. Root tracked entries 47 -> 43. Rows 41 and 42 are recorded in place.

## References that break, from the grep

Prose references are cheap to fix; imports and recorded commands are not. Everything below is
`grep -rIn` over the repo excluding `code_pau/`, `legacy/`, `archive/`, `results/`, `out/`.

**Moves to `bin/`** (each needs its referents edited):

| moves | referenced from |
|---|---|
| `farm.sh` | `docs/HARNESS_ISSUES.md`, `docs/LINUX.md`, `docs/NEXT_STEPS.md`, `docs/OVERVIEW.md` |
| `summarize.py` | `docs/HARNESS_ISSUES.md`, `state/claims.jsonl`, `state/plan.json` — **a recorded `cmd` names it** |
| `play_vs_agent.sh` | `PLAN.md`, `state/_claim_plan09_demo.sh`, `state/_falsify_plan09_demo.sh`, `state/claims.jsonl`, `state/plan.json` — **two recorded commands name it** |
| `stop_agent.sh`, `stop_game.sh`, `train_forever.sh` | `NOTES.md` (one block of recipes); `LIMITATIONS.md` names `train_forever.sh` in a path line, not in a finding |

**Moves to `archive/`:**

| moves | referenced from |
|---|---|
| `agent.py`, `agent_play.py`, `video_build.py` | `NOTES.md` |
| `DIALOGUE.md` | `state/mail/engineer.md`, `state/mail/operator.md` |
| `evaluate.py` | `docs/HARNESS_ISSUES.md`, `docs/README.md`, `state/claims.jsonl`, `state/plan.json` — **a recorded `cmd` names it**, and it cannot run as written (see §Consequences) |
| `findstate.py` | `docs/ARTEMIS.md`, `docs/FINDINGS.md`, `docs/OVERVIEW.md`, `loop/CONTINUE_ARTEMIS.md` |
| `hunt_live.py`, `hunt_paused.py`, `pokehunt.py` | `docs/OVERVIEW.md`; `hunt_paused.py` imports `pokehunt` (move together) |
| `nav.py` | `state/claims.jsonl` — **a recorded `cmd` names it** |
| `plot_progress.py`, `video_tmstyle.py` | nothing |

**Deletions** (git restores every one; the import damage is the point):

| delete | who imports or names it today |
|---|---|
| `nidlinux.py` (root, 310 lines) | 10 root scripts import it: `tools/score_finder.py`, `tools/round_reward.py`, `tools/plan02_room_watch.py`, `tools/plan03_live_fit.py`, `tools/nidmem_room.py`, `tools/game_rounds_forfeit.py`, `tools/game_linux.py`, `state/tally_read_pau86.py`, `state/selfplay_env_cm.py`, `state/i1_ready_nav.py` |
| `neuro.py` (root, identical to `code_pau/neuro.py`) | `train_win.py` (root), `tools/check_env.py`, `DIALOGUE.md`, `docs/nn_diagram.md`, `docs/README.md`, `state/mail/mission_status.txt` |
| `train_win.py` (root, 977 lines) | `evaluate.py`, `tools/plan03_live_fit.py`, `tools/check_env.py`, `train_forever.sh`, `DIALOGUE.md` |
| `spy/` (5 files) | prose only: `docs/MEMORY.md`, `docs/NEXT_STEPS.md`, `docs/OVERVIEW.md`, `docs/PROVEN.md`, `docs/STATE.md`, `LIMITATIONS.md` — all become `code_pau/spy/` |
| `spawn_workers.sh` | `nidstate.py` (root, already deleted) and prose in `docs/NEXT_STEPS.md` |
| `tmp_cur_screen.png`, `wave2/` | nothing (`train_state.py.bak_short_909` moved to `legacy/superseded/` instead, row 41) |

Do not edit `code_pau/**` (Pau's tree, and `code_pau/train_win.py` is running), `archive/SESSION_LOG_full.md`,
or any recorded claim command as part of this cleanup.

## Duplicates across the trees, and the canonical copy

Canonical tree is `code_pau/`: all 14 top-level entries of Pau's `origin/main` — `.gitignore
README.md briefs contrib docker docs nidlinux.py nidstate.py results scripts spawn_workers.sh spy
state tools` — exist inside it at the same relative paths, and `~/nf-p/code_pau` is what pippi runs
(the live trainer's script is `~/nf-p/code_pau/train_win.py`, cwd `~/nf-p/pau86`).

| file | root copy | canonical copy | verdict |
|---|---|---|---|
| `train_win.py` | 977 lines, md5 `22535dc8…` | `code_pau/train_win.py` 1692 lines, md5 `412ffecf…`, live | **neither is Pau's** (`origin/main` has no `train_win.py`); canonical is `code_pau/`; root stays, five importers name it |
| `train_state.py` | 899 lines, deleted `8aea3c6` | `code_pau/train_state.py` 1742 lines, live | root was **not** identical; deletion left root imports dangling |
| `nidstate.py` | 567 lines, deleted `8aea3c6` | `code_pau/nidstate.py` 1330 lines, live | same |
| `nidlinux.py` | 310 lines | `code_pau/nidlinux.py` 613 lines, live | root stale; delete |
| `neuro.py` | 211 lines | `code_pau/neuro.py` 211 lines | identical; keep one |
| `spy/` | `build.sh nidspy.c nidspy.so nidspy.zig selftest.py` | same five in `code_pau/spy/` | duplicate; keep canonical |
| `prefs_locked/muted/pristine.ini` | `bin/` copies | `code_pau/prefs_*.ini`, md5 equal (`2ddbb6a0`, `1d3b985c`, `ea33db67`) | one home: `code_pau/`, because `train_state.py:60-61,195` loads them from its own directory |
| `prefs_user_backup.ini` | `bin/` only | none | hand backup; `archive/` |
| `SESSION_LOG.md` | `archive/SESSION_LOG_full.md` (short log at `docs/`) | `code_pau/docs/SESSION_LOG.md`, md5 `7d63b91b…`, 12418 lines | identical; Pau's copy untouched, ours is the archive |

## Consequences to fix before the root is tidied

1. **The root tree is internally broken since `8aea3c6`.** `train_win.py:22` imports
   `train_state`, `evaluate.py:14` imports `train_state` and `train_win`, `tools/doctor.py:147`,
   `tools/check_env.py:32`, `state/clean_diag.py:8` import `train_state`; five scripts import
   `nidstate` including `tools/game_rounds_forfeit.py:18` — the forfeit helper the R1 tally test
   uses. On the Mac mirror those imports now fail. On pippi nothing is broken **only because the
   run uses `~/nf-p/code_pau/`**; the R1 helper must be run from there, not from this tree.
2. **Rulings this session cite `train_win.py:1263/:1270/:1304/:1324`.** Those lines exist only in
   `code_pau/train_win.py`; the root file has 977 lines. Every record written today should say
   `code_pau/train_win.py`. That is a documentation fix, listed here so it is not lost.
3. **`evaluate.py` cannot run** (imports the deleted `train_state` and the 977-line `train_win`),
   so the claim whose `cmd` names it is already unverifiable; archiving the file is honest, the
   claim must be re-made or retired at the same time.
