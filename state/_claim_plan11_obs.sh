#!/bin/bash
set -e
python3 - <<'PY'
import json, re
from pathlib import Path
p = Path("results/runs/plan11_obs.json")
assert p.exists(), p
d = json.loads(p.read_text())
assert d.get("pass") is True, d
assert d.get("n_rooms", 0) >= 3, d
assert not d.get("problems"), d
src = Path("neuro.py").read_text()
body = src[src.index("def obs_vector"):src.index("\nclass Population")]
# drop docstring + comments before checking for ARENA_X *use*
no_doc = re.sub(r'"""[\s\S]*?"""', "", body, count=1)
no_com = re.sub(r"#.*", "", no_doc)
assert "ARENA_X" not in no_com, no_com
# samples: non-y slots in [-1,1], y slots in [0,1]
for room, rec in d["samples"].items():
    obs = rec["obs"]
    for i, v in enumerate(obs):
        if i in (3, 4):
            assert 0.0 <= v <= 1.0, (room, i, v)
        else:
            assert -1.0 <= v <= 1.0, (room, i, v)
print("OK", {"rooms": d["rooms"], "n": d["n_rooms"], "problems": d["problems"]})
PY
