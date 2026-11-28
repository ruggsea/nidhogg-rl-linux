#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan07_eval.json")
assert p.exists(), p
d = json.loads(p.read_text())
n = int(d.get("rounds_total") or (d.get("rounds_won", 0) + d.get("rounds_lost", 0)))
assert n >= 10, d
assert d.get("source") == "train_win.room_change_round", d
print("OK", {"rounds_total": n, "rounds_won": d.get("rounds_won"),
             "rounds_lost": d.get("rounds_lost"), "win_rate": d.get("win_rate"),
             "path": str(p)})
PY
