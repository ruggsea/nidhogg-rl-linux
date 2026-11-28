#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan09_demo.json")
holds = False
if p.exists():
    try:
        d = json.loads(p.read_text())
        n = int(d.get("rounds_won") or 0) + int(d.get("rounds_lost") or 0)
        holds = bool(
            d.get("entry_ok") is True
            and d.get("script") == "play_vs_agent.sh"
            and (n >= 1 or (d.get("events") and len(d["events"]) >= 1))
            and float(d.get("seconds") or 0) > 0
        )
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
