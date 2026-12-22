#!/bin/bash
# Claim: long-hold D after enter_match_v2 moves bound me (+dme) without park/dose ladder.
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("state/i1_longhold_D_20261127T143129Z.json")
d = json.loads(p.read_text())
assert d.get("ok") is True, d
assert d.get("no_park") is True, d
assert d.get("no_dose_ladder") is True, d
assert d.get("entry") == "enter_match_v2", d
assert d.get("hold_key") == "D", d
dme = float(d["dme"])
dt = float(d["dt"])
assert dme >= 200.0, d
assert 18.0 <= dt <= 22.0, d
print("OK", {k: d.get(k) for k in ("probe", "stamp", "entry", "ok", "no_park", "dme", "dt", "x0", "x1")})
PY
