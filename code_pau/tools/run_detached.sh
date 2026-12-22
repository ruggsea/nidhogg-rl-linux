#!/bin/bash
# Detached long-run launcher that LOGS THE EXIT CODE (PROTOCOL §8: "Exit code captured
# in the log (137 or 143 means it was killed: find out by whom)"). The 17:37Z death of
# run 20261129-162759-p3192159 was silent because the process was reparented to init with
# no waiter, so its code could not be recovered. This wrapper is the waiter.
#
# Usage (from a Mac ssh command; ssh returns at once):
#   ssh pippi "setsid nohup bash ~/nf-p/code_pau/tools/run_detached.sh <logfile> \
#              ~/nf-p/venv/bin/python train_win.py --gens 6 ... < /dev/null & "
#
# The wrapper runs in the detached session, so `wait` and `$?` are valid.
set -u
LOG="$1"; shift
{
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) run_start pid=$$ cmd=$*"
  "$@"
  rc=$?
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) run_exit rc=$rc pid=$$ (137=SIGKILL, 143=SIGTERM; find who)"
} >> "$LOG" 2>&1