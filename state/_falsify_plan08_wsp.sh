#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan08_wsp.json")
holds = False
if p.exists():
    try:
        d = json.loads(p.read_text())
        holds = bool(
            d.get("layer_dump") and d.get("reasoning")
            and d.get("base_eval") and d.get("edit_eval")
            and (d["base_eval"].get("rounds_total") or 0) >= 1
            and (d["edit_eval"].get("rounds_total") or 0) >= 1
            and d.get("winner") in ("edited", "base", "tie")
        )
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
