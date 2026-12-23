#!/bin/bash
# Start the four comparison runs (death costs / death free, random starts 0 and 1) on Freja.
# Usage (on freja):  bash ~/nf-p/base_<commit>/code_pau/tools/freja_start.sh <commit>
# Order: environment, frozen CPU layout, boot 8 games, enter a match in each, then 4 learners.
# Everything runs at nice 15. Stops at the first error; nothing is retried blindly.
set -euo pipefail
COMMIT=${1:?commit}
CODE=$(cd "$(dirname "$0")/.." && pwd)
. "$HOME/nf-p/freja-env.sh"
PY="$HOME/nf-p/venv/bin/python3 -B -u"
LOGS=$NIDFARM/logs
cd "$CODE"

[ "$(hostname -s)" = freja ] || { echo "not freja"; exit 1; }
if pgrep -u "$USER" -f 'Nidhogg.exe|tools.t1_host|paired_launch' >/dev/null; then
  echo "games or launchers already running; stop them first"; exit 1
fi

# 1. Frozen CPU layout from the idlest CPUs (5 s sample), written once.
if [ ! -e "$NIDFARM/freja-layout.json" ]; then
  $PY - <<'EOF'
import json, os, time
from pathlib import Path
from tools import paired_launch as launch
def sample():
    out = {}
    for line in Path('/proc/stat').read_text().splitlines():
        f = line.split()
        if f[0].startswith('cpu') and f[0][3:].isdigit():
            v = list(map(int, f[1:9])); out[int(f[0][3:])] = (sum(v), v[3])
    return out
a = sample(); time.sleep(5); b = sample()
idle = {c: (b[c][1]-a[c][1]) / max(1, b[c][0]-a[c][0]) for c in b}
cpus = sorted(os.sched_getaffinity(0), key=lambda c: idle[c], reverse=True)
layout = launch.freja_layout(cpus)
path = Path(os.environ['NIDFARM'])/'freja-layout.json'
tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(layout)); tmp.rename(path)
print('layout', path, 'mean idle of chosen', round(sum(idle[c] for k in layout for g in layout[k] for c in g)/100, 3))
EOF
fi

# 2. Boot and enter the 8 games (cost s0: 0,1  cost s1: 2,3  free s0: 4,5  free s1: 6,7).
for i in 0 1 2 3 4 5 6 7; do
  mkdir -p "$NIDFARM/art/$i"
  NIDART=$NIDFARM/art/$i nice -n 15 $PY -m tools.paired_launch boot $i >> "$LOGS/freja-boot-$i.log" 2>&1
done
for i in 0 1 2 3 4 5 6 7; do
  NIDART=$NIDFARM/art/$i nice -n 15 $PY -m tools.paired_launch enter $i >> "$LOGS/freja-enter-$i.log" 2>&1
  tail -1 "$LOGS/freja-enter-$i.log"
done

# 3. Four learners, each with its two games, detached, with an exit line for every stop.
for run in "base-death-cost 0" "base-death-cost 1" "base-death-free 0" "base-death-free 1"; do
  set -- $run
  L=$LOGS/freja-$1-s$2.exit.log
  nohup bash -c "echo \$(date -u +%FT%TZ) run_start pid=\$\$ commit=$COMMIT >> $L
    nice -n 15 $PY -m tools.paired_launch train $1 $2 $COMMIT >> $L 2>&1
    echo \$(date -u +%FT%TZ) run_exit rc=\$? >> $L" >/dev/null 2>&1 &
  echo "started $1 s$2 log $L"
done
