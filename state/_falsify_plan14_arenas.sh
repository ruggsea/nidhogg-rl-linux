#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
holds = False
p = Path("results/runs/plan14_arenas.json")
if p.exists():
    try:
        d = json.loads(p.read_text())
        gs = d.get("groups_with_matches") or []
        holds = (
            d.get("pass") is True and d.get("n_groups", 0) >= 3 and len(gs) >= 3
            and all((d["groups"][g]["won"] + d["groups"][g]["lost"]) >= 1 for g in gs)
        )
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
