#!/bin/bash
# The campaign loop: run train_win; if it exits (the stall watchdog exits 3), start a fresh process.
# Each process writes its own timestamped log and its own run dir (the name carries the pid), so a
# restart never reuses a run name. A file, so the ssh command line stays short and cannot match itself.
cd /home/ruggsea/nf-p/pau86 || exit 1
mkdir -p art logs
source /home/ruggsea/nf-p/pau86/env.sh
pkill -9 -f 'code_pau/train_win' 2>/dev/null
pkill -9 -f 'Nidhogg\.exe' 2>/dev/null
pkill -9 -f 'proton.*waitforexitandrun' 2>/dev/null
sleep 3
while true; do
  L="logs/train_win_$(date -u +%Y%m%dT%H%M%SZ).log"
  NID_SKIP_DOCTOR=1 /home/ruggsea/nf-p/venv/bin/python3 -u \
    /home/ruggsea/nf-p/code_pau/train_win.py \
    --instances 1 --gens 40 --pop 1 --reps 3 --window 45 > "$L" 2>&1
  rc=$?
  printf 'loop: train_win rc=%s at %s log=%s\n' "$rc" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$L" \
    >> logs/loop_restarts.log
  # BACKSTOP (supervisor 2026-12-03T20:0xZ): the launcher sees every cycle, so it counts consecutive
  # failed cycles itself. Whichever mechanism trips first, the loop stops instead of cycling forever.
  if [ "$rc" -ne 0 ]; then
    N_FAIL=$(( ${N_FAIL:-0} + 1 ))
  else
    N_FAIL=0
  fi
  printf 'loop: consecutive failed cycles %s/3\n' "$N_FAIL" >> logs/loop_restarts.log
  if [ "$N_FAIL" -ge 3 ]; then
    printf 'RELAUNCH-CAP reached 3 (stage=launcher) - not restarting: no fresh wine, no fresh display, no fresh log. Exit 15.\n' \
      | tee -a logs/loop_restarts.log
    break
  fi
  if [ "$rc" -eq 15 ]; then
    printf 'loop: rc=15 = the relaunch cap was reached (run dir keyed); NOT restarting.\n' \
      | tee -a logs/loop_restarts.log
    break
  fi
  if [ "$rc" -eq 4 ]; then
    printf 'loop: rc=4 = the relaunch cap was reached; NOT restarting. Fix the entry, then start me again.\n' \
      | tee -a logs/loop_restarts.log
    break
  fi
  if [ "$rc" -eq 5 ]; then
    printf 'loop: rc=5 = the launch spy gate refused (spy not answering); NOT restarting.\n' \
      | tee -a logs/loop_restarts.log
    break
  fi
  pkill -9 -f 'Nidhogg\.exe' 2>/dev/null
  sleep 5
done
