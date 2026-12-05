"""Kill a run that has stopped printing, from OUTSIDE it.

The in-process watchdog (SIGALRM in train_win.py) cannot fire while the main thread is blocked on a
lock: measured 2026-12-04T18:18-19:19Z, pid 554230 sat in `futex_wait_queue` with no output for 61
minutes, STALL never printed, and no row was written after 18:17. A signal handler is Python code and
Python code cannot run on a thread that is waiting on a futex.

So the silence test lives in a separate process: it watches the log's mtime, and on silence it asks
the run for its stacks with SIGUSR1 (train_win registers faulthandler on SIGUSR1), then kills it.
That leaves the deadlock's stack in the log - evidence, not a guess about where it hung.

    python3 tools/stall_watch.py --pid 554230 --log logs/soak4.log --quiet 600
"""
import argparse
import os
import signal
import sys
import time
from pathlib import Path


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _cmdline(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            return fh.read().decode("latin1").split("\0")
    except OSError:
        return []


def matching(pattern, exclude=()):
    """Pids whose /proc/<pid>/cmdline contains `pattern` (used to prove which pid we are watching)."""
    out = []
    for name in os.listdir("/proc"):
        if not name.isdigit() or int(name) == os.getpid() or int(name) in exclude:
            continue
        try:
            with open(f"/proc/{name}/cmdline", "rb") as fh:
                cmd = fh.read().decode("latin1")
        except OSError:
            continue
        if pattern in cmd:
            out.append(int(name))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--quiet", type=float, default=600.0, help="seconds of silence before acting")
    ap.add_argument("--grace", type=float, default=5.0, help="seconds after SIGUSR1 before SIGKILL")
    ap.add_argument("--must-match", default="",
                    help="a substring of the watched process's cmdline. When the watched pid is gone "
                         "but a process still matches this, the watcher was pointed at the WRONG pid "
                         "(a wrapper): say so loudly and exit 3 instead of returning quietly.")
    args = ap.parse_args()
    if args.must_match:
        # PROVE THE TARGET BEFORE WATCHING (orchestrator 2026-12-05T00:21Z). Measured on run
        # 20261204-225848-p1449932: the launcher captured the `bash -c` wrapper (1449930) with
        # `pgrep -f train_win.py | head -1` while the python was 1449932, so watch20.log holds one
        # line - "stall_watch: pid 1449930 gone" - and the run was unwatched for its last 65 minutes.
        if args.must_match not in " ".join(_cmdline(args.pid)):
            others = matching(args.must_match)
            print(f"stall_watch: DEFECT pid {args.pid} does not match '{args.must_match}'; the "
                  f"matching pids are {others}. Point --pid at the process itself.", flush=True)
            return 3

    def mtime():
        try:
            return Path(args.log).stat().st_mtime
        except OSError:
            return None

    last = mtime()
    seen_at = time.time()
    while True:
        time.sleep(min(30.0, args.quiet / 4.0))
        if not alive(args.pid):
            # A WATCHER THAT EXITS WHILE THE RUN LIVES IS A DEFECT, NOT A QUIET RETURN.
            others = matching(args.must_match) if args.must_match else []
            if others:
                print(f"stall_watch: DEFECT watched pid {args.pid} is gone but '{args.must_match}' is "
                      f"still running (pid {others[0]}): the watcher was pointed at the wrong process",
                      flush=True)
                return 3
            print(f"stall_watch: pid {args.pid} gone", flush=True)
            return 0
        now = mtime()
        if now != last:
            last, seen_at = now, time.time()
            continue
        quiet = time.time() - seen_at
        if quiet < args.quiet:
            continue
        print(f"stall_watch: no output in {args.log} for {quiet:.0f}s "
              f"(pid {args.pid}) - asking for stacks, then killing", flush=True)
        try:
            os.kill(args.pid, signal.SIGUSR1)
        except OSError:
            pass
        time.sleep(args.grace)
        if alive(args.pid):
            try:
                os.kill(args.pid, signal.SIGKILL)
                print(f"stall_watch: killed pid {args.pid}", flush=True)
            except OSError as e:
                print(f"stall_watch: kill failed: {e!r}", flush=True)
        return 3


if __name__ == "__main__":
    sys.exit(main())
