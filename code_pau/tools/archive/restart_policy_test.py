#!/usr/bin/env python3
"""The soak loop continues after a cycle, and it says why it continues.

PLANTED FAULT (the policy as it stood until 2026-12-05T16:2xZ): `run_train_loop.sh` `break`-ed out of
`while true` after five cycles in a row wrote no episode row. Bash reports that as **rc=0**, because the
last command it ran was `break`, so `soak_loop_wrapper.log` read

    2026-12-05T15:17:44Z run_exit rc=0 pid=3674773

as if the run had finished its work - and nothing above the loop restarts it: `run_detached.sh` is a
waiter (it prints `run_start`/`run_exit`), not a supervisor, and there is no tmux pane or systemd unit
around it. So the farm with five broken cycles and a farm that completed looked identical, and pippi sat
idle from 15:17:44Z until the critic relaunched it.

Run this against the old file (`--file <copy with break restored>`) and it fails on the `break` and on
the reason line; against the fix it passes. It reads the script as text on purpose: the defect is in the
control flow, which no unit test of the trainer can see.
"""
import os
import re
import sys

DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_train_loop.sh")
CONTINUE_LINE = ("soak_loop: cycle %s end rc=%s rows=%s -> continue in %ss (%s)")


def check(path):
    src = open(path).read()
    fails = []

    if "while true; do" not in src:
        fails.append("there is no `while true` cycle at all")
        return fails
    body = src[src.index("while true; do"):]
    end = body.find("\ndone")
    body = body[:end if end > 0 else len(body)]

    # 1. nothing inside the cycle may break: a break ends the loop and bash calls it rc=0
    breaks = [ln.strip() for ln in body.splitlines() if re.fullmatch(r"\s*break\s*", ln)]
    if breaks:
        fails.append(f"the cycle body still breaks out of the loop ({len(breaks)}x): "
                     "bash reports that as rc=0, so a stopped farm looks finished")

    # 2. every cycle end must print WHY it continues, with the sleep it chose
    if CONTINUE_LINE not in src:
        fails.append("no per-cycle `continue in Ns (why)` line: a fourth stop would not be diagnosable "
                     "from loop_restarts.log alone")

    # 3. five empty cycles must be a backoff that says it is not a stop
    if "backing off, NOT stopping" not in src:
        fails.append("the five-empty-cycle case does not say it is continuing instead of stopping")
    if not re.search(r"SLEEP=300", src):
        fails.append("no 300 s backoff on five empty cycles")

    # 4. the counter has to be reset when the backoff fires, or every later cycle is "5/5" again
    if not re.search(r'if \[ "\$SLEEP" -ge 300 \]; then N_FAIL=0; fi', src):
        fails.append("N_FAIL is not reset after the backoff, so the next empty cycle re-enters it at once")

    # 5. the only exit is the pidfile guard, before the cycle starts
    tail = src[src.index("while true; do"):]
    if re.search(r"^\s*exit\b", tail, re.M):
        fails.append("an `exit` inside the cycle: the loop must not end itself while a farm is idle")
    return fails


def main(argv):
    path = DEFAULT
    if "--file" in argv:
        path = argv[argv.index("--file") + 1]
    print(f"soak loop restart policy: {path}")
    fails = check(path)
    if fails:
        for f in fails:
            print(f"  FAIL {f}")
        print("restart policy check FAILED")
        return 1
    print("  no break in the cycle; per-cycle reason line; 5 empty cycles back off and say so, "
          "counter reset; no self-exit  OK")
    print("all restart policy checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
