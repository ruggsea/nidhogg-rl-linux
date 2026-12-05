#!/bin/bash
# The soak loop: run train_win; when it exits, clean the farm up and start a fresh one. One process,
# one log, one run dir (the run dir carries the pid), so a restart never reuses a name.
#
# WHY IT EXISTS (supervisor 2026-12-05T03:30Z): three times tonight a run ended after a few episodes
# and nothing relaunched it, so pippi sat idle between turns. The old `run_train.sh` restarts too, but
# it (a) leaves the wine side alone between cycles, so proot + Xvfb :88 survive and the *next* launch
# inherits a display nobody answers on (the 2026-12-04 root cause), (b) starts no stall watcher, and
# (c) uses different training arguments. This is the manual recipe I have been running by hand, in a
# file, with the same numbers.
#
# Nothing here matches its own command line: the kill lists come from `pgrep -x` (process name) and
# from /proc cmdlines, never from a `pgrep -f` pattern that the wrapper itself contains. That mistake
# cost two ssh sessions tonight (exit 255, the shell killed itself).
set -u
FARM=/home/ruggsea/nf-p/pau86
PY=/home/ruggsea/nf-p/venv/bin/python3
TRAIN=/home/ruggsea/nf-p/code_pau/train_win.py
TOOLS=/home/ruggsea/nf-p/code_pau/tools
LOCK=$FARM/logs/soak_loop.pid

cd "$FARM" || exit 1
mkdir -p logs

if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; then
    echo "soak_loop: already running (pid $(cat "$LOCK")) - refusing to start a second one" >&2
    exit 1
fi

source "$FARM/env.sh"
echo $$ > "$LOCK"
trap 'rm -f "$LOCK"' EXIT

kill_wine_side() {
    # game, steam, the wine desktop, then the proot/Xvfb pair that owns :88. Names only (`-x`), or a
    # /proc cmdline read, so this script can never match itself.
    local p
    for p in $(pgrep -x Nidhogg.exe) $(pgrep -x steam.exe) $(pgrep -x explorer.exe); do
        kill -9 "$p" 2>/dev/null
    done
    for p in $(pgrep -x python3); do
        case "$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null)" in
            *proton*|*train_win*) kill -9 "$p" 2>/dev/null ;;
        esac
    done
    sleep 2
    for p in $(pgrep -x proot); do kill -9 "$p" 2>/dev/null; done
    for p in $(pgrep -x Xvfb); do
        case "$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null)" in
            *":88 "*) kill -9 "$p" 2>/dev/null ;;
        esac
    done
    sleep 2
}

N_FAIL=0
N_CYCLE=0
while true; do
    N_CYCLE=$((N_CYCLE + 1))
    STAMP=$(date -u +%Y%m%d-%H%M%S)
    L="logs/soak_loop_${STAMP}.log"
    kill_wine_side
    rm -rf inst/0                     # copied back from the template by nidlinux.ensure_instance
    echo 0 > relaunch_count
    printf 'soak_loop: cycle %s starting train_win pid soon, log=%s at %s\n' \
        "$N_CYCLE" "$L" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> logs/loop_restarts.log

    NID_SKIP_DOCTOR=1 NID_PRESS_HOLD=0.12 "$PY" -u "$TRAIN" \
        --instances 1 --gens 8 --pop 2 --reps 3 --window 45 --init > "$L" 2>&1 &
    TRAIN_BG=$!

    # the watcher must watch the python, not this wrapper (logs/watch20.log, 2026-12-04: it watched the
    # wrapper, concluded the run was over, and left the python unwatched for 65 minutes)
    sleep 12
    P=$("$TOOLS/run_pid.sh" 2>>logs/loop_restarts.log)
    if [ -n "${P:-}" ]; then
        setsid -f env "$PY" -u "$TOOLS/stall_watch.py" --pid "$P" --log "$FARM/$L" \
            --quiet 600 --must-match code_pau/train_win.py > "logs/watch_loop_${STAMP}.log" 2>&1
    else
        printf 'soak_loop: cycle %s no python pid after 12 s (see the run log)\n' "$N_CYCLE" \
            >> logs/loop_restarts.log
    fi

    wait "$TRAIN_BG"
    rc=$?
    # no need to kill the watcher: it exits on its own when the watched pid goes (and says DEFECT if a
    # matching process is still alive, which is the case we would want to read)
    printf 'soak_loop: cycle %s train_win rc=%s at %s log=%s\n' \
        "$N_CYCLE" "$rc" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$L" >> logs/loop_restarts.log

    if [ "$rc" -eq 0 ]; then
        N_FAIL=0
    else
        N_FAIL=$((N_FAIL + 1))
    fi
    printf 'soak_loop: consecutive non-zero cycles %s/5\n' "$N_FAIL" >> logs/loop_restarts.log
    if [ "$N_FAIL" -ge 5 ]; then
        printf 'soak_loop: 5 cycles in a row exited non-zero - stopping so a human can read the logs.\n' \
            >> logs/loop_restarts.log
        break
    fi
    sleep 10
done
