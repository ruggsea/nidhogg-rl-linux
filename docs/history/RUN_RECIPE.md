# Pre-league R2 attempt run recipe archive (2026-12-02)

> Moved verbatim from `docs/RUN_RECIPE.md` (`5faffff`, 40 lines, 1 headings = 1 `#` + 0 `##` + 0 `###`, body sha256 `19cf55a441dc9d38dcc90fa1567a1735c7c3f0359ecf38d43d03aab74fe9a3ab`) on 2026-12-11. Pre-league R2 attempt runbook (`PREREG-OPTION2-ADVANCE.md`, `produced_win_probe.py`, `enter_live.py`), superseded by `PLAN_SELFPLAY.md` (`0fb45d9` / `d625ba3`). Nothing was deleted.

---

# Engineer run recipe — one R2 attempt, in order

Written 2026-12-02T16:45Z because the supervisor flagged the same omission three times in one day: a tool
was edited on pippi, a run passed through it, and the change was still uncommitted when the row was written,
so the run could not be reconstructed from the repository. Step 0 is that fix. Each step names the command
that shows it was done; nothing here changes the pre-registration.

Target: one row in `~/nf-p/pau86/results/runs/r2_produced_win/runs.jsonl`, judged by
`docs/PREREG-OPTION2-ADVANCE.md` and by two independent judges (`tools/critic_judge.py` and the probe's own
`judge_forward`). Budget and the void cap: §4 and §9 of that file.

0. **Commit and push the tools BEFORE the run that uses them.** Every file the run will import must be
   committed with what it changed, and pushed to `fork`, before the first command of that run:
   ```
   git status --short code_pau/tools/ && git add -A code_pau/tools/ \
     && git commit -m "<tool>: <what changed, measured how>" && git push fork HEAD
   git status --short          # must be empty before step 1
   ```
   A tool changed after a row was written means that row cannot be reconstructed. `produced_win_probe.py` is
   the file every attempt passes through; `enter_live.py`, `role_probe.py` and the probes are the same.
1. **Deploy exactly what was committed** and check the copy is the same file:
   `scp -q code_pau/tools/<tool>.py pippi:~/nf-p/code_pau/tools/` and then
   `ssh pippi 'md5sum ~/nf-p/code_pau/tools/<tool>.py'` against `md5 code_pau/tools/<tool>.py`.
2. **Enter, and require a live round before opening a window.** One command:
   `ssh pippi 'source ~/nf-p/pau86/env.sh; cd ~/nf-p/code_pau && timeout 700 ~/nf-p/venv/bin/python3
   tools/enter_live.py --tries 2 --arena-only && timeout 900 ~/nf-p/venv/bin/python3
   tools/produced_win_probe.py --mode goal --ident --require-live --seconds <N> --tag r2_attempt3c_<stamp>'`
   The gate must show our own key moving a fighter record and a P2 arrow moving the record of the opposite
   type. No live round means **no window and no row** — say so instead, with the log path.
3. **Read the row back** from `runs.jsonl` plus its `samples_path`, and judge it with both judges. A
   disagreement between the judges is reported, never resolved by the engineer.
4. **Write the result in the same turn**: the row's numbers, the verdict, `LIMITATIONS.md` for what is now
   known not to hold, `DECISIONS.md` for any fork taken, `state/mail/engineer.md` for the critic.
5. **Commit and push the records**, and note in the commit message which row the commit is about.

Known traps this recipe does not fix, all measured 2026-12-02 (`LIMITATIONS.md` L118-L122, the critic's
`docs/R2_VERDICT.md`): the fighter record address read by `identify()` can go stale inside the window
(the room reading is independent of it); a held key has not been shown to keep driving the fighter; and the
spy's anchor handshake settles on `score-only`, which publishes once and freezes, when the identified actor
is a type-155 record.
