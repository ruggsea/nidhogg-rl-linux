#!/bin/bash
# Add random starts to the comparison on Freja while the running starts keep going.
# Usage (on freja):  bash ~/nf-p/base_<commit>/code_pau/tools/freja_add.sh <commit> <start> [<start> ...]
# Each start adds one run per option (death costs, death free), 2 games each, games 8-63.
# Order: extend the frozen CPU layout, boot and re-pin the new games, enter a match, start learners.
set -euo pipefail
COMMIT=${1:?commit}; shift
STARTS="$*"; [ -n "$STARTS" ] || { echo "no starts given"; exit 1; }
CODE=$(cd "$(dirname "$0")/.." && pwd)
. "$HOME/nf-p/freja-env.sh"
PY="$HOME/nf-p/venv/bin/python3 -B -u"
LOGS=$NIDFARM/logs
cd "$CODE"
[ "$(hostname -s)" = freja ] || { echo "not freja"; exit 1; }

# 1. Extend the layout: new games and learners only, existing entries unchanged.
IIDS=$($PY - $STARTS <<'EOF'
import json, os, sys, time
from pathlib import Path
from tools import baseline_runs as runs, paired_launch as launch
starts = [int(s) for s in sys.argv[1:]]
if any(s < 2 for s in starts): raise SystemExit('starts 0 and 1 belong to freja_start.sh')
ids = [runs.settings(o, s)['instances'] for o in runs.OPTIONS for s in starts]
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
path = launch.FREJA_LAYOUT
old = json.loads(path.read_text())
new = launch.freja_extend(old, cpus, [i for g in ids for i in g], [g[0]//2 for g in ids])
path.with_name(path.stem + f'-before-{int(time.time())}.json').write_text(json.dumps(old))
tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(new)); tmp.rename(path)
print(' '.join(str(i) for g in ids for i in g))
EOF
)
echo "games: $IIDS"

# 2. Boot (with re-pin) and enter each new game.
for i in $IIDS; do
  mkdir -p "$NIDFARM/art/$i"
  NIDART=$NIDFARM/art/$i nice -n 15 $PY -m tools.paired_launch boot $i >> "$LOGS/freja-boot-$i.log" 2>&1
done
for i in $IIDS; do
  NIDART=$NIDFARM/art/$i nice -n 15 $PY -m tools.paired_launch enter $i >> "$LOGS/freja-enter-$i.log" 2>&1
  tail -1 "$LOGS/freja-enter-$i.log"
done

# 3. One learner per option and start.
for s in $STARTS; do
  for opt in base-death-cost base-death-free; do
    L=$LOGS/freja-$opt-s$s.exit.log
    nohup bash -c "echo \$(date -u +%FT%TZ) run_start pid=\$\$ commit=$COMMIT >> $L
      nice -n 15 $PY -m tools.paired_launch train $opt $s $COMMIT >> $L 2>&1
      echo \$(date -u +%FT%TZ) run_exit rc=\$? >> $L" >/dev/null 2>&1 &
    echo "started $opt s$s log $L"
  done
done
