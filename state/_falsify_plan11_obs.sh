#!/bin/bash
set -e
python3 - <<'PY'
import json, re
from pathlib import Path
holds = False
p = Path("results/runs/plan11_obs.json")
if p.exists():
    try:
        d = json.loads(p.read_text())
        src = Path("neuro.py").read_text()
        body = src[src.index("def obs_vector"):src.index("\nclass Population")]
        no_doc = re.sub(r'"""[\s\S]*?"""', "", body, count=1)
        no_com = re.sub(r"#.*", "", no_doc)
        ok_bounds = True
        for rec in d.get("samples", {}).values():
            for i, v in enumerate(rec["obs"]):
                if i in (3, 4):
                    ok_bounds &= 0.0 <= v <= 1.0
                else:
                    ok_bounds &= -1.0 <= v <= 1.0
        holds = (
            d.get("pass") is True and d.get("n_rooms", 0) >= 3
            and not d.get("problems") and "ARENA_X" not in no_com and ok_bounds
        )
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
