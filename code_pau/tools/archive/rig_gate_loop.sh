#!/usr/bin/env bash
# Up to 6 launches of tools/rig_gate.py against instance 0; stop at 3 passes.
# Critic's bound: each launch is a clean relaunch + multiplayer entry + bind 155 to the record
# whose x answers our keys + the 30 s d/a walk + P2 Left/Right on 244. One dated log, one line
# per launch. Under `timeout` so a hung instance cannot eat the loop.
# Usage: rig_gate_loop.sh <logfile>
set -u
LOG="${1:?usage: rig_gate_loop.sh <logfile>}"
HERE="$(cd "$(dirname "$0")" && pwd)"
PY=/home/ruggsea/nf-p/venv/bin/python
launch=0
pass=0
while [ "$launch" -lt 6 ] && [ "$pass" -lt 3 ]; do
  launch=$((launch + 1))
  echo "--- launch $launch start $(date -u +%Y-%m-%dT%H:%M:%SZ)" >>"$LOG"
  out=$(timeout 420 "$PY" "$HERE/rig_gate.py" 2>&1)
  rc=$?
  echo "$out" | grep -E '^(IDENT|bound|GATE |WALK|JUMP)' >>"$LOG"
  line=$(echo "$out" | grep -E '^GATE actor' | tail -1)
  printf 'launch %d rc=%d %s\n' "$launch" "$rc" "$line" >>"$LOG"
  case "$line" in
    *"=> LIVE"*) pass=$((pass + 1)) ;;
  esac
done
echo "LOOP DONE launches=$launch passes=$pass $(date -u +%Y-%m-%dT%H:%M:%SZ)" >>"$LOG"
