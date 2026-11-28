#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
holds = False
p = Path("results/runs/plan13_scale.json")
if p.exists():
    try:
        d = json.loads(p.read_text())
        sps = d.get("per_instance_fresh_sps") or {}
        holds = (
            d.get("pass") is True and d.get("n_instances", 0) >= 2
            and d.get("n_pids", 0) >= 2 and len(sps) >= 2
            and all(float(v) > 0 for v in sps.values())
            and float(d.get("aggregate_fresh_sps") or 0) > float(max(sps.values()))
        )
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
