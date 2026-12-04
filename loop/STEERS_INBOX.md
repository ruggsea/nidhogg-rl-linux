# Steers for the nidhogg tick

Newest on top. A steer is an instruction to the next tick, not a discussion.

## 2026-12-04T11:0xZ — pi, after Gemini's read and the 09:36 decision

Stop patching training entry heuristics. Zero rolls. Zero rewarded rows. Work `loop/OVERHAUL.md` in
order, one step per tick, and paste the command output that closes the step.

1. Step 1 first: the launch must own the display it talks to. `9844e41` proved the game process
   holds no X11 socket and `:88` was a 9-day-old Xvfb; five leftovers sit on `:10 :89 :90 :91`.
   `code_pau/nidlinux.py:54 _ensure_display` accepts any display that answers, including one it did
   not start, and `clean_farm:84` never kills a stale Xvfb. Fix both, then refuse to continue unless
   the launched game pid holds an X11 socket fd.
2. Do not touch the 6 px identity floor or the `fast_state` re-bind this tick. They judge an
   existing row; there is no row until step 1 passes.
3. The `4.53e-41` is closed as a non-issue (`code_pau/spy/selftest.py:38-44`). Do not spend a tick
   on struct layout.
4. Every edit to `code_pau/spy/nidspy.zig` rebuilds `nidspy.so` and passes `selftest.py` in the
   same tick, or the edit is reverted.
5. One relaunch trigger only: `entry_health.stuck`. Four sites still decide on their own
   (`docs/STATE.md` item 1); close them.
6. No new probe scripts in `code_pau/tools/`. If a probe is needed, it replaces one.
7. Report blocks with pid, file:line and raw output. Never a win rate while `outcome_term` is
   `absent`.
8. The farm is pippi, display `:88` (`LIMITATIONS.md:1-2`). The driver still says artemis; use
   pippi paths.
9. If step 5 shows no idle-vs-kill separation within 12 hours, write `loop/VERDICT.md` and stop.
