#!/bin/bash
# Start runs in which one learner trains from many games at the same time, on Freja.
# Usage (on freja):  bash ~/nf-p/base_<commit>/code_pau/tools/freja_wide.sh <commit> <games per run> <start> [<start> ...]
# Each start adds one run per option (death costs, death free). Running games and learners are not touched.
# The runs start independently of each other: a game that fails to open stops only its own run.
set -euo pipefail
COMMIT=${1:?commit}; WIDTH=${2:?games per run}; shift 2
STARTS="$*"; [ -n "$STARTS" ] || { echo "no starts given"; exit 1; }
CODE=$(cd "$(dirname "$0")/.." && pwd)
. "$HOME/nf-p/freja-env.sh"
export PY="$HOME/nf-p/venv/bin/python3 -B -u" LOGS=$NIDFARM/logs COMMIT WIDTH
cd "$CODE"
[ "$(hostname -s)" = freja ] || { echo "not freja"; exit 1; }

# 1. CPUs. Our whole farm may use at most half of the CPU that is free (2 CPUs per game, measured 1.9).
RUNS=$($PY - "$WIDTH" $STARTS <<'PYEOF'
import json, os, sys, time
from pathlib import Path
from tools import baseline_runs as runs, paired_launch as launch
width, *starts = map(int, sys.argv[1:])
cfgs = [runs.settings(o, s, width) for s in starts for o in runs.OPTIONS]
def sample():
    out = {}
    for line in Path('/proc/stat').read_text().splitlines():
        f = line.split()
        if f[0].startswith('cpu') and f[0][3:].isdigit():
            v = list(map(int, f[1:9])); out[int(f[0][3:])] = (sum(v), v[3])
    return out
a = sample(); time.sleep(5); b = sample()
idle = {c: (b[c][1]-a[c][1]) / max(1, b[c][0]-a[c][0]) for c in b}
new_games = sum(len(c['instances']) for c in cfgs)
if 2*new_games > sum(idle.values())/2:
    raise SystemExit(f'{new_games} games need more than half of the {sum(idle.values()):.0f} free CPUs')
cpus = sorted(os.sched_getaffinity(0), key=lambda c: idle[c], reverse=True)
path = launch.FREJA_LAYOUT
old = json.loads(path.read_text())
new = launch.freja_extend(old, cpus, [i for c in cfgs for i in c['instances']],
                          [c['instances'][0]//2 for c in cfgs], share=True)
path.with_name(path.stem + f'-before-{int(time.time())}.json').write_text(json.dumps(old))
tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(new)); tmp.rename(path)
for c in cfgs:
    print(c['option'], c['random_start'], runs.folder(c['option'], c['random_start'], width), *c['instances'])
PYEOF
)

# 2. One detached job per run: open its games, enter a match in each, then learn.
one_run() {
  local opt=$1 start=$2 name=$3; shift 3
  local L=$LOGS/freja-$name.exit.log i t
  say() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
  # Opening one game takes about 80 s of waiting, so the games of a run open together, 5 s apart.
  local pids=() failed=0
  for i in "$@"; do
    mkdir -p "$NIDFARM/art/$i"
    NIDART=$NIDFARM/art/$i nice -n 15 $PY -m tools.paired_launch boot $i >> "$LOGS/freja-boot-$i.log" 2>&1 &
    pids+=("$!:$i"); sleep 5
  done
  for i in "${pids[@]}"; do
    wait "${i%%:*}" || { say "game ${i##*:} did not open"; failed=1; }
  done
  [ $failed = 0 ] || { say "run_not_started"; return 1; }
  for i in "$@"; do
    for t in 1 2 3; do
      NIDART=$NIDFARM/art/$i nice -n 15 $PY -m tools.paired_launch enter $i >> "$LOGS/freja-enter-$i.log" 2>&1 && break
      say "game $i did not enter a match, try $t"   # after 3 tries the actor keeps trying by itself
    done
  done
  say "run_start pid=$BASHPID commit=$COMMIT games=$*"
  # One match with an unreadable fighter stops the learner before anything of that round is saved. For that
  # error only, keep the evidence and continue from the last saved round, at most 5 times.
  local rc fail=$NIDFARM/results/$name/s3_failure.json kept=$NIDFARM/results-failures
  for t in 0 1 2 3 4 5; do
    rc=0
    nice -n 15 $PY -m tools.paired_launch train "$opt" "$start" "$COMMIT" --games "$WIDTH" >> "$L" 2>&1 || rc=$?
    [ $rc != 0 ] && [ $t -lt 5 ] && grep -q "position unavailable for 90 consecutive reads" "$fail" 2>/dev/null || break
    mkdir -p "$kept"; mv "$fail" "$kept/$name-$(date -u +%Y%m%dT%H%M%SZ).json"
    say "round dropped: a fighter could not be read 90 times in a row; restart $((t+1)) of 5"
    sleep 20
  done
  say "run_exit rc=$rc"
}
export -f one_run
while read -r line; do
  nohup bash -c 'one_run "$@"' one_run $line > /dev/null 2>&1 < /dev/null &
  echo "starting: $line"
done <<< "$RUNS"
