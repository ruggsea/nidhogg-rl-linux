#!/bin/bash
# Falsifier: non-zero when I1 long-hold D claim HOLDS.
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("state/i1_longhold_D_20261127T143129Z.json")
d = json.loads(p.read_text()) if p.exists() else {}
try:
    dme = float(d.get("dme"))
    dt = float(d.get("dt"))
except (TypeError, ValueError):
    dme, dt = None, None
holds = (
    d.get("ok") is True
    and d.get("no_park") is True
    and d.get("no_dose_ladder") is True
    and d.get("entry") == "enter_match_v2"
    and d.get("hold_key") == "D"
    and dme is not None and dme >= 200.0
    and dt is not None and 18.0 <= dt <= 22.0
)
raise SystemExit(1 if holds else 0)
PY
