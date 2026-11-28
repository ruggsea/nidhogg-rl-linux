#!/bin/bash
# Claim: key→sign(Δme_x) hit_rate beats majority baseline over ≥200 live steps.
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("state/i2_sign_dx_20261127T145248Z.json")
d = json.loads(p.read_text())
assert d.get("probe") == "i2_sign_dx", d
assert d.get("entry") == "enter_match_v2", d
assert d.get("no_park") is True, d
assert d.get("no_dose_ladder") is True, d
n = int(d["n_ok"])
hr = float(d["hit_rate_me_x"])
maj = float(d["majority_baseline_me_x"])
assert n >= 200, d
assert hr > maj + 0.05, {"hr": hr, "maj": maj, "margin": hr - maj}
print("OK", {k: d.get(k) for k in ("probe","stamp","entry","n_ok","hit_rate_me_x","majority_baseline_me_x","margin_vs_majority","ok")})
PY
