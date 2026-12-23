# Running the comparison and the capacity test on Freja

Done by hand on 2026-12-22 while artemis was unreachable. Freja: 384 CPUs, 1.5 TB RAM, user-level
proot install under `~/nf-p` (no sudo, no system Xvfb).

## Environment
`. ~/nf-p/freja-env.sh` sets PATH (proot wrappers in `~/nf-p/nidroot/wrap-bin`, including Xvfb),
`NIDFARM=~/nf-p/pau86`, `NID_PROTON`, `NID_GAME_DIR`, `NID_STEAM_ROOT`, `NID_DISPLAY_BASE=88` and the
CPU-only variables that `paired_launch.cpu_only` checks. The spy library is not in `git archive`:
copy `code_pau/spy/nidspy.so` into every new install (same `nidspy.c` hash).

## Install a commit
    git archive <commit> nidlinux.py nidstate.py code_pau | ssh freja 'mkdir ~/nf-p/base_<commit> && tar -x -C ~/nf-p/base_<commit>'
    ssh freja 'cp ~/nf-p/t1_3a94f02/code_pau/spy/nidspy.so ~/nf-p/base_<commit>/code_pau/spy/'

## Capacity test (T1)
    nice -n 15 python3 -B -u -m tools.t1_host --commit <commit>     # from code_pau, after the env file
Result 2026-12-22 (b8d556e, one learner, 20 matches per level, all at 15.0 Hz, 0 reset errors):
2 games 67 matches/h, 4 games 125/h, 8 games 221/h (learner 7, 14, 29 s per round).
16 games stopped on a T1 bug (half-free-CPU rule counted our own games), fixed in 62e3215, not yet rerun.
32 games are refused before start by the half-free-CPU rule (7 CPUs per game).
T1 refuses to run while `results/base-death-*` exists: it needs the farm to itself.

## The four comparison runs
    bash ~/nf-p/base_<commit>/code_pau/tools/freja_start.sh <commit>
Freezes `~/nf-p/pau86/freja-layout.json`, boots games 0-7, enters a match in each, starts the four
learners at nice 15. Logs: `~/nf-p/pau86/logs/freja-*.log`, exit lines in `freja-base-*.exit.log`.
Before a restart move `~/nf-p/pau86/inst`, `art` and `freja-layout.json` aside (`fresh()` refuses
existing prefixes); keep failed attempts.

## Problems found and fixed on the way
- T1 stopped on per-process jitter of another user's job: now a summed check (b8d556e).
- T1 half-free-CPU rule ran during a level and counted our own games (62e3215).
- Launcher hard-coded artemis CPUs and a pre-existing game 0 (17f45d4).
- Layout file needed before the launcher could write it (81dd3a1).
- Wine confines a game to CPUs 0-63: games get 6 CPUs each from 0-63 (3fd78cf).
- `pgrep -f` patterns match the ssh shell running them: use `pgrep -x` or exclude shells.

## Not yet
- The dashboard reads artemis results; Freja runs do not appear there until synced.
- More than 2 games per learner needs the four-game training code (00a5745) and a critic review.

## More random starts, and more games per run (2026-12-22)

- Two games per run, starts 2 to 15: `bash ~/nf-p/base_<commit>/code_pau/tools/freja_add.sh <commit> <starts...>`.
- Many games per run: `bash ~/nf-p/base_<commit>/code_pau/tools/freja_wide.sh <commit> 8 <starts...>`.
  Results go to `results/base-death-{cost,free}-w8-s<start>`. Death costs uses games 10-35, death free 38-63,
  so 8 games allow starts 0 to 2. All games of a round play one frozen policy; the learner then trains on the
  matches in order and saves the whole round or nothing. Rounds are shorter at matches 100, 200, 250 and so on.
- Run both in the background with `nohup ... > log 2>&1 < /dev/null &`. They extend `freja-layout.json`
  (a `-before-<time>` copy is kept) and never change CPUs that are in use.
- Wine keeps a game inside CPUs 0-63. `boot` moves all threads to the game's own CPUs once its window is open.
- A game that falls back to the title screen: from commit 44597d1 the actor enters a match again by itself after
  two failed resets (`REENTER` in the run log). In older runs, stop that learner and its two actors by PID,
  run `paired_launch enter <game>`, then start the learner again; it resumes from the last saved round.
