#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan07_eval.json")
holds = False
if p.exists():
    try:
        d = json.loads(p.read_text())
        n = int(d.get("rounds_total") or (d.get("rounds_won", 0) + d.get("rounds_lost", 0)))
        holds = n >= 10 and d.get("source") == "train_win.room_change_round"
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
