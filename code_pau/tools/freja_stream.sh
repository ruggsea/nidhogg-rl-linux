#!/bin/bash
# Start runs without rounds (tools/stream_train.py) on Freja: for each random start one self-play run and one run
# against the fixed opponents.
# OPTIONS="fixed forward" before the command chooses other kinds of run (tools/baseline_runs.py, STREAM).
# Usage (on freja):  bash ~/nf-p/base_<commit>/code_pau/tools/freja_stream.sh <commit> <sessions per run> <start> [<start> ...]
# Add one start at a time and check the speed (steps_per_s in the output of tools/stream_status.py) before the next.
# Close the games of finished runs first (tools/freja_close.py). Running games and learners are not touched.
set -euo pipefail
COMMIT=${1:?commit}; WIDTH=${2:?sessions per run}; shift 2
STARTS="$*"; [ -n "$STARTS" ] || { echo "no starts given"; exit 1; }
CODE=$(cd "$(dirname "$0")/.." && pwd)
. "$HOME/nf-p/freja-env.sh"
export PY="$HOME/nf-p/venv/bin/python3 -B -u" LOGS=$NIDFARM/logs COMMIT WIDTH OPTIONS=${OPTIONS:-selfplay fixed}
cd "$CODE"
[ "$(hostname -s)" = freja ] || { echo "not freja"; exit 1; }

# 1. CPUs: 3 per session on whole cores, shared by groups of 8 sessions, and one per learner. The 24 busiest CPUs that are not
#    ours stay out, for other people; everything of ours also runs at low priority (nice 15).
RUNS=$($PY - "$WIDTH" $STARTS <<'PYEOF'
import json, os, sys, time
from pathlib import Path
import nidlinux as n
from tools import baseline_runs as runs, paired_launch as launch
width, *starts = map(int, sys.argv[1:])
cfgs = [runs.settings(o, s, width) for s in starts for o in os.environ['OPTIONS'].split()]
def sample():
    out = {}
    for line in Path('/proc/stat').read_text().splitlines():
        f = line.split()
        if f[0].startswith('cpu') and f[0][3:].isdigit():
            v = list(map(int, f[1:9])); out[int(f[0][3:])] = (sum(v), v[3])
    return out
a = sample(); time.sleep(5); b = sample()
idle = {c: (b[c][1]-a[c][1]) / max(1, b[c][0]-a[c][0]) for c in b}
path = launch.FREJA_LAYOUT
old = json.loads(path.read_text())
shown = {d for _, d in n._scan_games()}
kept = launch.freja_release(old, {i for i in range(runs.GAME_IDS) if f':{88+i}' in shown})
used = {c for k in kept for g in kept[k] for c in g}
for d in Path('/proc').iterdir():  # a learner that still runs keeps its CPUs, also when its first game is closed
    try:
        if d.name.isdigit() and d.stat().st_uid == os.getuid() and b'tools.paired_launch\0train' in (d/'cmdline').read_bytes():
            cpus = os.sched_getaffinity(int(d.name))
            used |= cpus if len(cpus) <= 4 else set()
    except OSError:
        pass
def core(c):
    return sorted(map(int, Path(f'/sys/devices/system/cpu/cpu{c}/topology/thread_siblings_list').read_text().replace('-', ',').split(',')))
cores = {tuple(core(c)) for c in os.sched_getaffinity(0)}
cores = sorted((k for k in cores if not used & set(k)), key=lambda k: min(idle[c] for c in k), reverse=True)[:-12]
free = [c for k in cores for c in k]
games = [i for c in cfgs for i in c['instances']]
free = free[:3*len(games) + len(cfgs)]
new = launch.freja_groups(kept, free, games, [c['instances'][0]//2 for c in cfgs])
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
  local pids=()
  for i in "$@"; do
    mkdir -p "$NIDFARM/art/$i"
    NIDART=$NIDFARM/art/$i nice -n 15 $PY -m tools.paired_launch boot $i >> "$LOGS/freja-boot-$i.log" 2>&1 &
    pids+=("$!:$i"); sleep 5
  done
  for i in "${pids[@]}"; do
    wait "${i%%:*}" || say "game ${i##*:} did not open"   # the run goes on without it
  done
  pids=()
  for i in "$@"; do
    ( for t in 1 2 3; do
        NIDART=$NIDFARM/art/$i nice -n 15 $PY -m tools.paired_launch enter $i >> "$LOGS/freja-enter-$i.log" 2>&1 && exit 0
        say "game $i did not enter a match, try $t"
      done ) &
    pids+=($!); sleep 2
  done
  wait "${pids[@]}" || true
  say "run_start pid=$BASHPID commit=$COMMIT games=$*"
  local rc=0
  nice -n 15 $PY -m tools.paired_launch train "$opt" "$start" "$COMMIT" --games "$WIDTH" >> "$L" 2>&1 || rc=$?
  say "run_exit rc=$rc"
}
export -f one_run
while read -r line; do
  nohup bash -c 'one_run "$@"' one_run $line > /dev/null 2>&1 < /dev/null &
  echo "starting: $line"
done <<< "$RUNS"
