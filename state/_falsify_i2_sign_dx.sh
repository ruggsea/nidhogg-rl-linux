#!/bin/bash
# Falsifier (I1 style): exit 1 when claim criteria hold; exit 0 if broken.
python3 - <<'PY'
import json, sys
from pathlib import Path
p = Path("state/i2_sign_dx_20261127T145248Z.json")
d = json.loads(p.read_text())
n = int(d.get("n_ok") or 0)
hr = float(d.get("hit_rate_me_x") or 0)
maj = float(d.get("majority_baseline_me_x") or 0)
holds = (
    d.get("probe") == "i2_sign_dx"
    and d.get("entry") == "enter_match_v2"
    and d.get("no_park") is True
    and d.get("no_dose_ladder") is True
    and n >= 200
    and hr > maj + 0.05
)
print(("HOLDS" if holds else "BROKEN"), {k: d.get(k) for k in ("probe","stamp","n_ok","hit_rate_me_x","majority_baseline_me_x","ok")})
sys.exit(1 if holds else 0)
PY
