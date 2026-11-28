#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan13_scale.json")
assert p.exists(), p
d = json.loads(p.read_text())
assert d.get("n_instances", 0) >= 2, d
assert d.get("n_pids", 0) >= 2, d
assert d.get("pass") is True, d
sps = d.get("per_instance_fresh_sps") or {}
assert len(sps) >= 2 and all(float(v) > 0 for v in sps.values()), d
assert float(d.get("aggregate_fresh_sps") or 0) > float(max(sps.values())), d
print("OK", {
    "n_instances": d["n_instances"], "n_pids": d["n_pids"],
    "aggregate_fresh_sps": d["aggregate_fresh_sps"],
    "per_instance_fresh_sps": sps,
})
PY
