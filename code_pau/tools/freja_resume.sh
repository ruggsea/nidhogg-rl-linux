#!/bin/bash
# Continue one stopped 2-session run on Freja from its last saved match; its game windows must still be open.
# Usage (on freja):  nohup bash ~/nf-p/freja_resume.sh <option> <start> <commit> [<restarts, 5>] > /dev/null 2>&1 < /dev/null &
# Restarts by itself only after an unreadable fighter, at most <restarts> times per run counting earlier ones.
# The evidence of each stop is kept in results-failures/. (8-session runs do this inside freja_wide.sh.)
set -uo pipefail
OPT=${1:?option}; START=${2:?start}; COMMIT=${3:?commit}; MAX=${4:-5}
[ "$(hostname -s)" = freja ] || { echo "not freja"; exit 1; }
. "$HOME/nf-p/freja-env.sh"
NAME=$OPT-s$START; L=$NIDFARM/logs/freja-$NAME.exit.log
FAIL=$NIDFARM/results/$NAME/s3_failure.json; KEPT=$NIDFARM/results-failures
say() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
cd "$HOME/nf-p/base_$COMMIT/code_pau" || exit 1
if pgrep -u "$USER" -f -- "-m tools.paired_launch train $OPT $START $COMMIT\$" >/dev/null; then
  echo "$NAME is still running"; exit 1
fi
rc=0
while :; do
  if [ -e "$FAIL" ]; then
    n=$(find "$KEPT" -name "$NAME-2*.json" | wc -l)
    if ! grep -q "position unavailable for 90 consecutive reads" "$FAIL" || [ "$n" -ge "$MAX" ]; then break; fi
    mkdir -p "$KEPT"; mv -n "$FAIL" "$KEPT/$NAME-$(date -u +%Y%m%dT%H%M%SZ).json"
    say "round dropped: a fighter could not be read 90 times in a row; restart $((n+1)) of $MAX"
    sleep 5
  fi
  say "run_start pid=$$ commit=$COMMIT"
  rc=0; nice -n 15 "$HOME/nf-p/venv/bin/python3" -B -u -m tools.paired_launch train "$OPT" "$START" "$COMMIT" >> "$L" 2>&1 || rc=$?
  [ $rc != 0 ] && [ -e "$FAIL" ] || break
done
say "run_exit rc=$rc"