- Check a run: `results/<run>/matches.jsonl` grows, timeout matches have 1350 steps (15 per second), and
  `logs/freja-<run>.exit.log` has no `run_exit`, `run_not_started` or repeated `RESET_RETRY`.
- Speed with many games: at 60 games every game fell to 7 steps per second although only 127 of 384 CPUs were
  busy. The key-press helper (`spy/nidspy.zig`) polled by renaming a file in `/tmp`, which locks the folder.
  It now looks for the file first, and each game keeps its exchange files in its own folder in memory
  (`/dev/shm/nid-<uid>/<pid>`), because the real traffic of 60 games in one `/tmp` still cost speed. After every increase compare `steps / duration_s` of timeout matches with 15;
  the trainer itself does not refuse slow matches.
- `position unavailable for 90 consecutive reads`: `freja_wide.sh` drops that unsaved round, keeps the failure
  file in `results-failures/` and restarts the learner, at most 5 times. Count these files when reporting a run.
  A 2-session run does not do this by itself: continue it with `freja_resume.sh <option> <start> <commit>`,
  which then also restarts it after later stops of this kind.

## Runs without rounds: self-play against fixed opponents (2026-12-23)

`tools/stream_train.py`, started with `tools/freja_stream.sh <commit> <sessions per run> <start>`. Games 64-191.

- No rounds: each session starts its next match at once with a fresh copy of the learner; the learner trains on
  matches in the order they finish. State is saved every 5 matches; unsaved matches are played again after a stop.
- `selfplay`: a frozen copy joins every 100 matches without a test match. Half of the matches are against copies
  (evenly, then more often against copies that win), half against the scripted bot and the S2 model. The side the copy
  played is learned from too; `side()` rebuilds it from the position log. `tools/stream_real_check.py RUN` compares that
  rebuild with the stored moments of real matches.
- `fixed`: the same without copies.
- Progress is measured with separate test matches without random moves, 20 per fixed opponent at match 0 and every 250.
  Compare the two options on these, not on training matches: the training opponents differ.
- Matches with an unreadable fighter or below 13.5 steps per second are dropped and listed in `dropped.jsonl`. A
  session that fails four times in a row, is stuck for 15 minutes, or whose window is gone, leaves the run. More than a tenth dropped stops it.
- `python3 -m tools.stream_status ~/nf-p/pau86/results` shows progress and speed. Add one start at a time.
- `python3 -m tools.freja_close GAME ...` lists, and with `--yes` closes, the windows of finished runs.

## Reward comparison (2026-12-23)

Why: with the old reward the runs stopped getting better. In 300 recorded matches of `selfplay-w4-s0` the agent had the GO
arrow 47% of the time but moved forward at 0.017 rooms per second; holding "advance" gives about 0.05. With the opponent
behind it, it still chose a move that is not forward 43-44% of the time. The old forward reward is about 0.0002-0.0007 per
step, while the values the network predicts vary by 0.3-0.5 between moments. Both came from the same logs
(`transitions/`, `matches.jsonl`).

Four rewards, the same in everything else (fixed opponents, 8 sessions, 3 random starts each):

| Option | Per room of progress | Kill | Win / loss | Timeout |
|---|---|---|---|---|
| `fixed` (old) | 0.15 | 0.05 | +1 / -1 | -1 |
| `forward` | 1.15 | 0.05 | +1 / -1 | -1 |
| `forward-notime` | 1.15 | 0.05 | +1 / -1 | 0 |
| `progress` | 1.15 | 0 | +1 / -1 | 0 |

Progress is paid step by step and taken back when the fighter is pushed back, so walking back and forth pays nothing.

How we decide, written before the first result: test matches without random moves, 20 per fixed opponent every 250 matches.
Compare at 500, 750 and 1,000 matches, all 3 starts together (120 test matches per option and point). A reward "works" if at
two points in a row it gains more rooms than `fixed` in at least 2 of 3 starts and wins at least 10% of the test matches.
If two work, take the simpler one (`progress`). Only a reward that works goes to the large run.
