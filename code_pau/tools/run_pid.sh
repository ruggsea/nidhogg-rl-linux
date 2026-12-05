#!/bin/sh
# The pid of the RUNNING trainer python, on stdout. Exit 1 and say why when there is none.
#
# WHY THIS FILE EXISTS (orchestrator 2026-12-05T00:21Z): the launcher captured the pid with
#     P=$(pgrep -f "python3 -u /home/ruggsea/nf-p/code_pau/train_win[.]py" | head -1)
# and on pippi that pattern matches the `bash -c ... python3 -u ...` WRAPPER as well as the python.
# It returned the wrapper (1449930) instead of the python (1449932), so tools/stall_watch.py watched
# the wrapper, printed "pid 1449930 gone", returned 0, and left the run unwatched for its remaining
# 65 minutes. The case the watcher was built for (a 61-minute futex deadlock) would have slipped
# through again.
#
# So the pid is resolved by reading /proc/<pid>/cmdline and keeping only a process whose argv[0] IS
# the venv python and whose argv[1] is train_win.py. Anything else is an error, loudly.
PY=/home/ruggsea/nf-p/venv/bin/python3
TRAINER=/home/ruggsea/nf-p/code_pau/train_win.py

found=""
for p in $(pgrep -f "train_win[.]py" 2>/dev/null); do
    [ -r "/proc/$p/cmdline" ] || continue
    cmd=$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null)
    case "$cmd" in
        "$PY -u $TRAINER"*|"$PY $TRAINER"*)
            # the -u makes it "python3 -u train_win.py"; accept both spellings
            found="$p"
            ;;
    esac
done

if [ -z "$found" ]; then
    echo "run_pid: no running trainer python (looked for argv[0]=$PY and argv[1]=$TRAINER)" >&2
    exit 1
fi
echo "$found"
