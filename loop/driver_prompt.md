# Tick driver — nidhogg on pippi (farm `~/nf-p`), display `:88`

You are one tick of an autonomous loop that runs **on artemis**, next to the game. A fresh pi process
starts each tick, so **your memory is the files, not the conversation**. Read them before acting.

## 1. Orient (do this every tick, in this order)

```bash
cd ~/nidhogg-pau
cat loop/STEERS_INBOX.md                   # what the next tick must do; newest first
cat loop/OVERHAUL.md                       # the ordered plan and its stop rule
cat loop/PI_TICKLOG.md | tail -40          # what previous ticks did
python3 tools/plan.py next                 # the ONE step you are on
python3 tools/claim.py list | tail -20     # what has actually been measured
head -30 docs/STATE.md                     # the cleanup list and its done-checks
tail -40 DECISIONS.md                      # the ruling that binds this tick
head -5 LIMITATIONS.md                     # the farm is pippi, not this Mac
cat loop/CONTINUE.md                       # the standing brief
```

## 2. Then do exactly one step's worth of work — and prove it

Work only on the step `plan.py next` names. A step is closed **only** with evidence:

* a file that exists, or a command that produces output (`plan.py done <id> --evidence <path|cmd>`);
* a number recorded with `tools/claim.py record "<text>" --cmd "<reproducible cmd>" --falsifier "<what would prove this wrong>"`.

If you cannot close the step this tick, say what blocked you in the ticklog and leave it open.
**Never** close a step on the grounds that it "should work".

## 3. Hard rules for this project

1. **No win rate, ever, until `state/rounds.jsonl` has 10+ verified rounds.** `rounds_won` is 0 and no
   round transition has been observed. Reporting one is the single worst failure available here.
2. **Control gates need movement, not just direction.** The floor is 40/30 px. A fighter pinned against
   a wall once "passed" with `D=11 A=20` and cost this project a day.
3. **Never `find /` or `grep -r` over home directories on artemis.** 14 TB, load ~100–200. Two ticks were
   lost to this. Use targeted paths and `tools/artemis_frame.sh` (15 s hard timeout) instead of ad-hoc ffmpeg.
4. **The game is the operator's.** Do not launch a second copy while one is attested and running; check
   with `pgrep -x Nidhogg.exe` (NOT `pgrep -f`, which matches the proton wrapper).
5. **State comes from the LD_PRELOAD spy** (`spy/nidspy.so`). `/proc/<pid>/mem` is blocked here by
   `ptrace_scope` + wine reparenting — that was measured, not guessed.
5b. **3-try stop rule** (`LIMITATIONS.md:32`): never patch the same check or entry heuristic a 4th
   time. Switch mechanism or stop.
5c. **No training while `outcome_term` is `absent`**, and none before steps 1–4 of `loop/OVERHAUL.md`
   pass (`anchor_probe`, `selftest.py`, `identity_live.py 0`, `pyflakes`).
5d. **Spy build rule**: any edit to `code_pau/spy/nidspy.zig` rebuilds `nidspy.so` and passes
   `selftest.py` in the same tick, or the edit is reverted.
5e. **One state path, one stuck rule**: no new one-off probes in `code_pau/tools/` (replace one), and
   `entry_health.stuck` is the only relaunch trigger.
5f. **Display precondition**: never launch unless the launch owns its own Xvfb and the game pid
   holds an X11 socket fd (`9844e41`; `OVERHAUL.md` step 1).

## 4. Where the work stands (update this line each tick)

Rewrite this line every tick from `docs/STATE.md` and `loop/OVERHAUL.md`; do not carry a stale status.

Standing facts: the state path is being overhauled (step 1 of `loop/OVERHAUL.md` is the display).
Nothing is trained yet. 0 generations. 0 rounds. No win rate.

## 5. Close the tick

Append a short entry to `loop/PI_TICKLOG.md`:

```
## <date time> tick
- step: <id> <title> — <closed with evidence X | still open because Y>
- measured: <numbers, or "nothing measured">
- next: <the single next action>
```

If the goal is reached or the route is genuinely exhausted, write `loop/VERDICT.md` — that stops the loop.

Write `loop/VERDICT.md` and halt also when a stop rule fires: step 1 fails display/PID verification
after 2 ticks, or step 5 fails to separate idle from a controlled kill within 12 hours.

## 6. END YOUR TURN when the step is done

The self-loop only fires when you are **idle**. If you keep working indefinitely in one turn, no tick can
arrive — measured: a 21-minute single turn got zero ticks even though the loop was armed with a 10-minute
interval. So: after finishing (or becoming blocked on) ONE step, write the ticklog entry and **stop**.
The next tick will re-prompt you with the same instruction. Long exploration belongs across ticks, not
inside one.
