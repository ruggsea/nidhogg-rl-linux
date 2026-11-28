#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan14_arenas.json")
assert p.exists(), p
d = json.loads(p.read_text())
assert d.get("pass") is True, d
assert d.get("n_groups", 0) >= 3, d
gs = d.get("groups_with_matches") or []
assert len(gs) >= 3, d
for g in gs:
    v = d["groups"][g]
    assert "fitness" in v and (v["won"] + v["lost"]) >= 1, (g, v)
print("OK", {"groups": gs, "fitness": {g: d["groups"][g]["fitness"] for g in gs}})
PY
