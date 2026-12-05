#!/bin/bash
# The soak loop: run train_win; when it exits, clean the farm up and start a fresh one. One process,
# one log, one run dir (the run dir carries the pid), so a restart never reuses a name.
#
# IT NEVER EXITS ON ITS OWN (2026-12-05T16:23Z). The only exit is the pidfile guard below: a finished
# cycle, a cycle with rows, and five cycles in a row that wrote nothing all continue, and each says in
# loop_restarts.log why it continued. An earlier version `break`-ed after five empty cycles, which bash
# reports as `rc=0` (the last command run is `break`), so a stopped farm was indistinguishable from a
# completed one in soak_loop_wrapper.log - that is how pippi came to sit idle at 15:17:44Z today.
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
# PULSE MODE, off by default - the dose arm FALSIFIED it on 2026-12-05T05:06Z: one 2.00 s keydown on
# `d` moves our fighter 219 px (110 px/s) while 12 short presses over the same 2.00 s move it 5 px. The
# game reads the key STATE; a held key IS sustained. `NID_HOLD_MODE=pulse` stays available for one A/B,
# but the loop starts the trainer in hold mode.
_HOLD_MODE=${NID_HOLD_MODE:-hold}
while true; do
    N_CYCLE=$((N_CYCLE + 1))
    STAMP=$(date -u +%Y%m%d-%H%M%S)
    L="logs/soak_loop_${STAMP}.log"
    kill_wine_side
    rm -rf inst/0                     # copied back from the template by nidlinux.ensure_instance
    echo 0 > relaunch_count
    printf 'soak_loop: cycle %s starting train_win pid soon, log=%s at %s mode=%s\n' \
        "$N_CYCLE" "$L" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$_HOLD_MODE" >> logs/loop_restarts.log

    # PULSE MODE is OFF by default. Measured 2026-12-05T05:06Z (run 20261205-050240-p2264248, entry):
    # DOSE-ARM hold=2.00s -> 219.0 px; pulse 12 presses in 2.00s -> 5.0 px; 0.30s press -> 18.0 px. The
    # game reads the key state, so a held key is sustained and pulsing is strictly worse. The earlier
    # "a press moves and a hold does not" reading came from windows whose keys were mostly NOT movement
    # (the new `act_pct` row field names them), not from the actuator. NID_HOLD_MODE=pulse is kept for A/B.
    NID_SKIP_DOCTOR=1 NID_PRESS_HOLD=0.12 NID_HOLD_MODE="$_HOLD_MODE" "$PY" -u "$TRAIN" \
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
    # ROWS ARE PROGRESS, A NON-ZERO EXIT IS NOT A WALL. Every cycle tonight ended rc=3 with 5-6 episode
    # rows written, each ending for a named reason that was then fixed (game-pid wait, stage clock); a
    # guard that stops the farm on five rc=3 cycles stops it for doing exactly its job. So count the rows
    # this cycle wrote (run dirs are named YYYYmmdd-HHMMSS-p<pid>, so a name >= the cycle's start stamp is
    # this cycle's) and treat a cycle with rows as progress. Only cycles that write NOTHING are failures.
    NEWROWS=$("$PY" - "$STAMP" <<'PYEOF'
import glob, os, sys
t0 = sys.argv[1]
n = 0
for p in glob.glob("/home/ruggsea/nf-p/pau86/results/runs/*/episodes.jsonl"):
    if os.path.basename(os.path.dirname(p)) >= t0:
        try:
            n += sum(1 for _ in open(p))
        except OSError:
            pass
print(n)
PYEOF
)
    printf 'soak_loop: cycle %s train_win rc=%s rows=%s at %s log=%s\n' \
        "$N_CYCLE" "$rc" "$NEWROWS" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$L" >> logs/loop_restarts.log

    if [ "$rc" -eq 0 ] || [ "${NEWROWS:-0}" -gt 0 ]; then
        N_FAIL=0
        SLEEP=10
        WHY="progress (rc=$rc rows=$NEWROWS)"
    else
        N_FAIL=$((N_FAIL + 1))
        SLEEP=10
        WHY="no rows this cycle (rc=$rc), $N_FAIL in a row"
        if [ "$N_FAIL" -ge 5 ]; then
            SLEEP=300
            WHY="5 cycles in a row wrote no episode row - backing off, NOT stopping"
        fi
    fi
    printf 'soak_loop: consecutive cycles-with-no-rows %s/5\n' "$N_FAIL" >> logs/loop_restarts.log
    # THE LOOP DOES NOT EXIT (supervisor 2026-12-05T16:23Z; third stop of the day). Until this line the
    # five-empty-cycle case `break`-ed out of `while true`, and because the last command bash ran was
    # `break`, the script exited 0 - which `soak_loop_wrapper.log` recorded as
    # `run_exit rc=0 pid=3674773` at 15:17:44Z, 21 min after launch, reading like a clean finish. Nothing
    # above the loop notices an exit: run_detached.sh is a waiter (it prints run_start/run_exit), not a
    # supervisor, and there is no tmux pane or systemd unit around it. So a farm with five broken cycles
    # and a farm that had finished its work looked identical, and pippi sat idle. Empty cycles now buy a
    # 300 s backoff and the loop says WHY it is continuing; only the pidfile guard at the top ends it.
    printf 'soak_loop: cycle %s end rc=%s rows=%s -> continue in %ss (%s) at %s\n' \
        "$N_CYCLE" "$rc" "$NEWROWS" "$SLEEP" "$WHY" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
        >> logs/loop_restarts.log
    if [ "$SLEEP" -ge 300 ]; then N_FAIL=0; fi
    sleep "$SLEEP"
done
